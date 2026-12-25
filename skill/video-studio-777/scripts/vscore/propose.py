"""De lo que se dice en una grabación a una lista de cortes, ganchos y textos. Solo propone: la persona elige y siempre sale una versión nueva.

Todo se decide con reglas, en este equipo y sin enviar nada. Quien use la IA puede mejorar la propuesta por MCP antes de aplicarla.
"""
import difflib
import math
import re

from . import VSError, layers, looks, media, motion, subs
from . import plan as plans
from .editorial import plain
from .project import read_json, write_json

KINDS = {"gancho": "Engancha", "dato": "Dato", "contraste": "Contraste", "paso": "Paso", "llamada": "Llamada", "idea": "Idea", "sobra": "Sobra"}
MODES = ("montaje", "editorial")
FILLERS = {"eh", "ehh", "em", "mmm", "bueno", "pues", "este", "osea", "sea", "o", "vale", "ok", "okay", "a", "ver", "um", "uh", "so", "well", "like"}
STOP = set("a al algo ante asi aqui aun cada como con cual cuando de del desde donde e el ella ellos en entre era eran es esa ese eso esta estas este esto estos fue ha han hasta hay la las le les lo los mas me mi mis muy no nos o para pero por porque que se si sin sobre son su sus te ti tu tus un una uno unos y ya yo the of to and in is it you your that this for on with are was be as at or an if".split())
HOOK = set("nunca jamas nadie error errores secreto truco trucos gratis imagina mira atento cuidado deja verdad mentira increible sabias problema peor mejor never nobody mistake secret free stop imagine truth".split())
CALL = ("sigueme", "siguenos", "comenta", "comentario", "suscribete", "comparte", "descarga", "descargalo", "enlace", "bio", "pruebalo", "follow", "comment", "subscribe", "share", "link")
STEPS = ("primero", "primer", "segundo", "tercero", "cuarto", "luego", "despues", "finalmente", "por ultimo", "paso", "first", "second", "third", "then", "finally")
NUMBERS = {"cero": "0", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "siete": "7", "ocho": "8", "nueve": "9", "diez": "10", "veinte": "20", "treinta": "30", "cien": "100", "mil": "1000"}
SPLIT = re.compile(r"\b(pero|sino|en vez de|en lugar de|but|instead of)\b", re.I)


def phrases(words, most=13):
    """Frases cortas: cortan los puntos, las pausas y, si se alarga, la primera coma."""
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        gap = nxt[0] - w[1] if nxt else 9
        if nxt is None or re.search(r"[.!?…]$", w[2]) or gap > 0.55 or (len(cur) >= most * 0.6 and (gap > 0.22 or re.search(r"[,;:]$", w[2]))) or len(cur) >= most or w[1] - cur[0][0] > 7:
            out.append({"a": cur[0][0], "b": cur[-1][1], "texto": " ".join(x[2] for x in cur), "palabras": len(cur)})
            cur = []
    return out


def kind_of(text, first):
    ws = [plain(w) for w in text.split()]
    s, flat = set(ws), " ".join(ws)
    if not [w for w in ws if w not in FILLERS and len(w) > 1]:
        return "sobra", "solo muletillas"
    if any(w in s for w in CALL):
        return "llamada", "pide algo a quien mira"
    if any(flat.startswith(x) for x in STEPS):
        return "paso", "forma parte de una enumeración"
    m = SPLIT.search(text)
    if m and m.start() > 6 and len(text) - m.end() > 6:
        return "contraste", f"opone dos ideas con «{m.group(0)}»"
    if "?" in text or "¿" in text:
        return "gancho", "hace una pregunta"
    if s & HOOK:
        return "gancho", f"usa «{next(w for w in ws if w in HOOK)}»"
    if number(text):
        return "dato", f"da una cifra: {number(text)}"
    return ("gancho", "abre el vídeo") if first and len(ws) >= 3 else ("idea", "desarrolla")


def number(text):
    """La primera cifra que se dice, con su símbolo, o None."""
    m = re.search(r"[$€]?\d[\d.,]*\s?(%|€|\$|k\b|x\b)?", text)
    if m:
        return re.sub(r"[.,]+$", "", m.group(0).strip()).replace(" ", "")
    return next((NUMBERS[plain(w)] for w in text.split() if plain(w) in NUMBERS), None)


