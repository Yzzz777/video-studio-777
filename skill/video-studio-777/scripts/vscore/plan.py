"""El plan de edición: contrato entre Claude, el panel y el motor."""
from . import VSError, media, motion, subs

PRESETS = {
    "1080p30": (1920, 1080, 30), "1080p60": (1920, 1080, 60),
    "720p30": (1280, 720, 30), "720p60": (1280, 720, 60),
    "vertical1080p30": (1080, 1920, 30), "vertical720p30": (720, 1280, 30),
    "vertical720p60": (720, 1280, 60), "vertical1080p60": (1080, 1920, 60), "cuadrado1080p30": (1080, 1080, 30), "retrato1080p30": (1080, 1350, 30),
}
TOP = {"formato", "preset", "encaje", "segmentos", "audio", "notas", "subtitulos", "color"}
SEG = {"medio", "inicio", "fin", "motivo"}
AUD = {"normalizar", "lufs", "reducir_ruido"}
MIN_SEG = 0.1


def _num(v, where):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or abs(v) == float("inf"):
        raise VSError(f"{where}: tiene que ser un número")
    return float(v)


def _known(d, allowed, where):
    if not isinstance(d, dict):
        raise VSError(f"{where}: tiene que ser un objeto")
    extra = set(d) - allowed
    if extra:
        raise VSError(f"{where}: campo no implementado: {', '.join(sorted(extra))}. "
                      f"Admitidos: {', '.join(sorted(allowed))}")


def _audio(plan):
    audio = plan.get("audio", {})
    _known(audio, AUD, "plan.audio")
    for k in ("normalizar", "reducir_ruido"):
        if not isinstance(audio.get(k, False), bool):
            raise VSError(f"plan.audio.{k}: true o false")
    lufs = _num(audio.get("lufs", -14), "plan.audio.lufs")
    if not -40 <= lufs <= -8:
        raise VSError("plan.audio.lufs: entre -40 y -8")
    return {"normalizar": audio.get("normalizar", True), "lufs": lufs,
            "reducir_ruido": audio.get("reducir_ruido", False)}


def validate(plan, project):
    """Devuelve el plan normalizado o lanza VSError diciendo qué campo falla."""
    if isinstance(plan, dict) and "motion" in plan:
        if plan.get("formato", 1) != 1:
            raise VSError("plan.formato: solo se admite 1")
        return {"formato": 1, **motion.validate(plan, project), "audio": _audio(plan), "notas": str(plan.get("notas", ""))}
    _known(plan, TOP, "plan")
    if plan.get("formato", 1) != 1:
        raise VSError("plan.formato: solo se admite 1")
    preset = plan.get("preset", "1080p30")
    if preset not in PRESETS:
        raise VSError(f"plan.preset: usa uno de {', '.join(PRESETS)}")
    fit = plan.get("encaje", "bandas")
    if fit not in ("bandas", "recortar"):
        raise VSError("plan.encaje: usa 'bandas' o 'recortar'")
    segs = plan.get("segmentos")
    if not isinstance(segs, list) or not segs:
        raise VSError("plan.segmentos: hace falta al menos uno")
    fps = PRESETS[preset][2]
    clean = []
    for i, s in enumerate(segs):
        w = f"segmentos[{i}]"
        _known(s, SEG, w)
        m = project.media(s.get("medio"))
        if media.kind_of(m) != "video":
            raise VSError(f"{w}: {s['medio']} es {media.A_KIND[media.kind_of(m)]} y los segmentos son solo de vídeo. "
                          "Para usarlo, crea un vídeo animado y ponlo como capa (motion.capas)")
        a, b = _num(s.get("inicio"), w + ".inicio"), _num(s.get("fin"), w + ".fin")
        if a < 0 or b > m["duracion"] + 0.05:
            raise VSError(f"{w}: fuera del vídeo (0 a {m['duracion']} s)")
        b = min(b, m["duracion"])
        if b - a < max(MIN_SEG, 1 / fps):
            raise VSError(f"{w}: dura menos de {MIN_SEG} s")
        clean.append({"medio": s["medio"], "inicio": round(a, 4), "fin": round(b, 4),
                      "motivo": str(s.get("motivo", ""))})
    out = {"formato": 1, "preset": preset, "encaje": fit, "segmentos": clean, "audio": _audio(plan),
           "notas": str(plan.get("notas", ""))}
    if plan.get("color"):
        out["color"] = motion.check_color(plan["color"], "plan.color", grade=False)
    if plan.get("subtitulos"):
        out["subtitulos"] = subs.check(plan["subtitulos"], "plan.subtitulos")
        for mid in {s["medio"] for s in clean}:
            subs.words_of(project, mid)
    return out


def duration(plan):
    if "motion" in plan:
        return motion.duration(plan)
    return sum(s["fin"] - s["inicio"] for s in plan["segmentos"])


def slice_plan(plan, start, length):
    """Recorta el plan a una ventana de la línea de tiempo final (para la prueba)."""
    out, t = [], 0.0
    for s in plan["segmentos"]:
        d = s["fin"] - s["inicio"]
        a, b = max(start, t), min(start + length, t + d)
        if b - a >= 0.04:
            out.append({**s, "inicio": s["inicio"] + a - t, "fin": s["inicio"] + b - t})
        t += d
    return {**plan, "segmentos": out}


def without_silences(mid, analysis, preset, margin=0.12, min_keep=0.3):
    """Propuesta de jump cuts: conserva lo que no es silencio, con un margen para no comer palabras."""
    dur, keep, t = analysis["duracion"], [], 0.0
    for a, b in analysis["silencios"]:
        # Al principio y al final del vídeo no hay palabra que proteger por fuera.
        end = a + margin if a > 0 else 0.0
        nxt = b - margin if b < dur else dur
        if nxt <= end:
            continue
        if end - t >= min_keep:
            keep.append([t, end])
        t = nxt
    if dur - t >= min_keep:
        keep.append([t, dur])
    if not keep:
        raise VSError("Todo el audio queda por debajo del umbral: baja --noise y analiza otra vez.")
    return {"preset": preset, "segmentos": [
        {"medio": mid, "inicio": round(a, 3), "fin": round(b, 3), "motivo": "sin silencio"} for a, b in keep],
        "audio": {"normalizar": True}, "notas": "Propuesta automática: quitar silencios"}
