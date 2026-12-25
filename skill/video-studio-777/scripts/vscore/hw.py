"""Detección de hardware, perfil de rendimiento y prueba real del codificador."""
import ctypes
import os
import platform
import shutil
import subprocess
import sys
import time

from pathlib import Path

from . import VSError

WIN = os.name == "nt"
# Prioridad baja: el equipo debe seguir siendo usable mientras se exporta.
POPEN_FLAGS = {"creationflags": 0x00004000 | 0x08000000} if WIN else {}



def hurry():
    """Para lo que la persona está esperando delante de la pantalla: sin prioridad baja."""
    if WIN:
        POPEN_FLAGS["creationflags"] = 0x08000000


PROFILES = {
    "4gb": {"max_chunk": 30, "preset": "1080p30", "min_free_mb": 350, "tested": True},
    "8gb": {"max_chunk": 60, "preset": "1080p30", "min_free_mb": 600, "tested": False},
    "16gb": {"max_chunk": 120, "preset": "1080p30", "min_free_mb": 1000, "tested": False},
    "32gb": {"max_chunk": 120, "preset": "1080p30", "min_free_mb": 1500, "tested": False},
}


def tool(name):
    path = shutil.which(name)
    if not path:
        raise VSError(f"No se encuentra {name}. Instala FFmpeg y comprueba que está en el PATH.")
    return path


def memory_mb():
    """(total, disponible) en MB."""
    if WIN:
        class Status(ctypes.Structure):
            _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (n, ctypes.c_ulonglong) for n in ("total", "avail", "tpf", "apf", "tv", "av", "ext")]
        st = Status()
        st.len = ctypes.sizeof(st)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
        return st.total // 2**20, st.avail // 2**20
    if os.path.exists("/proc/meminfo"):
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                key, val = line.split(":")
                info[key] = int(val.split()[0]) // 1024
        return info["MemTotal"], info.get("MemAvailable", info["MemFree"])
    return 0, 0


def alive(pid):
    if not isinstance(pid, int) or pid <= 0:
        return False
    if WIN:
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = ctypes.c_void_p
        h = k.OpenProcess(0x1000, False, pid)
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
        k.CloseHandle(ctypes.c_void_p(h))
        return code.value == 259
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


class Leash:
    """Ata un programa a este proceso: al soltarlo, o si Python se cierra de golpe, Windows cierra ese programa y todos sus hijos."""

    def __init__(self, proc):
        self.job = None
        if not WIN:
            return
        k = ctypes.windll.kernel32
        k.CreateJobObjectW.restype = ctypes.c_void_p

        class Limits(ctypes.Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION; solo interesa 'flags'
            _fields_ = [("times", ctypes.c_longlong * 2), ("flags", ctypes.c_ulong), ("sets", ctypes.c_size_t * 2), ("count", ctypes.c_ulong), ("affinity", ctypes.c_size_t),
                        ("classes", ctypes.c_ulong * 2), ("io", ctypes.c_ulonglong * 6), ("memory", ctypes.c_size_t * 4)]
        job, info = k.CreateJobObjectW(None, None), Limits(flags=0x2000)
        if job and k.SetInformationJobObject(ctypes.c_void_p(job), 9, ctypes.byref(info), ctypes.sizeof(info)) and k.AssignProcessToJobObject(ctypes.c_void_p(job), ctypes.c_void_p(int(proc._handle))):
            self.job = job
        elif job:
            k.CloseHandle(ctypes.c_void_p(job))

    def cut(self):
        if self.job:
            ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(self.job))
            self.job = None
            return True
        return False


def running(exe):
    """Si hay algún proceso con ese nombre de programa."""
    if not WIN:
        for f in Path("/proc").glob("[0-9]*/comm"):
            try:
                if f.read_text(encoding="utf-8", errors="replace").strip() == exe[:15]:
                    return True
            except OSError:  # el proceso acaba de terminar
                continue
        return False
    r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {exe}", "/NH", "/FO", "CSV"], capture_output=True, timeout=30, **POPEN_FLAGS)
    return exe.lower().encode() in r.stdout.lower()


def settle(proc, seconds=12):
    """Espera a que un programa con ventana acabe de abrirse."""
    if WIN:
        ctypes.windll.user32.WaitForInputIdle(ctypes.c_void_p(int(proc._handle)), seconds * 1000)
    time.sleep(1)


