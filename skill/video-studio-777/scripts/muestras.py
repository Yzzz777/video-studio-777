#!/usr/bin/env python3
"""Dibuja con el propio motor la foto de muestra de cada escena, fondo, efecto, transición y filtro que enseña la aplicación."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import logo  # noqa: E402
from vscore import control, hw, looks, media, motion  # noqa: E402
from vscore.editorial import SCENES_ED  # noqa: E402
from vscore import plan as plans  # noqa: E402
from vscore.project import Project  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "assets" / "muestras"
FILTERS = [(0, 0, 0, 0), (-.1, .35, -.45, -.25), (-.03, .22, -.1, .18), (.04, .15, .45, 0), (.04, .05, .1, .5), (0, .08, 0, -.5), (0, .2, -1, 0), (.08, -.25, -.12, .1), (.05, -.12, -.3, .35), (-.04, .3, .6, -.12)]
WORDS = {"texto": "Tu idea\n**aquí.**", "sub": "Con volumen", "nombre": "Marca", "centro": "30", "unidad": "minutos", "comando": "/buscar algo", "boton": "Me gusta", "url": "https://ejemplo.example",
         "destino": "otro.example", "aviso": "¡Ojo!", "sala": "Mi sala", "canal": "general", "usuario": "Tú", "pregunta": "¿Cómo va?", "bot": "Bot", "autor": "Alguien", "antes": "Antes", "despues": "Después",
         "enlace": "tuweb.example", "firma": "Tu firma", "credito": "Creado por", "codigo": "listo --ya", "precio": "120", "sobre": "Una idea", "otro": "Mejor **así**", "etiqueta": "Plano 1"}
SHORT = {"particulas": {"texto": "Hola"}, "aro": {"texto": "**Ya.**"}, "texto3d": {"texto": "HOLA"}, "numero": {"hasta": 108}, "carta": {"nombre": "Dragón"}, "mundo": {"texto": "MI MUNDO"}, "bloques": {"texto": "A jugar"}, "cuenta": {"texto": "¡Ya!"},
         "titular": {"texto": "Tu frase\n**manda**", "figura": "murcielago"}, "recorte": {"texto": "Con tu **foto**"}, "fantasma": {"palabra": "777", "texto": "detrás, **enorme**"}, "ficha": {"texto": "Tus **datos**", "items": ["Uno|1", "Dos|2", "Tres|3"]}, "partida": {"texto": "Antes así", "otro": "Ahora **así**"}}


def value(rule, key):
    kind = rule[0]
    if kind == "texto":
        return WORDS.get(key, "Texto").replace("\n", " " if rule[1] < 20 else "\n")[: rule[1]].replace("**", "" if rule[1] < 14 else "**")
    if kind == "numero":
        return max(rule[1], min(rule[2], 5 if key != "tam" else 170))
    if kind == "opcion":
        return rule[1]
    if kind == "medio":
        return "m1"
    if kind == "lista":
        return [x[: rule[3]] for x in ["Uno", "Dos", "Tres", "Cuatro", "Cinco", "Seis"][: max(rule[1], min(3, rule[2]))]]
    if kind == "datos":
        return [{"nombre": n, "valor": v} for n, v in (("Uno", 45), ("Dos", 80), ("Tres", 100))]
    return [{"icono": i, "nombre": n} for i, n in (("voz", "Voz"), ("lupa", "Busca"), ("escudo", "Seguro"), ("corazon", "Gracias"))]


def scene(kind, dur=4):
    fields = {k: value(r, k) for k, (r, need) in motion.SCENES[kind].items() if need or k in ("sub", "unidad", "boton", "accion", "escenario")}
    return {"tipo": kind, "dur": dur, **fields, **SHORT.get(kind, {})}


def cut(ids, group, dark, light, w=540, h=960):
    """Alfa = lo que NO cambia al pasar de fondo negro a blanco."""
    cw, ch = w // 3, h // 4
    # el viñeteado oscurece el blanco: se compara con la esquina de cada casilla
    for i, x in enumerate(ids):
        x0, y0 = i % 3 * cw, i // 3 * ch
        base = max(light[3 * ((y0 + 3) * w + x0 + 3)] - dark[3 * ((y0 + 3) * w + x0 + 3)], 60)
        rows, xs, ys = [], [], []
        for y in range(y0, y0 + ch):
            row = bytearray()
            for q in range(x0, x0 + cw):
                n = 3 * (y * w + q)
                d, li = dark[n:n + 3], light[n:n + 3]
                a = 1 - max(0, sum(li) - sum(d)) / 3 / base
                a = 0 if a < .14 else min(1, (a - .06) / .9)
                if a > .3:
                    xs.append(q - x0)
                    ys.append(y - y0)
                row += bytes([*(min(255, int(v / a)) if a else 0 for v in d), int(a * 255)])
            rows.append(bytes(row))
        if not xs:
            continue
        l, r, t, b = max(0, min(xs) - 2), min(cw, max(xs) + 3), max(0, min(ys) - 2), min(ch, max(ys) + 3)
        (OUT / f"{group}-{x}.png").write_bytes(logo.encode([r_[l * 4:r * 4] for r_ in rows[t:b]], r - l))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    info, phrase = control.info(), {"tipo": "frase", "dur": 3, "texto": "Tu idea\n**aquí.**"}
    look = lambda k: {"tema": looks.PALETTES["gotham"][2], "fondo": {"tipo": "crema" if k in ("recorte", "ficha") else "carbon"}} if k in SCENES_ED else {}  # noqa: E731
    jobs = [("escenas-" + k, {"escenas": [scene(k)], **look(k)}, 3.1 if k != "bandas" else .5) for k in motion.SCENES]
    jobs += [("fondos-" + f["id"], {"escenas": [{"tipo": "lienzo", "dur": 3}], "fondo": {"tipo": f["id"]}, **({"tema": looks.PALETTES["editorial"][2]} if f["id"] in ("crema", "carbon", "acento") else {})}, 1.7) for f in info.get("fondos", []) if f["id"] != "foto"]
    jobs += [("efectos-" + f["id"], {"escenas": [{**phrase, "efectos": [f["id"]]}]}, 1.6) for f in info.get("efectos", [])]
    jobs += [("transiciones-" + f["id"], {"escenas": [scene("logo", 2), {**scene("numero", 3), "transicion": f["id"]}]}, 2.17) for f in info.get("transiciones", [])]
    jobs += [(f"filtros-{i}", {"escenas": [scene("orbita")], "color": dict(zip(("brillo", "contraste", "saturacion", "temperatura"), v))}, 3) for i, v in enumerate(FILTERS)]
    jobs += [("plantillas-" + t["id"], t["motion"], t.get("momento", t["motion"]["escenas"][0]["dur"] * 0.75)) for t in json.loads((OUT.parent / "plantillas.json").read_text(encoding="utf-8"))]
    only = sys.argv[1:]
    bad = []
    with tempfile.TemporaryDirectory(prefix="vs777-muestras-") as d:
        p, tmp = Project.create(Path(d) / "p"), Path(d) / "x.jpg"
        night = Path(d) / "noche.jpg"  # una foto propia para las escenas que la piden
        motion.stills(plans.validate({"motion": {"musica": {"arranca": 0}, "escenas": [{"tipo": "bloques", "dur": 4, "texto": " .", "accion": "saluda", "escenario": "ciudad", "personajes": ["."]}]}}, p), p, [2], [night], p.root / "cache", 720)
        p.import_media(str(night))
        for name, m, t in jobs:
            if only and not any(name.startswith(o) for o in only):
                continue
            try:
                plan = plans.validate({"motion": {"musica": {"arranca": 0}, **m}}, p)
                motion.stills(plan, p, [t], [tmp], p.root / "cache", 360)
                media.run([hw.tool("ffmpeg"), "-v", "error", "-nostdin", "-y", "-i", str(tmp), "-vf", "scale=240:-2" if name.startswith("plantillas") else "crop=iw:iw:0:ih*0.12,scale=240:-2", "-q:v", "5", str(OUT / f"{name}.jpg")])
                print("ok", name, flush=True)
            except Exception as e:  # noqa: BLE001 - una muestra que falle no impide las demás
                bad.append(f"{name}: {e}")
        # pegatinas y formas: sobre negro y sobre blanco, para sacar la transparencia
        for kind, field, group in (("pegatina", "pegatina", "pegatinas"), ("forma", "figura", "formas")):
            ids = [x["id"] for x in info.get(group, []) if not only or any(f"{group}-{x['id']}".startswith(o) for o in only)]
            for k in range(0, len(ids), 12):
                part, shots = ids[k:k + 12], []
                for bg in ("#000000", "#FFFFFF"):
                    caps = [{"id": f"c{i + 1}", "tipo": kind, field: x, "ini": 0, "fin": 3, "ancho": .28, "x": (i % 3 + .5) / 3, "y": (i // 3 + .5) / 4, "entrada": "ninguna", "salida": "ninguna"} for i, x in enumerate(part)]
                    plan = plans.validate({"motion": {"tema": {"fondo": bg}, "musica": {"arranca": 0}, "fondo": {"tipo": "liso"}, "escenas": [{"tipo": "lienzo", "dur": 3}], "capas": caps}}, p)
                    motion.stills(plan, p, [1.5], [tmp], p.root / "cache", 540)
                    shots.append(hw.subprocess.run([hw.tool("ffmpeg"), "-v", "error", "-i", str(tmp), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout)
                cut(part, group, *shots)
                print("ok", group, len(part), flush=True)
    print("\n".join(["fallos:", *bad]) if bad else "todas bien")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, subprocess.SubprocessError):
        pass
    main()
