"""Borrador compartido: la aplicación, la persona y la IA editan lo mismo, paso a paso y a la vista.

Cada cambio se valida, se guarda al momento y se anota en vivo/ia.jsonl para que la aplicación mueva el cursor de quien lo hizo.
Nada del borrador toca las versiones guardadas hasta llamar a commit.
"""
import json
import time

from . import VSError, control, elements, layers, looks, media, motion, styles, subs, voices
from . import plan as plans
from .project import fingerprint, now, read_json, write_json

AGENTS = ("director", "guionista", "diseno", "sonido", "revisor", "buscador", "montaje", "efectos", "persona")
# En qué parte de la aplicación se hace cada cosa: allí va el cursor del agente.
PANELS = ("medios", "escenas", "texto", "fondos", "efectos", "audio", "voces", "estilo", "archivos", "escenario", "tiempo", "exportar")
WHERE = {"formato": "escenario", "alreves": "tiempo", "paleta": "fondos", "transicion": "efectos", "efectos": "efectos", "destello": "efectos", "color": "efectos", "fondo": "fondos", "tema": "fondos", "voz": "voces", "subtitulos": "voces", "locucion": "voces",
         "musica": "audio", "sonido": "audio", "volumen": "audio", "velocidad": "audio", "efectos_audio": "audio", "entra": "audio", "sale": "audio", "dur": "tiempo", "ini": "tiempo", "fin": "tiempo"}
START = {"preset": "vertical1080p30", "motion": {"musica": {"arranca": 0}, "escenas": [{"tipo": "frase", "dur": 3, "texto": "Tu idea\n**empieza aquí.**"}]}}


def file(p):
    return p.root / "borrador.json"


def load(p):
    if not file(p).is_file():
        raise VSError("No hay ningún borrador abierto. Empieza con abrir_borrador.")
    return read_json(file(p))


def store(p, d):
    d["cambio"] = time.time_ns()
    for i in range(8):
        try:
            return write_json(file(p), d)
        except PermissionError:  # la aplicación lo está leyendo
            time.sleep(0.05)
    raise VSError("No se pudo guardar el borrador. Repite.")


def note(p, who, what, scene=None, field=None, value=None, layer=None, panel=None, medium=None):
    """Un paso visible: quién, qué, en qué escena, capa o medio, en qué campo y en qué panel de la aplicación."""
    f = p.root / "vivo" / "ia.jsonl"
    f.parent.mkdir(exist_ok=True)
    if f.exists() and f.stat().st_size > 400_000:
        f.unlink()
    row = {"n": time.time_ns(), "hora": time.strftime("%H:%M:%S"), "agente": who if who in AGENTS else "director", "accion": what,
           "escena": scene, "campo": field, "valor": value if isinstance(value, str) else None, "panel": panel or WHERE.get(field, "escenas"),
           **({"capa": layer} if layer else {}), **({"medio": medium} if medium else {})}
    with open(f, "a", encoding="utf-8") as h:
        h.write(json.dumps(row, ensure_ascii=False) + "\n")


def start(p, base=None, who="director"):
    """Abre un borrador desde una versión, o uno nuevo con el perfil de estilo activo."""
    if base:
        name, d = p.load_plan(base)
        if "motion" not in d:
            raise VSError("Los borradores son para vídeos animados. Un montaje de vídeo grabado se edita con plan.")
    else:
        name, d = None, styles.apply(json.loads(json.dumps(START)))
        fonts = next((p.load_plan(n)[1]["motion"]["recursos"] for n in reversed(p.plan_names()) if "motion" in p.load_plan(n)[1]), {})
        d["motion"]["recursos"] = fonts
        d = plans.validate(d, p)
    store(p, {"base": name, "abierto": now(), "plan": d})
    note(p, who, "abre el borrador", 0, panel="escenas")
    return summary(p)


