"""Perfiles de estilo: inspiración, instrucciones, voz, subtítulos, colores y ritmo que la skill aplica por defecto."""
import json
import re

from . import VSError, motion, resources, subs, voices
from .project import read_json, write_json

FIELDS = {"id", "nombre", "inspiracion", "instrucciones", "voz", "subtitulos", "tema", "bpm", "firma"}


def folder():
    """Perfiles de la persona. Los que traiga una versión nueva se añaden una vez; los suyos no se tocan ni vuelven si los borró."""
    d = resources.home() / "perfiles"
    d.mkdir(parents=True, exist_ok=True)
    seen_file = d / "incluidos.txt"
    seen = set(seen_file.read_text(encoding="utf-8").split()) if seen_file.exists() else set()
    ours = json.loads((resources.CATALOG.parent / "perfiles.json").read_text(encoding="utf-8"))
    new = [x for x in ours if x["id"] not in seen]
    for x in new:
        if not (d / f"{x['id']}.json").exists():
            write_json(d / f"{x['id']}.json", x)
    if new:
        seen_file.write_text("\n".join(sorted(seen | {x["id"] for x in ours})), encoding="utf-8")
    if not (d / "activo.txt").exists():
        (d / "activo.txt").write_text("yzz777", encoding="utf-8")
    return d


def names():
    return sorted(f.stem for f in folder().glob("*.json"))


def active():
    f = folder() / "activo.txt"
    n = f.read_text(encoding="utf-8").strip() if f.exists() else ""
    return n if n in names() else (names() or [""])[0]


def get(pid=None):
    pid = pid or active()
    if pid not in names():
        raise VSError(f"No existe el perfil {pid!r}. Hay: {', '.join(names())}")
    return read_json(folder() / f"{pid}.json")


def use(pid):
    get(pid)
    (folder() / "activo.txt").write_text(pid, encoding="utf-8")
    return pid


def save(d):
    if not isinstance(d, dict) or set(d) - FIELDS:
        raise VSError(f"Perfil: campos admitidos: {', '.join(sorted(FIELDS))}")
    if not re.fullmatch(r"[a-z0-9-]{1,30}", str(d.get("id", ""))):
        raise VSError("Perfil.id: minúsculas, números y guiones, hasta 30")
    out = {"id": d["id"], "nombre": str(d.get("nombre") or d["id"])[:40], "inspiracion": str(d.get("inspiracion", ""))[:1500],
           "instrucciones": str(d.get("instrucciones", ""))[:3000], "firma": str(d.get("firma", ""))[:24]}
    if d.get("voz"):
        out["voz"] = voices.check(d["voz"], "perfil.voz")
    if d.get("subtitulos"):
        out["subtitulos"] = subs.check(d["subtitulos"], "perfil.subtitulos")
    out["tema"] = motion.check_theme(d.get("tema", {}))
    out["bpm"] = motion.check_music({"bpm": d.get("bpm", 120)}, 1)["bpm"]
    write_json(folder() / f"{out['id']}.json", out)
    return out


def apply(plan, pid=None):
    """Rellena lo que el plan no diga. Lo que el plan ya fija no se toca."""
    s, m = get(pid), plan.get("motion")
    if m is None:
        return plan
    m.setdefault("tema", s.get("tema", {}))
    m.setdefault("musica", {}).setdefault("bpm", s.get("bpm", 120))
    if any(e.get("locucion") for e in m.get("escenas", []) if isinstance(e, dict)):
        for k in ("voz", "subtitulos"):
            if s.get(k):
                m.setdefault(k, s[k])
    return plan
