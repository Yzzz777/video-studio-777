"""Estudia un vídeo de referencia que tenga la persona: ritmo, volumen, color y una hoja de momentos. Mide; no copia nada."""
import re
import statistics

from . import VSError, hw, media
from .project import now, write_json

LIMIT = 120  # con dos minutos basta para conocer el ritmo


def study(p, mid):
    m = p.media(mid)
    if m.get("clase", "video") != "video":
        raise VSError("Para aprender un estilo hace falta un vídeo.")
    src, dur = p.check_original(mid), min(m["duracion"], LIMIT)
    ff = [hw.tool("ffmpeg"), "-hide_banner", "-nostdin", "-y", *media.SAFE_INPUT, "-t", str(dur), "-i", str(src)]
    log = media.run([*ff, "-an", "-vf", "fps=12,scale=240:-2,scdet=threshold=9", "-f", "null", "-"], timeout=900).stderr
    cuts = [round(float(t), 2) for _, t in re.findall(r"lavfi\.scd\.score: ([\d.]+), lavfi\.scd\.time: ([\d.]+)", log)]
    edges = [0.0, *cuts, dur]
    shots = [b - a for a, b in zip(edges, edges[1:]) if b - a > 0.15]
    look = media.run([*ff, "-an", "-vf", "fps=1,scale=64:64,signalstats,metadata=print:file=-", "-f", "null", "-"], timeout=900).stdout
    avg = lambda k: round(statistics.fmean([float(x) for x in re.findall(rf"signalstats\.{k}=([\d.]+)", look)] or [0]), 1)  # noqa: E731
    out = {"medio": mid, "fecha": now(), "segundos_vistos": round(dur, 1), "tamano": f"{m['ancho']}x{m['alto']}",
           "cortes": len(cuts), "plano_medio_s": round(statistics.median(shots), 2) if shots else round(dur, 1),
           "planos_de_menos_de_1_s": sum(s < 1 for s in shots), "brillo_medio_0_255": avg("YAVG"), "saturacion_media_0_180": avg("SATAVG")}
    if m["audio"]:
        log = media.run([*ff, "-vn", "-af", "silencedetect=noise=-35dB:d=0.4,ebur128=framelog=quiet", "-f", "null", "-"], timeout=900).stderr
        loud = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
        out |= {"volumen_lufs": float(loud[-1]) if loud else None, "pausas": len(re.findall(r"silence_end", log))}
    (p.root / "vivo").mkdir(exist_ok=True)
    sheet = p.root / "vivo" / "estudio.jpg"
    tall = m["alto"] > m["ancho"]
    media.run([*ff, "-an", "-vf", f"fps={12 / dur:.5f},scale={230 if tall else 420}:-2,tile={'6x2' if tall else '3x4'}:padding=4", "-frames:v", "1", "-q:v", "4", str(sheet)], timeout=900)
    write_json(p.root / "analisis" / f"{mid}.estudio.json", out)
    return {**out, "hoja": "vivo/estudio.jpg"}