def summary(p):
    d = load(p)["plan"]
    m, at = d["motion"], voices.starts(d["motion"]["escenas"])
    return {"base": load(p)["base"], "formato": d["preset"], "duracion": round(motion.duration(d), 2), "voz": m.get("voz"), "subtitulos": m.get("subtitulos"),
            "musica": m["musica"], "tema": m["tema"], "color": m.get("color"), "fondo": m.get("fondo"), "notas": d.get("notas", ""),
            "escenas": [{"n": i + 1, "empieza": round(t, 2), **e} for i, (t, e) in enumerate(zip(at, m["escenas"]))],
            "capas": m.get("capas", []), "medios": [control.medium(p, mid) for mid in p.data["medios"]]}


def place(es, n, extra=0):
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= len(es) + extra:
        raise VSError(f"La escena tiene que estar entre 1 y {len(es) + extra}.")
    return n - 1


def edit(p, n, changes, who="director"):
    """Cambia campos de una escena; null quita el campo."""
    d = load(p)
    es = d["plan"]["motion"]["escenas"]
    i = place(es, n)
    if not isinstance(changes, dict) or not changes:
        raise VSError("Faltan los cambios.")
    e = {k: v for k, v in {**es[i], **changes}.items() if v is not None}
    if changes.get("tipo", es[i]["tipo"]) != es[i]["tipo"]:  # al cambiar de tipo solo valen los campos comunes y los del nuevo
        keep = set(motion.SCENES.get(changes["tipo"], {})) | motion.COMMON
        e = {k: v for k, v in e.items() if k in keep}
    es[i] = motion.check_scene(e, f"escena {n}", p)
    store(p, d)
    for k, v in changes.items():
        note(p, who, "cambia", i, k, v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
    return {"escena": n, "ahora": es[i]}


def add(p, n, scene, who="director"):
    d = load(p)
    es = d["plan"]["motion"]["escenas"]
    if len(es) >= 60:
        raise VSError("Un vídeo admite 60 escenas como mucho.")
    i = place(es, n, 1)
    es.insert(i, motion.check_scene(scene, "escena nueva", p))
    store(p, d)
    note(p, who, "añade escena", i, "tipo", scene["tipo"])
    return {"escena": n, "total": len(es)}


def move(p, a, b, who="director"):
    d = load(p)
    es = d["plan"]["motion"]["escenas"]
    i, j = place(es, a), place(es, b)
    es.insert(j, es.pop(i))
    store(p, d)
    note(p, who, "mueve", j, None, f"de la {a} a la {b}", panel="tiempo")
    return {"de": a, "a": b}


def drop(p, n, who="director"):
    d = load(p)
    es = d["plan"]["motion"]["escenas"]
    i = place(es, n)
    if len(es) == 1:
        raise VSError("Tiene que quedar al menos una escena.")
    es.pop(i)
    store(p, d)
    note(p, who, "quita escena", min(i, len(es) - 1), panel="tiempo")
    return {"quitada": n, "total": len(es)}


def layer_at(cs, cid):
    i = next((i for i, c in enumerate(cs) if c.get("id") == cid), None)
    if i is None:
        raise VSError(f"No existe la capa {cid}. Hay: {', '.join(c['id'] for c in cs) or 'ninguna'}")
    return i


def title(c):
    if c["tipo"] in elements.TYPES:
        return elements.title(c)
    return c.get("texto") or c.get("medio") or c["sonido"]


def add_layer(p, layer, who="director"):
    """Pone una capa encima de las demás. El id lo asigna el borrador."""
    d = load(p)
    cs = d["plan"]["motion"].setdefault("capas", [])
    if len(cs) >= layers.LIMIT:
        raise VSError(f"Un vídeo admite {layers.LIMIT} capas como mucho.")
    if not isinstance(layer, dict) or "id" in layer:
        raise VSError("La capa es un objeto con tipo, ini, fin y sus campos. El id se asigna solo.")
    c = layers.check({**layer, "id": layers.free_id(cs)}, p, "capa nueva")
    cs.append(c)
    store(p, d)
    note(p, who, "añade capa", None, c["tipo"], title(c), c["id"], {"texto": "texto", "audio": "audio"}.get(c["tipo"], "medios"), c.get("medio"))
    return {"capa": c["id"], "total": len(cs), "ahora": c}


def edit_layer(p, cid, changes, who="director"):
    """Cambia campos de una capa; null quita el campo o lo devuelve a su valor normal."""
    d = load(p)
    cs = d["plan"]["motion"].get("capas", [])
    i = layer_at(cs, cid)
    if not isinstance(changes, dict) or not changes or "id" in changes:
        raise VSError("Faltan los cambios. El id de una capa no se puede cambiar.")
    kind = changes.get("tipo", cs[i]["tipo"])
    keep = {*layers.COMMON, *layers.TYPES.get(kind if isinstance(kind, str) else "", ())}
    cs[i] = layers.check({**{k: v for k, v in cs[i].items() if kind == cs[i]["tipo"] or k in keep}, **changes}, p, f"capa {cid}")
    store(p, d)
    for k, v in changes.items():
        note(p, who, "cambia capa", None, k, v if isinstance(v, str) else json.dumps(v, ensure_ascii=False), cid, WHERE.get(k, "audio" if cs[i]["tipo"] == "audio" else "escenario"), v if k == "medio" else None)
    return {"capa": cid, "ahora": cs[i]}


def drop_layer(p, cid, who="director"):
    d = load(p)
    cs = d["plan"]["motion"].get("capas", [])
    c = cs.pop(layer_at(cs, cid))
    store(p, d)
    note(p, who, "quita capa", None, None, title(c), cid, "tiempo")
    return {"quitada": cid, "total": len(cs)}


def settings(p, changes, who="director"):
    """Ajustes de todo el vídeo: tema, fondo, musica, voz, subtitulos, color, notas. null quita voz, subtítulos, color o fondo."""
    d = load(p)
    m = d["plan"]["motion"]
    if not isinstance(changes, dict) or not changes or set(changes) - {"tema", "musica", "voz", "subtitulos", "color", "fondo", "formato", "notas", "paleta"}:
        raise VSError("Ajustes admitidos: formato, paleta, tema, fondo, musica, voz, subtitulos, color y notas.")
    for k, v in changes.items():
        if k == "notas":
            d["plan"]["notas"] = str(v or "")[:2000]
        elif k == "formato":
            if not isinstance(v, str) or v not in motion.FORMATS:
                raise VSError(f"formato: usa {', '.join(motion.FORMATS)}")
            d["plan"]["preset"] = v
        elif k == "paleta":
            if not isinstance(v, str) or v not in looks.PALETTES:
                raise VSError(f"paleta: usa {', '.join(looks.PALETTES)}")
            m["tema"], m["fondo"] = dict(looks.PALETTES[v][2]), {"tipo": looks.PALETTES[v][3], "intensidad": 0.6}
        elif v is None and k in ("voz", "subtitulos", "color", "fondo"):
            m.pop(k, None)
        elif not isinstance(v, dict):
            raise VSError(f"{k}: tiene que ser un objeto con lo que cambia")
        elif k == "fondo":  # al cambiar de tipo no se arrastra la foto del anterior
            old = m.get("fondo") or {}
            m["fondo"] = looks.check_background({**({x: y for x, y in old.items() if x != "medio" or v.get("tipo", old["tipo"]) == "foto"}), **v}, p)
        elif k == "color":
            m["color"] = motion.check_color({x: y for x, y in {**(m.get("color") or {}), **v}.items() if y is not None})
        elif k == "tema":
            m["tema"] = motion.check_theme({**m["tema"], **v})
        elif k == "musica":
            m["musica"] = motion.check_music({**m["musica"], **v}, m["escenas"])
        else:
            m[k] = (voices if k == "voz" else subs).check(v, k)
    store(p, d)
    for k, v in changes.items():
        note(p, who, "ajusta", None, k, v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
    return {k: d["plan"]["preset"] if k == "formato" else v if k == "paleta" else m.get(k) for k, v in changes.items() if k != "notas"}


def commit(p, who="director"):
    d = load(p)
    name = p.add_plan(plans.validate(d["plan"], p))
    note(p, who, "guarda", None, None, name, panel="exportar")
    discard(p)
    return {"plan": name}


def discard(p):
    file(p).unlink(missing_ok=True)
    return {"borrador": "cerrado"}


def pick(p, name):
    return load(p)["plan"] if name == "borrador" else p.load_plan(name)[1]


def fit(p, name=None):
    """Alarga las escenas en las que no cabe la voz."""
    d = pick(p, name) if name else p.load_plan()[1]
    m = d["motion"]
    short = voices.narration(m, p.root / "cache", strict=False)["cortas"]
    for i, need in short.items():
        if need > 12:
            raise VSError(f"La locución de la escena {i + 1} necesita {need:g} s y el máximo es 12. Repártela en dos escenas.")
        m["escenas"][i]["dur"] = need
    out = {"alargadas": {str(i + 1): n for i, n in short.items()}, "duracion": round(motion.duration(d), 2)}
    if name == "borrador":
        store(p, {**load(p), "plan": d})
        for i, n in short.items():
            note(p, "sonido", "ajusta a la voz", i, "dur", f"{n:g}", panel="voces")
        return out
    return {**out, "plan": p.add_plan(plans.validate(d, p)) if short else None}


def still(p, name, times, with_layers=True):
    from .render import heavy_lock
    if len(times) > 6:
        raise VSError("Seis fotogramas como mucho.")
    d = pick(p, name) if name else p.load_plan()[1]
    if "motion" not in d:
        raise VSError("Solo para vídeos animados.")
    (p.root / "vivo").mkdir(exist_ok=True)
    outs = [p.root / "vivo" / f"foto{i + 1}.jpg" for i in range(len(times))]
    with heavy_lock(wait=25):  # si se está dibujando otra cosa corta, espera su turno
        motion.stills(d, p, times, outs, p.root / "cache", with_layers=with_layers)
    write_json(p.root / "vivo" / "fotos.json", {"n": time.time_ns(), "tiempos": times, "plan": name, "huella": fingerprint([d, with_layers])})
    return {"fotos": [f"vivo/{o.name}" for o in outs], "tiempos": times}


def scopes(p, name, at):
    """Histograma de un fotograma, para ajustar el color. Si el último still es de ese mismo momento, no se dibuja otra vez."""
    from .render import heavy_lock
    d = pick(p, name) if name else p.load_plan()[1]
    if "motion" not in d:
        raise VSError("Solo para vídeos animados.")
    notes, live = p.root / "vivo" / "fotos.json", p.root / "vivo"
    last = read_json(notes) if notes.is_file() else {}
    i = next((i for i, t in enumerate(last.get("tiempos", [])) if abs(t - at) < 0.02), None) if last.get("huella") == fingerprint([d, True]) else None
    pic = live / f"foto{i + 1}.jpg" if i is not None else live / "medida.jpg"
    if i is None or not pic.is_file():
        live.mkdir(exist_ok=True)
        with heavy_lock(wait=25):
            motion.stills(d, p, [at], [pic], p.root / "cache", short=270)
    raw = media.raw(pic, 160)
    r, g, b = raw[::3], raw[1::3], raw[2::3]
    y = bytes((299 * i + 587 * j + 114 * k + 500) // 1000 for i, j, k in zip(r, g, b))
    count = lambda x: [sum(n) for n in zip(*[iter([x.count(v) for v in range(256)])] * 4)]  # noqa: E731
    n = len(y)
    low, high = sum(y.count(v) for v in range(3)), sum(max(q) >= 253 for q in zip(r, g, b))
    return {"histograma": {"r": count(r), "g": count(g), "b": count(b), "luma": count(y)}, "luma_media": round(sum(y) / n, 1), "recortado_%": round(100 * (low + high) / n, 1),
            "negros_%": round(100 * low / n, 1), "blancos_%": round(100 * high / n, 1), "segundo": at, "reutilizado": i is not None}


def say(p, text, voz):
    if not 1 <= len(text) <= 240:
        raise VSError("El texto tiene que tener entre 1 y 240 caracteres.")
    voz = voices.check(voz)
    wav, d = voices.speak(voz, [text], p.root / "cache")[text]
    return {"wav": wav.relative_to(p.root).as_posix(), "duracion": d["dur"]}
