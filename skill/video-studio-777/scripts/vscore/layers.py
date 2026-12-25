"""Capas: fotos, vídeos, textos y sonidos puestos encima de las escenas de un vídeo animado."""
import math
import os
import re
import shutil

from . import HOME, VSError, elements, hw, media
from . import sounds as audio
from .project import fingerprint

LIMIT, FPS, GROW = 40, 30, 1.08  # GROW: cuánto crece una capa con movimiento lento; igual que en motor.js
SHAPES = ("libre", "redondeada", "circulo")
MOVES = ("ninguna", "aparece", "sube", "zoom", "rebota", "gira", "lateral", "medida")  # medida: con entra_con o sale_con
BLUR = (0, 60)  # desenfoque, en puntos de un lienzo cuyo lado corto mide 1080
# Entrada o salida a medida: campo -> (mínimo, máximo, valor de siempre)
CUSTOM = {"dur": (0.05, 3, 0.5), "desenfoque": (*BLUR, 14), "sube": (-1920, 1920, 60), "lado": (-1920, 1920, 0), "escala": (0.1, 4, 1)}
CURVES = {"suave": (0.2, 0.8, 0.2, 1), "expo": (0.16, 1, 0.3, 1), "lineal": (0, 0, 1, 1), "frena": (0, 0, 0.2, 1), "arranca": (0.6, 0, 1, 0.4), "ambas": (0.65, 0, 0.35, 1), "rebasa": (0.3, 1.6, 0.5, 1), "coge_impulso": (0.5, -0.4, 0.3, 1.3)}
NUMS = {"x": (-0.5, 1.5, 0.5), "y": (-0.5, 1.5, 0.5), "ancho": (0.03, 3, 0.6), "giro": (-360, 360, 0), "opacidad": (0, 1, 1)}
FLAGS = ("cubre", "movimiento", "sombra")
TYPES = {"imagen": ("medio",), "video": ("medio", "desde", "volumen", "velocidad", "alreves", "efectos_audio", "entra", "sale"), "texto": ("texto", "tam", "color", "fondo"), "audio": ("medio", "sonido", "desde", "volumen", "efectos_audio", "velocidad", "entra", "sale")}
TYPES = {k: v + elements.EXTRA.get(k, ()) for k, v in TYPES.items()} | elements.TYPES
COMMON = ("id", "tipo", "ini", "fin", *NUMS, *FLAGS, "forma", "entrada", "salida", "claves", "desenfoque", "entra_con", "sale_con")


def _num(v, a, b, where):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not a <= v <= b:
        raise VSError(f"{where}: número entre {a:g} y {b:g}")
    return round(float(v), 4)


def _known(d, allowed, where):
    if not isinstance(d, dict):
        raise VSError(f"{where}: tiene que ser un objeto")
    extra = set(d) - set(allowed)
    if extra:
        raise VSError(f"{where}: campo no implementado: {', '.join(sorted(extra))}. Admite: {', '.join(allowed)}")


def check_curve(v, where):
    """[x1, y1, x2, y2] de los dos tiradores, o el nombre de una de CURVES."""
    if isinstance(v, str) and v in CURVES:
        v = CURVES[v]
    if not isinstance(v, (list, tuple)) or len(v) != 4:
        raise VSError(f"{where}: cuatro números [x1, y1, x2, y2] o uno de {', '.join(CURVES)}")
    return [_num(x, *((0, 1) if i % 2 == 0 else (-1, 2)), f"{where}[{i}]") for i, x in enumerate(v)]


def check_custom(v, where):
    _known(v, (*CUSTOM, "curva"), where)
    return {**{k: _num(v.get(k, base), a, b, f"{where}.{k}") for k, (a, b, base) in CUSTOM.items()}, "curva": check_curve(v.get("curva", "suave"), f"{where}.curva")}