def mark(text, most=2):
    """Rodea con ** la palabra que pesa: la cifra, o la más larga que no sea de relleno; a igualdad, la última."""
    ws = text.split()
    best = max(range(len(ws)), key=lambda i: (bool(re.search(r"\d", ws[i])) * 20 + (0 if plain(ws[i]) in STOP | FILLERS else len(plain(ws[i]))), i))
    m = re.fullmatch(r"([^\w$€]*)(.*?)([.,;:!?…»)]*)", ws[best])
    ws[best] = f"{m[1]}**{m[2]}**{m[3]}" if m and m[2] else ws[best]
    return " ".join(ws)


def make(p, mid, target=60):
    """Lista de cortes con su motivo. Se guarda en analisis/ y no toca ningún plan."""
    m = p.media(mid)
    if media.kind_of(m) == "imagen":
        raise VSError(f"{mid} es una foto: hace falta un vídeo o un audio con voz.")
    if isinstance(target, bool) or not isinstance(target, (int, float)) or not 5 <= target <= 600:
        raise VSError("La duración que buscas: entre 5 y 600 segundos.")
    ps = phrases(subs.words_of(p, mid))
    if not ps:
        raise VSError("En ese archivo no se oye ninguna frase.")
    worth = {"gancho": 5, "contraste": 4, "dato": 4, "llamada": 3.5, "paso": 3, "idea": 2, "sobra": 0}
    for i, x in enumerate(ps):
        x["n"], (x["tipo"], x["motivo"]) = i + 1, kind_of(x["texto"], i == 0)
        x["peso"] = worth[x["tipo"]] + (1.5 if i == 0 else 0) - (1.2 if x["palabras"] < 3 else 0) + min(1, x["palabras"] / 12)
        x["usar"], x["clave"] = x["tipo"] != "sobra", mark(x["texto"])
    for a, b in zip(ps, ps[1:]):  # tomas repetidas: suele valer la última
        if a["palabras"] > 2 and difflib.SequenceMatcher(None, [plain(w) for w in a["texto"].split()], [plain(w) for w in b["texto"].split()]).ratio() > 0.7:
            a["usar"], a["tipo"], a["motivo"] = False, "sobra", f"se repite mejor en la {b['n']}"
    total = lambda: sum(x["b"] - x["a"] for x in ps if x["usar"])  # noqa: E731
    for x in sorted((x for x in ps if x["usar"]), key=lambda x: (x["peso"], -x["n"])):
        if total() <= target:
            break
        x["usar"], x["motivo"] = False, x["motivo"] + "; no cabe en la duración pedida"
    out = {"medio": mid, "objetivo": target, "duracion": round(total(), 2), "original": m["duracion"], "frases": [{k: x[k] for k in ("n", "a", "b", "texto", "clave", "tipo", "motivo", "usar")} for x in ps]}
    write_json(p.root / "analisis" / f"{mid}.propuesta.json", out)
    return out


def load(p, mid):
    f = p.root / "analisis" / f"{mid}.propuesta.json"
    if not f.is_file():
        raise VSError(f"Todavía no hay propuesta para {mid}. Pídela con: cutlist {mid}")
    return read_json(f)


def _cap(text, n):
    """Recorta por una palabra entera, sin dejar un ** abierto."""
    if len(text) <= n:
        return text
    t = text[: n - 1].rsplit(" ", 1)[0].rstrip(",;:")
    return (t.replace("**", "") if t.count("**") % 2 else t) + "…"


def scene_for(x, i, photos, last):
    """Plantilla que le va a cada frase. Alterna papeles para que dos seguidas no se parezcan."""
    text, kind = x["clave"], x["tipo"]
    paper = ("carbon", "crema")[i % 2]
    if kind == "contraste":
        m = SPLIT.search(x["texto"])
        a, b = x["texto"][: m.start()].strip(" ,;:"), x["texto"][m.end():].strip(" ,;:")
        if a and b:
            return {"tipo": "partida", "texto": _cap(a, 70), "otro": _cap(mark(b), 70)}
    if kind == "llamada" or last and kind == "gancho":
        return {"tipo": "titular", "texto": _cap(text, 110), "letra": "condensada", "alinea": "centro", "fondo": {"tipo": "acento"}}
    if kind == "dato" and number(x["texto"]):
        return {"tipo": "fantasma", "palabra": number(x["texto"])[:14], "texto": _cap(text, 100), "fondo": {"tipo": paper}}
    if photos and kind in ("idea", "paso", "gancho") and i % 3 != 0:
        return {"tipo": "recorte", "texto": _cap(text, 80), "medio": photos[i % len(photos)], "forma": ("arco", "circulo", "sesgo", "bloque")[i % 4], "fondo": {"tipo": "crema"}}
    if i == 0:
        return {"tipo": "titular", "texto": _cap(text, 110), "figura": "murcielago", "fondo": {"tipo": "carbon"}}
    return {"tipo": "titular", "texto": _cap(text, 110), "alinea": ("izq", "der", "izq", "centro")[i % 4], "figura": ("arcos", "ninguna", "circulo", "marco")[i % 4], "fondo": {"tipo": paper}}


