"""Motor: fragmentos en caché, unión sin recodificar vídeo, cancelación y verificación."""
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from . import VERSION, VSError, control, hw, layers, library, media, motion, subs
from . import plan as plans
from .project import fingerprint, free_name, now, write_json

RATE = 48000
CACHE_LIMIT = 2 * 2**30


class Cancelled(VSError):
    pass


@contextlib.contextmanager
def heavy_lock(wait=0):
    """Un trabajo pesado cada vez. wait: segundos que se espera el turno antes de avisar de que está ocupado."""
    end = time.monotonic() + wait
    while True:
        lock = _lock()
        try:
            lock.__enter__()
            break
        except VSError:
            if time.monotonic() >= end:
                raise
            time.sleep(0.5)
    try:
        yield
    finally:
        lock.__exit__(None, None, None)


@contextlib.contextmanager
def _lock():
    """Un solo trabajo pesado en todo el equipo. El sistema lo libera si el proceso muere."""
    f = open(Path(tempfile.gettempdir()) / "vs777.lock", "a+")
    try:
        f.seek(0)
        try:
            if hw.WIN:
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise VSError("Ya hay otro trabajo de Video Studio 777 en marcha. Espera o cancélalo.")
        yield
    finally:
        f.close()


class Job:
    """Progreso real en estado.json y vivo/. Se cancela con el archivo 'cancelar' y se detiene con 'pausa'."""

    def __init__(self, project, kind, total_frames, plan=None, start=0.0, fps=30):
        self.root = project.root
        self.path, self.flag, self.hold, self.live = (self.root / n for n in ("estado.json", "cancelar", "pausa", "vivo"))
        self.total, self.done, self.peak, self.last = max(1, total_frames), 0, 0, 0.0
        self.start, self.fps, self.new, self.rate_from, self.shot, self.lines = start, fps, 0, None, 0.0, 0
        self.keys, self.lock, self.t0 = [], threading.RLock(), time.monotonic()
        self.live.mkdir(exist_ok=True)
        for f in (self.flag, self.hold, self.live / "fotograma.jpg", self.live / "registro.jsonl"):
            f.unlink(missing_ok=True)
        self.state = {"tipo": kind, "plan": plan, "estado": "en curso", "etapa": "preparando", "progreso": 0.0,
                      "inicio": now(), "pid": os.getpid(), "desde": round(start, 2), "fragmentos": []}
        self.write(force=True, etapa="preparando los fragmentos")

    def log(self, text, level=""):
        with self.lock:
            self.lines += 1
            with open(self.live / "registro.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"n": self.lines, "hora": time.strftime("%H:%M:%S"), "texto": text, "nivel": level}, ensure_ascii=False) + "\n")

    def write(self, force=False, **kw):
        with self.lock:
            if kw.get("etapa") and (kw["etapa"] != self.state["etapa"]):
                self.log(kw["etapa"])
            self.state.update(kw)
            if force or time.monotonic() - self.last > 0.4:
                self.last = time.monotonic()
                self.state["segundos"] = round(time.monotonic() - self.t0, 1)
                for _ in range(8 if force else 1):
                    try:
                        write_json(self.path, self.state)
                        break
                    except PermissionError:  # Windows: alguien lo está leyendo; el siguiente aviso lo corrige
                        time.sleep(0.05)

    def drawn(self, t, share, stage=None):
        """Un fotograma nuevo: actualiza momento, ritmo medido y tiempo restante."""
        self.new += 1
        clock = time.monotonic()
        if self.rate_from is None:
            self.rate_from = clock
        rate = self.new / max(0.5, clock - self.rate_from)
        kw = {"etapa": stage} if stage else {}
        self.write(progreso=round(min(share, share * self.done / self.total), 3), tiempo=round(t, 2),
                   fps_dibujo=round(rate, 1), falta_s=round((self.total - self.done) / rate), **kw)

    def snapshot(self, jpg):
        """Último fotograma dibujado, para verlo en directo."""
        if time.monotonic() - self.shot < 0.35:
            return
        self.shot = time.monotonic()
        try:
            tmp = self.live / "fotograma.tmp"
            tmp.write_bytes(jpg)
            os.replace(tmp, self.live / "fotograma.jpg")
        except OSError:  # el panel lo está leyendo: se verá el siguiente
            pass

    def music(self, wav):
        with contextlib.suppress(OSError):
            write_json(self.live / "onda.json", {"plan": self.state["plan"], "picos": control.peaks(wav)})
        self.log("música y efectos de sonido listos")

    def fragments(self, items):
        self.keys = [str(k) for k, _ in items]
        self.write(force=True, fragmentos=[s for _, s in items])

    def fragment(self, key, status):
        i = self.keys.index(str(key))
        self.state["fragmentos"][i] = status
        if status == "listo":
            self.log(f"fragmento {i + 1} de {len(self.keys)} codificado", "bien")

    def check(self):
        """Lanza Cancelled si toca; si hay pausa, espera aquí. Devuelve True si ha estado en pausa."""
        if self.flag.exists():
            raise Cancelled("Trabajo cancelado. Lo ya procesado queda en caché y se reutilizará.")
        if not self.hold.exists():
            return False
        t = time.monotonic()
        with self.lock:
            if self.state["estado"] == "en curso":
                self.write(force=True, estado="en pausa")
                self.log("en pausa")
        while self.hold.exists():
            if self.flag.exists():
                raise Cancelled("Trabajo cancelado. Lo ya procesado queda en caché y se reutilizará.")
            time.sleep(0.2)
        with self.lock:
            if self.state["estado"] == "en pausa":
                if self.rate_from is not None:
                    self.rate_from += time.monotonic() - t
                self.write(force=True, estado="en curso")
                self.log("reanudado")
        return True

    def ffmpeg(self, args, frames=0, cwd=None):
        """Ejecuta FFmpeg siguiendo su progreso. 'frames' es lo que este paso suma al total."""
        self.check()
        cmd = [hw.tool("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-stats_period", "0.5",
               "-progress", "pipe:1", *args]
        with tempfile.TemporaryFile() as err:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err, text=True, cwd=cwd, **hw.POPEN_FLAGS)
            try:
                for line in p.stdout:
                    key, _, val = line.strip().partition("=")
                    if key == "progress":
                        self.peak = max(self.peak, hw.peak_mb(p) or 0)
                        self.check()
                    elif key == "frame" and frames and val.isdigit():
                        n = self.done + min(int(val), frames)
                        self.write(progreso=round(min(0.97, 0.97 * n / self.total), 3), tiempo=round(self.start + n / self.fps, 2))
                code = p.wait()
            except BaseException:
                p.kill()
                p.wait()
                raise
            finally:
                p.stdout.close()
            self.peak = max(self.peak, hw.peak_mb(p) or 0)
            err.seek(0)
            log = err.read().decode("utf-8", "replace")
        if code:
            raise VSError("FFmpeg ha fallado: " + log.strip()[-800:])
        self.done += frames
        return log


def chunks(plan, fps, max_seconds):
    """Divide la línea de tiempo en fragmentos que empiezan y acaban en un fotograma exacto."""
    out, t, frame = [], 0.0, 0
    for s in plan["segmentos"]:
        t += s["fin"] - s["inicio"]
        n = round(t * fps) - frame  # redondeo sobre el acumulado: el error no crece
        frame += n
        k, step = 0, int(max_seconds * fps)
        while k < n:
            size = min(step, n - k)
            out.append({"medio": s["medio"], "inicio": round(s["inicio"] + k / fps, 6), "frames": size})
            k += size
    return out


def tone(color):
    """El mismo ajuste de color que motor.js, con filtros de FFmpeg."""
    if not color:
        return ""
    out = f",eq=brightness={color['brillo'] * 0.25:.3f}:contrast={1 + color['contraste'] * 0.5:.3f}:saturation={1 + color['saturacion']:.3f}"
    t = color["temperatura"]
    return out + (f",colortemperature=temperature={round(6500 - t * (2500 if t > 0 else 4500))}:pl=1" if t else "")


def chunk_args(src, info, c, size, fps, fit, denoise, encoder, quality, out, live, ass=None, color=None):
    w, h = size
    dur = c["frames"] / fps
    if fit == "recortar":
        frame = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}{tone(color)}"
    else:  # el color va antes que las bandas: siguen siendo negras
        frame = (f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2{tone(color)},"
                 f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2")
    # tpad y apad completan si el original se queda corto; -frames:v y atrim fijan la duración exacta.
    vf = (f"[0:v:0]fps={fps}:start_time=0,{frame},setsar=1,"
          f"tpad=stop=-1:stop_mode=clone,trim=end_frame={c['frames']}{f',ass={ass}' if ass else ''},split[v][t0];[t0]fps=2,scale=-2:640[t]")
    args = [*media.SAFE_INPUT, "-ss", f"{c['inicio']:.6f}", "-t", f"{dur + 0.25:.6f}", "-i", str(src)]
    if info["audio"]:
        ain = "[0:a:0]" + ("afftdn=nr=12:nf=-40," if denoise else "")
    else:
        args += ["-f", "lavfi", "-i", f"anullsrc=r={RATE}:cl=stereo"]
        ain = "[1:a]"
    af = (f"{ain}aresample={RATE}:async=1:first_pts=0,aformat=sample_fmts=s16:channel_layouts=stereo,"
          f"apad,atrim=end_sample={round(dur * RATE)}[a]")
    return [*args, "-filter_complex", f"{vf};{af}", "-map", "[v]", "-map", "[a]",
            "-frames:v", str(c["frames"]), *hw.encoder_args(encoder, quality), "-g", str(fps * 2),
            "-video_track_timescale", str(fps * 512), "-c:a", "pcm_s16le", "-map_metadata", "-1",
            "-f", "mov", str(out),
            "-map", "[t]", "-an", "-f", "image2", "-update", "1", "-atomic_writing", "1", "-q:v", "4", str(live)]


def loudness_filter(job, base, lufs):
    """Primera pasada: mide el volumen real para aplicar una ganancia fija en la segunda."""
    target = f"loudnorm=I={lufs}:TP=-1.5:LRA=11"
    log = job.ffmpeg([*base, "-vn", "-af", target + ":print_format=json", "-f", "null", "-"])
    try:
        m = json.loads(log[log.rindex("{"):log.rindex("}") + 1])
        vals = {k: float(m[k]) for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")}
    except (ValueError, KeyError):
        return None
    if vals["input_i"] < -65:  # silencio: subirlo solo amplificaría el ruido
        return None
    return (f"{target}:measured_I={vals['input_i']}:measured_TP={vals['input_tp']}:"
            f"measured_LRA={vals['input_lra']}:measured_thresh={vals['input_thresh']}:"
            f"offset={vals['target_offset']}:linear=true,aresample={RATE}")


def verify(path, size, fps, frames):
    """Comprueba el archivo terminado, no lo que se pretendía hacer."""
    r = media.run([hw.tool("ffprobe"), "-v", "error", "-count_packets", "-show_entries",
                   "stream=codec_type,width,height,avg_frame_rate,nb_read_packets,duration", "-of", "json", str(path)])
    st = {s["codec_type"]: s for s in json.loads(r.stdout)["streams"]}
    v, a, bad = st.get("video"), st.get("audio"), []
    if not v or not a:
        raise VSError("La salida no tiene vídeo y audio.")
    if (v["width"], v["height"]) != tuple(size):
        bad.append(f"tamaño {v['width']}x{v['height']}")
    if v["avg_frame_rate"] != f"{fps}/1":
        bad.append(f"fps {v['avg_frame_rate']}")
    if int(v["nb_read_packets"]) != frames:
        bad.append(f"{v['nb_read_packets']} fotogramas en vez de {frames}")
    gap = abs(float(a["duration"]) - frames / fps)
    if gap > 0.06:
        bad.append(f"audio desajustado {gap:.3f} s")
    if bad:
        raise VSError("La salida no pasa la verificación: " + "; ".join(bad))
    return {"fotogramas": frames, "duracion": round(frames / fps, 3), "desajuste_audio_s": round(gap, 3)}


def prune_cache(folder, limit=CACHE_LIMIT):
    """Quita lo más antiguo. Los fotogramas de una capa de vídeo están en una carpeta y se van juntos."""
    items = sorted(folder.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
    used = 0
    for p in items:
        used += sum(f.stat().st_size for f in p.iterdir()) if p.is_dir() else p.stat().st_size
        if used > limit or ".part" in p.name:
            with contextlib.suppress(OSError):  # lo está usando otro proceso, por ejemplo la voz: otro día
                shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)


FORBIDDEN = r'[<>:"/\\|?*\x00-\x1f]'
RESERVED = {"con", "prn", "aux", "nul", *(f"{x}{n}" for x in ("com", "lpt") for n in range(1, 10))}


def file_name(text):
    """Nombre elegido por la persona: se respeta tal cual, o se dice por qué no vale."""
    name = re.sub(r"\.mp4$", "", str(text).strip(), flags=re.I).strip()
    if not name or len(name) > 120 or name.endswith(".") or name.startswith(".") or re.search(FORBIDDEN, name) or name.split(".")[0].strip().lower() in RESERVED:
        raise VSError('Nombre no válido: hasta 120 caracteres, sin rutas ni \\ / : * ? " < > |')
    return name


EXTRAS = (".mp4", ".srt", ".vtt", ".creditos.txt")  # lo que acompaña a un vídeo exportado


def deliver(out, folder):
    """Copia el resultado y sus subtítulos a la carpeta elegida, sin sobrescribir nada."""
    files = [(f, e) for e in EXTRAS if (f := out.with_suffix(e)).is_file()]
    if folder.samefile(out.parent):
        return out
    if shutil.disk_usage(folder).free < sum(f.stat().st_size for f, _ in files) + 20e6:
        raise VSError(f"El vídeo está terminado en {out}, pero en {folder} no hay sitio para copiarlo.")
    name = free_name(folder, out.stem, *(e for _, e in files))
    made = []
    try:
        for f, e in files:
            dst = folder / (name + e)
            with open(f, "rb") as a, open(dst, "xb") as b:  # x: si alguien lo crea justo ahora, falla en vez de pisarlo
                made.append(dst)
                shutil.copyfileobj(a, b, 2**20)
            if dst.stat().st_size != f.stat().st_size:
                raise OSError("la copia no está completa")
    except OSError as e:
        for f in made:
            f.unlink(missing_ok=True)
        raise VSError(f"El vídeo está terminado en {out}, pero no se pudo copiar a {folder}: {e.strerror or e}") from None
    return made[0]


def render(project, plan, out, size, fps, encoder, quality, kind, force=False, window=None, plan_name=None, copy_to=None):
    """window = (inicio, duración) en segundos; solo lo usan los planes de motion."""
    name, prof = hw.profile()
    free = hw.memory_mb()[1]
    if free < prof["min_free_mb"] and not force:
        raise VSError(f"Solo hay {free} MB de RAM libre y hacen falta {prof['min_free_mb']}. "
                      "Cierra programas o repite con --force.")
    is_motion = "motion" in plan
    if is_motion:
        start, length = window or (0, plans.duration(plan))
        more = layers.disk(plan["motion"], project, size)
        parts, first, total = [], round(start * fps), round(length * fps)
    else:
        parts, more = chunks(plan, fps, prof["max_chunk"]), 0
        total = sum(c["frames"] for c in parts)
    # Estimación prudente: 0.15 bits por píxel, dos copias (caché y salida), más el audio PCM.
    need = total / fps * (size[0] * size[1] * fps * 0.15 / 8 * 2 + 200_000) + 300e6 + more
    if shutil.disk_usage(project.root).free < need:
        raise VSError(f"Falta disco: se necesitan unos {need / 1e9:.1f} GB libres.")
    cache = project.root / "cache"
    cache.mkdir(exist_ok=True)
    paths = {m: project.check_original(m) for m in {c["medio"] for c in parts}}
    with heavy_lock(wait=20):  # deja acabar un dibujo suelto de la aplicación
        job = Job(project, kind, total, plan_name, window[0] if window else 0.0, fps)
        part_out = out.with_name(out.stem + ".part" + out.suffix)
        try:
            names, reused, extra, sound, words = [], 0, {}, [], []
            if is_motion:
                movs, wav, reused, low, words = motion.render_frames(job, project, plan, size, fps, first, total, cache, encoder, quality)
                names, sound = [p.name for p in movs], ["-i", str(wav)]
                extra = {"ram_libre_min_mb": low}
            text = [subs.ass(subs.words_of(project, c["medio"]), plan["subtitulos"], size, c["inicio"], c["frames"] / fps) if plan.get("subtitulos") else ""
                    for c in parts]
            color = motion.toned(plan.get("color"))
            keys = [fingerprint([VERSION, project.media(c["medio"])["sha256"], c["inicio"], c["frames"], size, fps, plan["encaje"],
                                 plan["audio"]["reducir_ruido"], encoder, quality, x, *([color] if color else [])])[:24] for c, x in zip(parts, text)]
            if plan.get("subtitulos"):
                at = 0.0
                for c in parts:
                    n = c["frames"] / fps
                    words += [[at + max(0, a - c["inicio"]), at + min(n, b - c["inicio"]), w] for a, b, w in subs.words_of(project, c["medio"])
                              if b > c["inicio"] and a < c["inicio"] + n]
                    at += n
            if parts:
                job.fragments([(k, "listo" if (cache / f"{k}.mov").exists() else "pendiente") for k in keys])
            for i, (c, key) in enumerate(zip(parts, keys), 1):
                info = project.media(c["medio"])
                dst = cache / f"{key}.mov"
                job.write(force=True, etapa=f"fragmento {i} de {len(parts)}")
                if dst.exists():
                    os.utime(dst)
                    reused += 1
                    job.done += c["frames"]
                else:
                    tmp = cache / f"{key}.part.mov"
                    job.state["fragmentos"][keys.index(key)] = "dibujando"
                    ass = f"{key}.ass" if text[i - 1] else None
                    if ass:
                        (cache / ass).write_text(text[i - 1], encoding="utf-8")
                    job.ffmpeg(chunk_args(paths[c["medio"]], info, c, size, fps, plan["encaje"],
                                          plan["audio"]["reducir_ruido"], encoder, quality, tmp, job.live / "fotograma.jpg", ass, color), c["frames"], cache if ass else None)
                    os.replace(tmp, dst)
                    job.fragment(key, "listo")
                names.append(dst.name)
            lst = cache / f"lista-{hashlib.sha256(''.join(names).encode()).hexdigest()[:16]}.txt"
            lst.write_text("ffconcat version 1.0\n" + "".join(f"file {n}\n" for n in names), encoding="utf-8")
            base = ["-f", "concat", "-safe", "1", *media.SAFE_INPUT, "-i", str(lst)]
            job.write(force=True, etapa="audio y unión")
            af = (loudness_filter(job, sound or base, plan["audio"]["lufs"]) if plan["audio"]["normalizar"] else None)
            job.ffmpeg([*base, *sound, "-map", "0:v:0", "-map", "1:a:0" if sound else "0:a:0", "-c:v", "copy", *(["-af", af] if af else []),
                        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(part_out)])
            job.write(force=True, etapa="verificando", progreso=0.98)
            check = verify(part_out, size, fps, total)
            os.replace(part_out, out)
            if words and kind == "exportación":  # para subirlos aparte en YouTube
                extra["subtitulos"] = subs.write_files(words, out)
            who = library.credits(project, plan) if kind == "exportación" else []
            if who:  # hay licencias que obligan a nombrar al autor donde se publique
                f = out.with_suffix(".creditos.txt")
                f.write_text("Imágenes de otras personas usadas en este vídeo. Pon estos créditos donde lo publiques:\n\n" + "\n".join(f"- {x}" for x in who) + "\n", encoding="utf-8")
                extra["creditos"] = f.name
            if copy_to:
                job.write(force=True, etapa="copiando a tu carpeta")
                extra["copiado_a"] = str(deliver(out, copy_to))
        except BaseException as e:
            part_out.unlink(missing_ok=True)
            job.write(force=True, estado="cancelado" if isinstance(e, (Cancelled, KeyboardInterrupt)) else "error",
                      error=str(e) or type(e).__name__)
            job.log(str(e) or type(e).__name__, "" if isinstance(e, Cancelled) else "error")
            raise
        finally:
            job.flag.unlink(missing_ok=True)
            job.hold.unlink(missing_ok=True)
            prune_cache(cache)
        secs = time.monotonic() - job.t0
        report = {"archivo": out.relative_to(project.root).as_posix(), "mb": round(out.stat().st_size / 1e6, 2),
                  "tamano": f"{size[0]}x{size[1]}", "fps": fps, **check, "codificador": encoder, "perfil": name,
                  "fragmentos": len(names), "fragmentos_reutilizados": reused, "segundos": round(secs, 1),
                  "velocidad": round(total / fps / secs, 2), "ram_max_ffmpeg_mb": job.peak or None,
                  "volumen_normalizado": bool(af), **extra}
        job.write(force=True, estado="terminado", etapa="terminado y verificado", progreso=1.0, resultado=report)
        return report


def preview(project, name, start=0.0, length=10.0, force=False):
    """Prueba de 5-15 s a baja resolución y una hoja de fotogramas para revisarla de un vistazo."""
    if not 5 <= length <= 15:
        raise VSError("La prueba tiene que durar entre 5 y 15 segundos.")
    name, plan = project.load_plan(name)
    plan = plans.validate(plan, project)
    total = plans.duration(plan)
    if start < 0 or start >= total:
        raise VSError(f"--start fuera de la línea de tiempo (dura {total:.1f} s)")
    start = max(0.0, min(start, total - length))
    w, h, fps = plans.PRESETS[plan["preset"]]
    is_motion = "motion" in plan
    k = (540 if is_motion else 360) / min(w, h)  # el texto animado necesita algo más de resolución
    size = (round(w * k / 2) * 2, round(h * k / 2) * 2)
    out = project.new_output("pruebas", f"{name}_prueba", ".mp4")
    rep = render(project, plan if is_motion else plans.slice_plan(plan, start, length), out, size, min(fps, 30),
                 "libx264", "prueba", "prueba", force, (start, min(length, total)), name)
    sheet = out.with_suffix(".jpg")
    media.run([hw.tool("ffmpeg"), "-v", "error", "-nostdin", "-y", "-i", str(out), "-vf",
               f"fps=12/{rep['duracion']},scale=320:-2,tile=4x3:padding=4", "-frames:v", "1", str(sheet)])
    _, raw = project.load_plan(name)
    project.data["pruebas"][name] = {"huella": fingerprint(raw), "archivo": rep["archivo"],
                                     "desde": round(start, 2), "fecha": now()}
    project.save()
    return {**rep, "plan": name, "desde": round(start, 2),
            "hoja": sheet.relative_to(project.root).as_posix(), "duracion_total_plan": round(total, 2)}


def export_all(project, names, **how):
    """Varias versiones seguidas. Si una falla, se dice cuál y se sigue con las demás; un cancelar las para todas."""
    names = list(dict.fromkeys(names))
    if not 1 <= len(names) <= 12:
        raise VSError("De 1 a 12 versiones cada vez.")
    for n in names:  # antes de empezar: que estén todas aprobadas
        if not project.is_approved(*project.load_plan(n)):
            raise VSError(f"El plan {n} no está aprobado por el usuario. Enséñale la prueba y pídele permiso.")
    done, bad = [], []
    for n in names:
        try:
            done.append(export(project, n, **how))
        except Cancelled:
            raise
        except VSError as e:
            bad.append({"plan": n, "error": str(e)})
    if not done:
        raise VSError("; ".join(f"{b['plan']}: {b['error']}" for b in bad))
    return {**done[-1], "exportados": [{k: r[k] for k in ("plan", "archivo", "tamano", "fps", "mb", "duracion", "desajuste_audio_s")} for r in done], "fallos": bad}


def export(project, name, encoder="auto", force=False, title=None, to=None, short=None, fps=None, quality="final", mbps=None):
    """title: nombre del archivo. to: carpeta donde dejar una copia. short: lado corto en píxeles. fps: 30 o 60. mbps: bitrate fijo en vez de calidad."""
    if quality not in hw.QUALITY:
        raise VSError(f"Calidad: usa {', '.join(hw.QUALITY)}")
    if fps not in (None, 30, 60):
        raise VSError("Fotogramas por segundo: 30 o 60.")
    if mbps is not None and not 1 <= mbps <= 80:
        raise VSError("Bitrate: de 1 a 80 Mbps.")
    name, raw = project.load_plan(name)
    if not project.is_approved(name, raw):
        raise VSError(f"El plan {name} no está aprobado por el usuario. Enséñale la prueba y pídele permiso.")
    plan = plans.validate(raw, project)
    w, h, own = plans.PRESETS[plan["preset"]]
    fps = fps or own
    if to:
        to = Path(to).expanduser().resolve()
        if not to.is_dir():
            raise VSError(f"No existe la carpeta: {to}")
    label = plan["preset"]
    if short and short != min(w, h):
        w, h = (round(x * short / min(w, h) / 2) * 2 for x in (w, h))
        label = re.sub(r"\d+p", f"{short}p", label)
    if fps != own:
        label = re.sub(r"p\d+$", f"p{fps}", label)
    folder = project.root / "salidas"
    if title:
        out = folder / (free_name(folder, file_name(title), *EXTRAS) + ".mp4")
    else:
        out = project.new_output("salidas", f"{project.data['nombre']}_{name}_{label}", ".mp4")
    rep = render(project, plan, out, (w, h), fps, hw.pick_encoder(encoder), f"mbps{mbps:g}" if mbps else quality, "exportación", force, None, name, to)
    write_json(out.with_suffix(".informe.json"), {**rep, "plan": name, "fecha": now()})
    return {**rep, "plan": name}
