"""Lectura y análisis de medios con FFprobe y FFmpeg."""
import json
import os
import re
import subprocess
from fractions import Fraction

from . import VSError, hw

# Solo archivos locales: un medio manipulado no puede hacer que FFmpeg abra direcciones de red.
SAFE_INPUT = ["-protocol_whitelist", "file,pipe"]
# Listas de reproducción y guiones: podrían hacer referencia a otros archivos del equipo.
BLOCKED_FORMATS = {"hls", "concat", "dash", "ffmetadata", "sdp", "imf", "tty", "webvtt", "srt", "ass"}
# Fotos y sonidos: extensiones y tamaño máximo. Lo demás se trata como vídeo.
KINDS = {"imagen": ({".png", ".jpg", ".jpeg", ".webp"}, 40), "audio": ({".mp3", ".wav", ".m4a", ".ogg", ".flac"}, 200)}
A_KIND = {"video": "un vídeo", "imagen": "una foto", "audio": "un sonido"}
PHOTO_FORMATS = {"png_pipe", "jpeg_pipe", "webp_pipe", "image2"}
MINI = 240


def run(cmd, timeout=None, cwd=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, cwd=cwd, **hw.POPEN_FLAGS)
    except subprocess.TimeoutExpired:
        raise VSError(f"FFmpeg lleva {timeout} s sin terminar. Cierra programas y repite.") from None
    if r.returncode:
        raise VSError("FFmpeg ha fallado: " + (r.stderr.strip()[-800:] or f"código {r.returncode}"))
    return r