def apply(p, mid, mode="editorial", use=None, preset="vertical1080p30", palette="gotham"):
    """Crea una versión nueva con las frases elegidas (use: números; sin él, las marcadas). No cambia ninguna de las que hay."""
    d, m = load(p, mid), p.media(mid)
    if mode not in MODES:
        raise VSError(f"Modo: usa {' o '.join(MODES)}")
    if use is not None and (not use or set(use) - {x["n"] for x in d["frases"]}):
        raise VSError(f"Frases: números del 1 al {len(d['frases'])}")
    xs = [x for x in d["frases"] if (x["n"] in use if use is not None else x["usar"])]
    if not xs:
        raise VSError("No hay ninguna frase elegida.")
    edge = lambda x: (max(0.0, x["a"] - 0.06), min(m["duracion"], x["b"] + 0.1))  # noqa: E731 - un respiro para no comerse letras
    if mode == "montaje":
        if media.kind_of(m) != "video":
            raise VSError("El montaje necesita un vídeo. Con un audio usa el modo editorial.")
        segs = []
        for x in xs:
            a, b = edge(x)
            if segs and a <= segs[-1]["fin"] + 0.05:
                segs[-1]["fin"], segs[-1]["motivo"] = round(max(b, segs[-1]["fin"]), 3), _cap(segs[-1]["motivo"] + " / " + x["texto"], 160)
            else:
                segs.append({"medio": mid, "inicio": round(a, 3), "fin": round(max(b, a + 0.2), 3), "motivo": f"{KINDS[x['tipo']]}: {x['texto']}"[:160]})
        plan = {"preset": preset, "encaje": "recortar", "segmentos": segs, "subtitulos": {"estilo": "karaoke"}, "audio": {"normalizar": True}}
    else:
        if len(xs) > layers.LIMIT:
            raise VSError(f"Son {len(xs)} frases y caben {layers.LIMIT}. Elige menos o pide una duración más corta.")
        if palette not in looks.PALETTES:
            raise VSError(f"Paleta: usa {', '.join(looks.PALETTES)}")
        photos = [k for k, v in p.data["medios"].items() if media.kind_of(v) == "imagen"]
        scenes, caps, t = [], [], 0.0
        for i, x in enumerate(xs):
            a, b = edge(x)
            if i + 1 < len(xs) and xs[i + 1]["n"] == x["n"] + 1:  # la siguiente es la que sigue en la grabación: el corte cae justo donde empieza
                b = max(b if xs[i + 1]["a"] - x["b"] > 0.5 else 0, min(edge(xs[i + 1])[0], x["b"] + 0.5))
            dur = min(12, max(1, math.ceil(round((b - a) * 30, 4)) / 30))  # fotogramas enteros: así no se acumula desfase
            scenes.append({**scene_for(x, i, photos, i == len(xs) - 1), "dur": round(dur, 4), **({"transicion": "empuje" if i % 3 == 2 else "corte"} if i else {})})
            caps.append({"id": f"c{i + 1}", "tipo": "audio", "medio": mid, "ini": round(t, 4), "fin": round(t + min(dur, max(b - a, 0.1)), 4), "desde": round(a, 4), "entra": 0.02, "sale": 0.04})
            t += dur
        plan = {"preset": preset, "motion": {"tema": looks.PALETTES[palette][2], "fondo": {"tipo": looks.PALETTES[palette][3]}, "musica": {"estilo": "ritmo", "arranca": 0, "volumen": 0.35}, "escenas": scenes, "capas": caps}}
    plan["notas"] = f"Propuesta desde lo que se dice en {mid}: {len(xs)} frases"
    good = plans.validate(plan, p)
    return {"plan": p.add_plan(good), "modo": mode, "frases": len(xs), "duracion": round(plans.duration(good), 2)}