def check(c, project, w="capa"):
    """Una capa completa, con sus valores por defecto; un campo a null cuenta como no puesto."""
    if not isinstance(c, dict) or not isinstance(c.get("tipo"), str) or c["tipo"] not in TYPES:
        raise VSError(f"{w}.tipo: usa {', '.join(TYPES)}")
    c, kind = {k: v for k, v in c.items() if v is not None}, c["tipo"]
    _known(c, COMMON + TYPES[kind], w)
    if not isinstance(c.get("id"), str) or not re.fullmatch(r"c[0-9]+", c["id"]):
        raise VSError(f"{w}.id: usa c1, c2…")
    out = {"id": c["id"], "tipo": kind}
    for k in ("ini", "fin"):
        if k not in c:
            raise VSError(f"{w}.{k}: falta")
        out[k] = _num(c[k], 0, 3600, f"{w}.{k}")
    long = round(out["fin"] - out["ini"], 4)
    if long < 0.1:
        raise VSError(f"{w}: tiene que durar 0.1 s o más (fin mayor que ini)")
    if kind == "video" and long > 60:
        raise VSError(f"{w}: una capa de vídeo dura 60 s como mucho. Repártela en varias")
    if "sonido" in c:
        if "medio" in c:
            raise VSError(f"{w}: pon medio o sonido, no los dos")
        m = audio.sound(c["sonido"])
        out["sonido"] = c["sonido"]
    elif kind not in ("texto", *elements.TYPES):
        if not isinstance(c.get("medio"), str):
            raise VSError(f"{w}.medio: falta el medio, por ejemplo m2{', o un sonido de la biblioteca' if kind == 'audio' else ''}")
        if project is None:
            raise VSError(f"{w}.medio: hace falta un proyecto con medios importados")
        m = project.media(c["medio"])
        if media.kind_of(m) != kind:
            raise VSError(f"{w}.medio: {c['medio']} es {media.A_KIND[media.kind_of(m)]}; esta capa necesita {media.A_KIND[kind]}")
        out["medio"] = c["medio"]
    if kind in ("video", "audio"):
        out["desde"] = _num(c.get("desde", 0), 0, 36000, f"{w}.desde")
        if out["desde"] >= m["duracion"]:
            raise VSError(f"{w}.desde: {c.get('medio') or c['sonido']} solo dura {m['duracion']:g} s")
        out["volumen"] = _num(c.get("volumen", 1), 0, 1.5, f"{w}.volumen")
        extra = {k: c[k] for k in ("efectos_audio", "velocidad", "entra", "sale") if k in c and (kind, k) != ("video", "velocidad")}
        out |= {k: v for k, v in audio.check(extra, w).items() if k in extra}
        if kind == "video":
            if "velocidad" in c:
                out["velocidad"] = _num(c["velocidad"], 0.25, 4, f"{w}.velocidad")
            if "alreves" in c:
                if not isinstance(c["alreves"], bool):
                    raise VSError(f"{w}.alreves: true o false")
                out["alreves"] = c["alreves"]
        if kind == "video" and audio.pace(out.get("efectos_audio", ())) != 1:
            raise VSError(f"{w}.efectos_audio: en un vídeo no se pueden usar lento ni rapido: el sonido dejaría de ir con la imagen")
    if kind == "texto":
        t = c.get("texto")
        if not isinstance(t, str) or not t.replace("*", "").strip() or len(t) > 120:
            raise VSError(f"{w}.texto: texto de 1 a 120 caracteres")
        out |= {"texto": t, "tam": _num(c.get("tam", 90), 24, 240, f"{w}.tam"), "color": c.get("color", "#FFFFFF")}
        if "fondo" in c:
            out["fondo"] = c["fondo"]
        for k in ("color", "fondo"):
            if k in out and not (isinstance(out[k], str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", out[k])):
                raise VSError(f"{w}.{k}: color #RRGGBB")
    for k, (a, b, base) in NUMS.items():
        out[k] = _num(c.get(k, base), a, b, f"{w}.{k}")
    for k in FLAGS:
        out[k] = c.get(k, False)
        if not isinstance(out[k], bool):
            raise VSError(f"{w}.{k}: true o false")
    for k, base, ok in (("forma", "libre", SHAPES), ("entrada", "aparece", MOVES), ("salida", "aparece", MOVES)):
        out[k] = c.get(k, base)
        if out[k] not in ok:
            raise VSError(f"{w}.{k}: usa {', '.join(ok)}")
    if "desenfoque" in c:
        out["desenfoque"] = _num(c["desenfoque"], *BLUR, f"{w}.desenfoque")
    for k, move in (("entra_con", "entrada"), ("sale_con", "salida")):
        if out[move] == "medida":  # si se vuelve a un movimiento de los hechos, lo que se había ajustado sobra
            out[k] = check_custom(c.get(k, {}), f"{w}.{k}")
    out |= elements.check(c, w)
    keys = c.get("claves", [])
    if not isinstance(keys, list) or len(keys) > 20:
        raise VSError(f"{w}.claves: lista de 20 como mucho")
    out["claves"] = []
    for i, q in enumerate(keys):
        _known(q, ("t", *NUMS, "desenfoque", "curva"), f"{w}.claves[{i}]")
        if "t" not in q:
            raise VSError(f"{w}.claves[{i}].t: falta el segundo, contado desde ini")
        out["claves"].append({"t": _num(q["t"], 0, 3600, f"{w}.claves[{i}].t"),
                              **{k: _num(q[k], *NUMS[k][:2], f"{w}.claves[{i}].{k}") for k in NUMS if k in q},
                              **({"desenfoque": _num(q["desenfoque"], *BLUR, f"{w}.claves[{i}].desenfoque")} if "desenfoque" in q else {}),
                              **({"curva": check_curve(q["curva"], f"{w}.claves[{i}].curva")} if q.get("curva") is not None else {})})
    out["claves"].sort(key=lambda q: q["t"])
    return out


def check_all(cs, project, where="motion.capas"):
    if not isinstance(cs, list) or len(cs) > LIMIT:
        raise VSError(f"{where}: lista de {LIMIT} capas como mucho")
    out = [check(c, project, f"{where}[{i}]") for i, c in enumerate(cs)]
    ids = [c["id"] for c in out]
    if len(set(ids)) != len(ids):
        raise VSError(f"{where}: hay ids repetidos: {', '.join(sorted({i for i in ids if ids.count(i) > 1}))}")
    return out


def free_id(cs):
    n = 1
    while any(c["id"] == f"c{n}" for c in cs):
        n += 1
    return f"c{n}"


# --- dibujo: las mismas cuentas que hace motor.js ---
def on(c, t):
    return c["ini"] - 1e-6 <= t < c["fin"] - 1e-6


def frame(c, t):
    """Fotograma del vídeo de la capa que toca en el segundo t. Si el original se acaba, se queda el último."""
    v = min(1, c.get("velocidad", 1))  # más rápido que 1 ya se extrae saltando fotogramas; más lento, se repiten
    n = max(0, math.floor((t - c["ini"]) * FPS * v + 0.01))
    return max(0, min(c["tope"], math.floor(c["largo"] * FPS * v + 0.01) - 1) - n) if c.get("alreves") else min(c["tope"], n)


def frame_size(c, m, size):
    """(ancho, alto, recorte): el tamaño al que se verá, sin ampliar nunca el original."""
    even = lambda x: max(2, round(x / 2) * 2)  # noqa: E731
    w = max([q["ancho"] for q in c["claves"] if "ancho" in q] or [c["ancho"]]) * size[0] * (GROW if c["movimiento"] else 1)
    box = size if c["cubre"] else (w, w if c["forma"] == "circulo" else w * m["alto"] / m["ancho"])
    k = min(1, max(box[0] / m["ancho"], box[1] / m["alto"]), 1920 / max(m["ancho"], m["alto"]))
    a, b = even(m["ancho"] * k), even(m["alto"] * k)
    if not c["cubre"] and c["forma"] != "circulo":
        return [a, b, a, b]
    k = min(1, a / box[0], b / box[1])
    return [a, b, min(a, even(box[0] * k)), min(b, even(box[1] * k))]


def scene(m, project, size, total, cache):
    """Capas que se ven, listas para la página: (datos, archivos que puede pedir, vídeos por extraer)."""
    shown, files, video = [], {}, {}
    for c in m.get("capas", []):
        if c["tipo"] == "audio" or c["ini"] >= total:
            continue
        d = {k: v for k, v in c.items() if k not in ("volumen", "efectos_audio", "entra", "sale")} | {"fin": min(c["fin"], total)}
        if c["tipo"] not in ("texto", *elements.TYPES):
            info, src = project.media(c["medio"]), project.check_original(c["medio"])
            d |= {"huella": info["sha256"], "an": info["ancho"], "al": info["alto"]}
            if c["tipo"] == "imagen":
                files[f"medio/{c['medio']}"] = (src, "image/" + src.suffix[1:].lower().replace("jpg", "jpeg"))
            else:
                step = max(1, c.get("velocidad", 1))  # segundos del original entre fotogramas, en treintavos
                d |= {"tope": max(0, math.floor((info["duracion"] - c["desde"]) * FPS / step + 0.01) - 1), "largo": round(c["fin"] - c["ini"], 4)}
                dims = frame_size(c, info, size)
                video[c["id"]] = {"src": src, "medio": c["medio"], "desde": c["desde"], "dims": dims, "n": set(), "paso": step,
                                  "dir": cache / f"capa-{fingerprint(['capa1', info['sha256'], c['desde'], dims, *([step] if step > 1 else [])])[:20]}"}
        shown.append(d)
    return shown, files, video


def want(shown, video, times):
    """Apunta qué fotogramas de cada vídeo hacen falta en esos instantes."""
    times = list(times)
    for c in shown:
        if c["id"] in video:
            video[c["id"]]["n"] |= {frame(c, t) for t in times if on(c, t)}


def extract(run, video):
    """Saca con FFmpeg los fotogramas que falten. 'run' recibe los argumentos y la carpeta de trabajo."""
    for v in video.values():
        folder, todo = v["dir"], sorted(n for n in v["n"] if not (v["dir"] / f"{n}.jpg").is_file())
        runs = []
        for n in todo:
            if runs and n - runs[-1][1] <= FPS // 2:
                runs[-1][1] = n
            else:
                runs.append([n, n])
        (w, h, cw, ch), rate = v["dims"], FPS / v["paso"]
        for a, b in runs:
            tmp = folder.with_name(folder.name + ".part")
            for back in (1, 10):  # se empieza a leer un poco antes: así cada fotograma es el mismo pidas el trozo que pidas
                shutil.rmtree(tmp, ignore_errors=True)
                tmp.mkdir(parents=True)
                t0 = v["desde"] + a / rate
                lead = min(math.floor(t0 * rate), math.ceil(back * rate))
                args = ["-v", "error", *media.SAFE_INPUT, "-ss", f"{t0 - lead / rate:.6f}", "-i", str(v["src"]), "-an", "-sn", "-dn", "-filter:v",
                     f"fps={rate:.6f}:start_time=0,tpad=stop=-1:stop_mode=clone,trim=start_frame={lead}:end_frame={lead + b - a + 1},setpts=PTS-STARTPTS,"
                     f"scale={w}:{h}:out_color_matrix=bt601:out_range=full{'' if (w, h) == (cw, ch) else f',crop={cw}:{ch}'},setsar=1",
                     "-fps_mode", "passthrough", "-frames:v", str(b - a + 1), "-q:v", "4", "-f", "image2", "-start_number", str(a), "%d.jpg"]
                try:
                    run(args, tmp)
                except VSError as e:  # justo al final del original puede no haber imagen: se repite leyendo desde más atrás
                    if back > 1 or type(e) is not VSError:
                        raise
                if (tmp / f"{b}.jpg").is_file():
                    break
            folder.mkdir(exist_ok=True)
            for f in tmp.iterdir():
                os.replace(f, folder / f.name)
            shutil.rmtree(tmp, ignore_errors=True)
        if any(not (folder / f"{n}.jpg").is_file() for n in v["n"]):
            raise VSError(f"No se pueden leer los fotogramas de {v['medio']} desde el segundo {v['desde']:g}.")
        if folder.is_dir():
            os.utime(folder)


def quick(args, cwd):
    return media.run([hw.tool("ffmpeg"), "-hide_banner", "-nostdin", "-y", *args], timeout=240, cwd=cwd)


def disk(m, project, size):
    """Bytes que ocuparán, como mucho, los fotogramas de las capas de vídeo."""
    n = 0
    for c in m.get("capas", []):
        if c["tipo"] == "video":
            d = frame_size(c, project.media(c["medio"]), size)
            n += (c["fin"] - c["ini"]) * FPS * d[2] * d[3] * 0.25
    return n


def library_wav(sid, project):
    """Un sonido de la biblioteca: el que ya haya preparado la aplicación o, si no, uno en la caché del proyecto."""
    ready = HOME / "motor" / "sonidos" if HOME else None
    return audio.render(sid, ready if ready and any(ready.glob(f"sonido-{sid}-{audio.key(sid)}.wav")) else project.root / "cache")


def sounds(m, project, total):
    """Lo que suena de las capas de vídeo y audio."""
    out = []
    for c in m.get("capas", []):
        if c["tipo"] not in ("video", "audio") or not c["volumen"] or c["ini"] >= total:
            continue
        room = min(c["fin"], total) - c["ini"]
        if "sonido" in c:
            out.append(audio.layer(c, library_wav(c["sonido"], project), audio.key(c["sonido"]), audio.sound(c["sonido"])["duracion"] - c["desde"], room))
        elif (info := project.media(c["medio"]))["audio"] and not c.get("alreves"):
            v = c.get("velocidad", 1) if c["tipo"] == "video" else 1
            s = audio.layer({k: x for k, x in c.items() if v == 1 or k != "velocidad"}, project.check_original(c["medio"]), info["sha256"], (info["duracion"] - c["desde"]) / v, room)
            out.append(s if v == 1 else {**s, "ritmo": round(s.get("ritmo", 1) * v, 6), "tempo": v})  # el sonido va con la imagen y conserva el tono
    return out