def raw(path, width):
    """Píxeles RGB de una imagen, reducida a ese ancho."""
    r = subprocess.run([hw.tool("ffmpeg"), "-v", "error", "-nostdin", *SAFE_INPUT, "-i", str(path), "-frames:v", "1", "-vf", f"scale={width}:-2:flags=neighbor", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, timeout=60, **hw.POPEN_FLAGS)
    if r.returncode or not r.stdout:
        raise VSError("No se puede leer el fotograma.")
    return r.stdout


def kind(path):
    """Clase de un archivo por su extensión: vídeo, imagen o audio."""
    return next((k for k, (ext, _) in KINDS.items() if path.suffix.lower() in ext), "video")


def kind_of(m):
    return m.get("clase", "video")  # los medios importados antes de haber fotos y sonidos son vídeos


def probe(path, what="video"):
    # En una foto se mira el fotograma ya leído: así se sabe si el móvil la guardó girada.
    r = run([hw.tool("ffprobe"), "-v", "error", *SAFE_INPUT, "-show_format", "-show_streams",
             *(["-show_frames", "-read_intervals", "%+#1"] if what == "imagen" else []), "-of", "json", str(path)], timeout=60)
    d = json.loads(r.stdout)
    fmt = d.get("format", {})
    formats = set(fmt.get("format_name", "").split(","))
    if BLOCKED_FORMATS & formats:
        raise VSError(f"Tipo de archivo no admitido: {fmt.get('format_name')}")
    if what == "imagen":
        f = next(iter(d.get("frames", [])), {})
        w, h = int(f.get("width", 0)), int(f.get("height", 0))
        if not formats & PHOTO_FORMATS or not w or not h:
            raise VSError("No se puede leer la foto: usa un PNG, JPG o WebP que no sea animado.")
        if w * h > 60e6:
            raise VSError(f"La foto es demasiado grande ({w}x{h}): 60 megapíxeles como mucho.")
        if abs(next((int(x["rotation"]) for x in f.get("side_data_list", []) if "rotation" in x), 0)) % 180 == 90:
            w, h = h, w
        return {"duracion": 0, "ancho": w, "alto": h, "fps": 0, "codec": d["streams"][0]["codec_name"], "audio": None}
    video = next((s for s in d["streams"] if s["codec_type"] == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    audio = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    if what == "audio":
        dur = float(fmt.get("duration") or (audio or {}).get("duration") or 0)
        if not audio or dur <= 0:
            raise VSError("El archivo no tiene sonido que se pueda leer.")
        return {"duracion": round(dur, 3), "ancho": 0, "alto": 0, "fps": 0, "codec": audio["codec_name"], "audio": audio["codec_name"]}
    if not video:
        raise VSError("El archivo no tiene vídeo. Se importan vídeos, fotos (PNG, JPG, WebP) y sonidos (MP3, WAV, M4A, OGG, FLAC).")
    dur = float(fmt.get("duration") or video.get("duration") or 0)
    if dur <= 0:
        raise VSError("No se puede leer la duración del vídeo.")
    w, h = int(video["width"]), int(video["height"])
    rot = next((int(x["rotation"]) for x in video.get("side_data_list", []) if "rotation" in x), 0)
    if abs(rot) % 180 == 90:  # móvil en vertical: FFmpeg lo gira solo al leerlo
        w, h = h, w
    rate = video.get("avg_frame_rate", "0/0")
    if rate.endswith("/0"):
        rate = video.get("r_frame_rate", "0/1")
    return {"duracion": round(dur, 3), "ancho": w, "alto": h, "fps": round(float(Fraction(rate)), 3),
            "codec": video["codec_name"], "audio": audio["codec_name"] if audio else None}


def thumb(src, what, seconds, dst):
    """Miniatura JPEG para la lista de medios. En las fotos con transparencia se pone un fondo."""
    fit = f"scale=-2:'min({MINI},ih)'"
    if what == "imagen":
        fit += ",format=rgba,split[a][b];[a]drawbox=c=0x24424C:t=fill:replace=1[f];[f][b]overlay=format=auto"
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.stem + ".part.jpg")
    seek = ["-ss", f"{min(1.0, seconds / 2):.3f}"] if what == "video" else []
    try:
        run([hw.tool("ffmpeg"), "-v", "error", "-nostdin", "-y", *SAFE_INPUT, *seek, "-i", str(src), "-frames:v", "1", "-filter_complex", fit,
             "-q:v", "4", "-f", "image2", "-update", "1", str(tmp)], timeout=60)
        if tmp.is_file():
            os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


def analyze(path, info, noise_db=-35, min_silence=0.5, scene=12.0):
    """Silencios, volumen y cambios de plano. Todo son estimaciones por umbral, no certezas."""
    if kind_of(info) == "imagen":
        raise VSError("Una foto no se analiza: solo vídeos y sonidos.")
    out = {"duracion": info["duracion"], "parametros": {
        "ruido_db": noise_db, "silencio_min": min_silence, "umbral_escena": scene},
        "silencios": [], "volumen_lufs": None, "escenas": []}
    ff = [hw.tool("ffmpeg"), "-hide_banner", "-nostdin", *SAFE_INPUT, "-i", str(path)]
    if info["audio"]:
        log = run([*ff, "-vn", "-af", f"silencedetect=noise={noise_db}dB:d={min_silence},"
                   "ebur128=framelog=quiet", "-f", "null", "-"]).stderr
        start = None
        for kind, val in re.findall(r"silence_(start|end): (-?[\d.]+)", log):
            if kind == "start":
                start = max(0.0, float(val))
            elif start is not None:
                out["silencios"].append([round(start, 3), round(min(float(val), info["duracion"]), 3)])
                start = None
        if start is not None:  # silencio hasta el final
            out["silencios"].append([round(start, 3), info["duracion"]])
        m = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
        out["volumen_lufs"] = float(m[-1]) if m else None
    if kind_of(info) == "audio":
        return out
    log = run([*ff, "-an", "-vf", f"scale=320:-2,scdet=threshold={scene}", "-f", "null", "-"]).stderr
    for score, t in re.findall(r"lavfi\.scd\.score: ([\d.]+), lavfi\.scd\.time: ([\d.]+)", log):
        out["escenas"].append({"t": round(float(t), 3), "puntuacion": round(float(score), 1)})
    return out