def peak_mb(proc):
    """Pico de RAM de un proceso lanzado con Popen (None si no se puede saber)."""
    try:
        if WIN:
            class Counters(ctypes.Structure):
                _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
                    (f"f{i}", ctypes.c_size_t) for i in range(8)]
            c = Counters()
            c.cb = ctypes.sizeof(c)
            ok = ctypes.windll.psapi.GetProcessMemoryInfo(
                ctypes.c_void_p(int(proc._handle)), ctypes.byref(c), c.cb)
            return round(c.f0 / 2**20) if ok else None
        with open(f"/proc/{proc.pid}/status") as f:
            for line in f:
                if line.startswith("VmHWM"):
                    return int(line.split()[1]) // 1024
    except (OSError, ValueError, AttributeError):
        pass
    return None


def profile_name(total_mb):
    # Umbrales por debajo del valor comercial: Windows reserva parte de la RAM.
    for limit, name in ((6000, "4gb"), (12000, "8gb"), (24000, "16gb")):
        if total_mb < limit:
            return name
    return "32gb"


def profile():
    name = profile_name(memory_mb()[0])
    return name, PROFILES[name]


QUALITY = {"ligera": ("31", "26"), "final": ("26", "21"), "alta": ("20", "17")}  # calidad constante de cada codificador; menos es mejor


def encoder_args(encoder, quality="final"):
    """Sin B-frames: los fragmentos se unen sin recodificar y sin desfases de tiempo."""
    if quality.startswith("mbps"):  # bitrate elegido por la persona
        rate = float(quality[4:])
        how = ["-b:v", f"{rate:g}M", "-maxrate", f"{rate * 1.4:g}M", "-bufsize", f"{rate * 2:g}M"]
        return (["-c:v", "h264_qsv", "-preset", "medium", *how, "-bf", "0", "-pix_fmt", "nv12"] if encoder == "h264_qsv"
                else ["-c:v", "libx264", "-preset", "veryfast", *how, "-bf", "0", "-pix_fmt", "yuv420p"])
    if encoder == "h264_qsv":
        q = QUALITY.get(quality, ("30",))[0]
        return ["-c:v", "h264_qsv", "-preset", "medium", "-global_quality", q, "-bf", "0", "-pix_fmt", "nv12"]
    if quality in QUALITY:
        return ["-c:v", "libx264", "-preset", "veryfast", "-crf", QUALITY[quality][1], "-bf", "0", "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "28", "-bf", "0", "-pix_fmt", "yuv420p"]


def encoder_works(encoder):
    """Codifica unos fotogramas de verdad: que FFmpeg lo liste no garantiza que funcione."""
    cmd = [tool("ffmpeg"), "-v", "error", "-nostdin", "-f", "lavfi", "-i",
           "testsrc2=s=640x360:r=30:d=0.3", *encoder_args(encoder), "-f", "null", "-"]
    try:
        return subprocess.run(cmd, capture_output=True, timeout=40, **POPEN_FLAGS).returncode == 0
    except (subprocess.TimeoutExpired, OSError):
        return False


def pick_encoder(requested="auto"):
    if requested == "auto":
        return "h264_qsv" if encoder_works("h264_qsv") else "libx264"
    if not encoder_works(requested):
        raise VSError(f"El codificador {requested} no funciona en este equipo.")
    return requested


def doctor(path="."):
    total, free = memory_mb()
    name = profile_name(total)
    out = {
        "sistema": f"{platform.system()} {platform.version()}",
        "python": sys.version.split()[0],
        "cpu": platform.processor() or platform.machine(),
        "nucleos": os.cpu_count(),
        "ram_total_mb": total,
        "ram_libre_mb": free,
        "disco_libre_gb": round(shutil.disk_usage(path).free / 1e9, 1),
        "perfil": name,
        "perfil_medido": PROFILES[name]["tested"],
        "herramientas": {},
        "codificadores": {},
        "avisos": [],
    }
    for t in ("ffmpeg", "ffprobe"):
        found = shutil.which(t)
        out["herramientas"][t] = found
        if not found:
            out["avisos"].append(f"Falta {t}.")
    for t in ("whisper-cli", "piper"):
        out["herramientas"][t] = shutil.which(t)
    if out["herramientas"]["ffmpeg"]:
        for enc in ("libx264", "h264_qsv"):
            out["codificadores"][enc] = encoder_works(enc)
    if free < PROFILES[name]["min_free_mb"]:
        out["avisos"].append("Poca RAM libre: cierra programas antes de exportar.")
    if out["disco_libre_gb"] < 5:
        out["avisos"].append("Queda poco disco.")
    return out
