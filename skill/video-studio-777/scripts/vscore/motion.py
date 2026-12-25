"""Motion graphics: un navegador sin ventana dibuja cada fotograma y FFmpeg lo codifica por fragmentos."""
import contextlib
import http.server
import json
import os
import queue
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
import wave
from pathlib import Path

from . import VERSION, VSError, elements, hw, layers, looks, media, subs, voices
from . import sounds as audio
from .project import fingerprint, read_json, sha256, write_json
from .scenes3d import EFFECTS3D, SCENES3D
from .editorial import EFFECTS_ED, SCENES_ED, cues

ASSETS = Path(__file__).resolve().parents[2] / "assets" / "motion"
ICONS = {"enlace", "voz", "evento", "escudo", "idioma", "lupa", "aviso", "corazon"}
THEME = {"fondo": "#06050E", "a": "#8B5CF6", "b": "#22D3EE", "clave": "#FFC93C"}
RESOURCES = {"avatar": {".png", ".jpg", ".jpeg", ".webp"}, "fuente": {".woff2", ".ttf", ".otf"},
             **{k: {".woff2", ".ttf", ".otf"} for k in ("fuente_mono", "fuente_serif", "fuente_condensada")}}
FONTS = {"fuente": "VS", "fuente_mono": "VSMono", "fuente_serif": "VSSerif", "fuente_condensada": "VSCondensada"}
CHUNK_SECONDS = 4
# Formatos de los vídeos animados: (nombre, para qué). Las medidas están en plan.PRESETS.
FORMATS = {
    "vertical1080p30": ("Vertical 9:16", "TikTok, Reels, Shorts e historias"), "vertical720p30": ("Vertical 9:16 ligero", "Lo mismo, más rápido de exportar"),
    "1080p30": ("Horizontal 16:9", "YouTube, web y pantallas"), "720p30": ("Horizontal 16:9 ligero", "Lo mismo, más rápido de exportar"),
    "cuadrado1080p30": ("Cuadrado 1:1", "Publicaciones de Instagram y Facebook"), "retrato1080p30": ("Retrato 4:5", "Publicaciones de Instagram a toda la altura"),
    "vertical1080p60": ("Vertical 9:16 a 60 fps", "El movimiento más fluido; tarda el doble en exportar"), "vertical720p60": ("Vertical 9:16 ligero a 60 fps", "Fluido y más rápido de exportar"),
    "1080p60": ("Horizontal 16:9 a 60 fps", "YouTube a 60 fotogramas; tarda el doble en exportar"),
}
SCRIPTS = ("motor.js", "fondos.js", "efectos.js", "tresd.js", "elementos.js", "editorial.js", "estilos_musica.js", "musica.js", "salida.js")

T = lambda n: ("texto", n)  # noqa: E731
N = lambda a, b: ("numero", a, b)  # noqa: E731
# tipo de escena -> {campo: (regla, obligatorio)}
SCENES = {
    "perdidas": {"texto": (T(80), 1), "total": (N(3, 7), 1)},
    "aro": {"texto": (T(40), 1), "tam": (N(60, 260), 0)},
    "logo": {"nombre": (T(20), 1), "sub": (T(60), 0)},
    "chat": {"texto": (T(60), 1), "canal": (T(24), 1), "usuario": (T(20), 1), "pregunta": (T(34), 1),
             "bot": (T(20), 1), "respuesta": (("lista", 1, 4, 60), 1), "codigo": (T(28), 0), "lado": (("opcion", "izq", "der"), 0)},
    "rueda": {"texto": (T(60), 1), "items": (("lista", 2, 7, 24), 1)},
    "reloj": {"centro": (T(8), 1), "unidad": (T(20), 0), "texto": (T(80), 1)},
    "orbita": {"texto": (T(60), 1), "items": (("iconos", 3, 8), 1)},
    "numero": {"hasta": (N(0, 999999), 1), "desde": (N(0, 999999), 0), "antes": (T(40), 0), "texto": (T(60), 1)},
    "bandas": {"palabras": (("lista", 2, 6, 14), 1)},
    "particulas": {"texto": (T(8), 1), "sub": (T(50), 0)},
    "terminal": {"texto": (T(60), 1), "comando": (T(32), 1), "resultados": (("lista", 1, 3, 40), 1), "boton": (T(20), 0)},
    "enlace": {"texto": (T(60), 1), "url": (T(40), 1), "destino": (T(40), 1), "aviso": (T(22), 1)},
    "voz": {"texto": (T(60), 1), "sala": (T(28), 1), "personas": (("lista", 2, 6, 14), 1), "anfitrion": (T(14), 0), "ajustes": (("lista", 1, 4, 10), 0)},
    "lista": {"texto": (T(60), 1), "items": (("lista", 2, 6, 34), 1)},
    "comparacion": {"texto": (T(60), 1), "antes": (T(44), 1), "despues": (T(44), 1), "etiquetas": (("lista", 2, 2, 14), 0)},
    "cita": {"texto": (T(160), 1), "autor": (T(40), 1)},
    "cuenta": {"desde": (N(3, 10), 1), "texto": (T(24), 1)},
    "grafico": {"texto": (T(60), 1), "datos": (("datos", 2, 6), 1), "unidad": (T(8), 0)},
    "lienzo": {},
    "frase": {"texto": (T(110), 1), "sub": (T(70), 0)},
    "cierre": {"nombre": (T(20), 1), "sub": (T(60), 0), "enlace": (T(40), 0), "firma": (T(24), 0), "credito": (T(24), 0)},
}

# Efectos reales de cada escena: (nombre, desde, hasta). Negativo = contado desde el final. Lo muestra el panel.
EFFECTS = {
    "perdidas": [("caída con giro", 1.35, 2.8), ("brillo", 1.5, 0)],
    "aro": [("trazo de luz", 0, 0.75), ("halo", 0.75, 0)],
    "logo": [("rayo de luz", 0, 0.8), ("átomo animado", 0.35, 0), ("brillo que cruza", 1.5, 2.1)],
    "chat": [("perspectiva 3D", 0, 0), ("escritura", 0.35, 1.15)],
    "rueda": [("rueda", 0.2, 0), ("desenfoque de fondo", 0.2, 0)],
    "reloj": [("esfera que se completa", 0, 0), ("estela", 0.1, 0)],
    "orbita": [("órbita con profundidad", 0, 0), ("átomo animado", 0.1, 0)],
    "numero": [("contador", 0.1, 1.25), ("rayos de velocidad", 0, 2)],
    "bandas": [("franjas en diagonal", 0, 0), ("golpe de zoom", 0, 0)],
    "particulas": [("partículas", 0, 1.35), ("explosión", -0.5, 0), ("rayos de velocidad", 0.9, 0)],
    "terminal": [("escritura", 0.4, 1.25), ("tarjetas que entran", 1.45, 2.3), ("puntero y clic", 2.3, 3.5)],
    "enlace": [("escáner", 0.6, 1.7), ("temblor", 1.75, 2.3), ("sello", 2.35, 2.6)],
    "voz": [("rebote", 0.45, 2), ("onda de voz", 1, 0)],
    "lista": [("tarjetas que entran", 0.2, 1), ("marcas una a una", 0.9, 0)],
    "comparacion": [("paneles que entran", 0.2, 1), ("barrido de luz", 1.3, 2)],
    "cita": [("comillas de luz", 0, 0.8)],
    "cuenta": [("cuenta atrás", 0, -1.1), ("explosión", -1.1, 0)],
    "grafico": [("barras que crecen", 0.4, 1.9)],
    "lienzo": [],
    "frase": [("estelas en órbita", 0, 0)],
    "cierre": [("átomo animado", 0, 0), ("corona de rayos", 0, 0), ("fundido a negro", -0.5, 0)],
}
SCENES |= SCENES3D | SCENES_ED
EFFECTS |= EFFECTS3D | EFFECTS_ED
TRANSITIONS = tuple(looks.TRANSITIONS)
COMMON = {"tipo", "dur", "destello", "transicion", "locucion", "fondo", "efectos"}
CALM = ("frase", "aro", "cita")  # aquí la música descansa; igual que en musica.js
COLOR = ("brillo", "contraste", "saturacion", "temperatura")
ZONES, FINISH = ("sombras", "medios", "luces"), ("vineta", "grano", "nitidez")


def tracks(plan):
    """Pistas de la línea de tiempo, calculadas del plan."""
    m = plan["motion"]
    out = {"escenas": [], "textos": [], "voz": [], "efectos": [], "musica": [], "golpes": [], "capas": []}
    t, starts = 0.0, []
    clip = lambda x: round(max(0.0, x), 3)  # noqa: E731
    for i, e in enumerate(m["escenas"]):
        end = t + e["dur"]
        title = e.get("texto") or e.get("nombre") or " · ".join(e.get("palabras", [])) or e["tipo"]
        out["escenas"].append({"ini": clip(t), "fin": clip(end), "nombre": title, "tipo": e["tipo"]})
        if e["tipo"] != "lienzo":
            out["textos"].append({"ini": clip(t), "fin": clip(end), "nombre": title})
        if e.get("locucion"):
            out["voz"].append({"ini": clip(t), "fin": clip(end), "nombre": re.sub(r"\[([^|\]]+)\|[^\]]+\]", r"\1", e["locucion"])})
        if i:
            tr = e.get("transicion", "zoom")
            out["efectos"].append({"ini": clip(t - looks.BEFORE.get(tr, 0)), "fin": clip(t + 0.4), "nombre": f"transición {tr}"})
            out["golpes"].append(clip(t))
        if e.get("destello"):
            out["efectos"].append({"ini": clip(t), "fin": clip(t + 0.5), "nombre": "destello"})
        out["efectos"] += [{"ini": clip(t), "fin": clip(end), "nombre": looks.FX[x][0].lower()} for x in e.get("efectos", [])]
        for name, a, b in EFFECTS[e["tipo"]]:
            a, b = max(0, a if a >= 0 else e["dur"] + a), (b if b > 0 else e["dur"] + b)
            if a < e["dur"]:
                out["efectos"].append({"ini": clip(t + a), "fin": clip(t + min(b, e["dur"])), "nombre": name})
        starts.append(t)
        t = end
    out["efectos"].sort(key=lambda x: x["ini"])
    out["capas"] = [{"id": c["id"], "tipo": c["tipo"], "ini": c["ini"], "fin": clip(min(c["fin"], t)), "nombre": audio.sound(c["sonido"])["nombre"] if c.get("sonido") else elements.title(c)}
                    for c in m.get("capas", []) if c["ini"] < t]
    k = min(m["musica"]["arranca"], len(starts) - 1)
    marks = [(0.0, "intro")] if k else []
    for i in range(k, len(starts)):
        name = "calma" if m["escenas"][i]["tipo"] in CALM else "ritmo"
        if not marks or marks[-1][1] != name:
            marks.append((starts[i], name))
    for i, (a, name) in enumerate(marks):
        out["musica"].append({"ini": clip(a), "fin": clip(marks[i + 1][0] if i + 1 < len(marks) else t), "nombre": name})
    return out


def _value(v, rule, where):
    kind = rule[0]
    if kind == "texto":
        if not isinstance(v, str) or not v.strip() or len(v) > rule[1]:
            raise VSError(f"{where}: texto de 1 a {rule[1]} caracteres")
    elif kind == "numero":
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not rule[1] <= v <= rule[2]:
            raise VSError(f"{where}: número entre {rule[1]} y {rule[2]}")
    elif kind == "medio":
        if not isinstance(v, str) or not re.fullmatch(r"m[0-9]+", v):
            raise VSError(f"{where}: la foto, por ejemplo m2")
    elif kind == "opcion":
        if v not in rule[1:]:
            raise VSError(f"{where}: usa {' o '.join(rule[1:])}")
    else:
        if not isinstance(v, list) or not rule[1] <= len(v) <= rule[2]:
            raise VSError(f"{where}: lista de {rule[1]} a {rule[2]} elementos")
        for i, x in enumerate(v):
            if kind == "lista":
                _value(x, T(rule[3]), f"{where}[{i}]")
            elif kind == "datos":
                if not isinstance(x, dict) or set(x) != {"nombre", "valor"}:
                    raise VSError(f"{where}[{i}]: {{nombre, valor}}")
                _value(x["nombre"], T(18), f"{where}[{i}].nombre")
                _value(x["valor"], N(0, 1e9), f"{where}[{i}].valor")
            elif not isinstance(x, dict) or set(x) != {"icono", "nombre"} or x["icono"] not in ICONS:
                raise VSError(f"{where}[{i}]: {{icono, nombre}} con icono de: {', '.join(sorted(ICONS))}")
            else:
                _value(x["nombre"], T(24), f"{where}[{i}].nombre")
    return v


def check_theme(t):
    theme = {**THEME, **t} if isinstance(t, dict) else {}
    if set(theme) != set(THEME) or not all(isinstance(v, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", v) for v in theme.values()):
        raise VSError(f"motion.tema: colores #RRGGBB para {', '.join(THEME)}")
    return theme


def check_music(m, scenes):
    style = audio.check_style(m.get("estilo", "ritmo"))
    music = {"estilo": style, "bpm": audio.tempo(style), "arranca": 2, "volumen": 1.0, **m}
    if set(music) != {"estilo", "bpm", "arranca", "volumen"}:
        raise VSError("motion.musica: solo estilo, bpm, arranca y volumen")
    _value(music["volumen"], N(0, 1.5), "motion.musica.volumen")
    _value(music["bpm"], N(70, 180), "motion.musica.bpm")
    if not isinstance(music["arranca"], int) or music["arranca"] < 0:
        raise VSError("motion.musica.arranca: número de escena, desde 0")
    return music


def check_color(c, where="motion.color", grade=True):
    """Los cuatro ajustes de siempre y, en vídeos animados, además tonos por zonas, viñeta, grano y nitidez (solo salen si se ponen)."""
    more = (*ZONES, *FINISH) if grade else ()
    if not isinstance(c, dict) or set(c) - set(COLOR) - set(more):
        raise VSError(f"{where}: usa {', '.join((*COLOR, *more))}")
    out = {k: round(float(_value(c.get(k, 0), N(-1, 1), f"{where}.{k}")), 3) for k in COLOR}
    for k in ZONES:
        if k in c:
            z = c[k]
            if not isinstance(z, dict) or set(z) - {"color", "fuerza"} or not isinstance(z.get("color"), str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", z["color"]):
                raise VSError(f"{where}.{k}: {{color: #RRGGBB, fuerza: 0 a 1}}")
            out[k] = {"color": z["color"], "fuerza": round(float(_value(z.get("fuerza", 0.5), N(0, 1), f"{where}.{k}.fuerza")), 3)}
    return out | {k: round(float(_value(c[k], N(0, 1), f"{where}.{k}")), 3) for k in FINISH if k in c}


def toned(color):
    return color if color and any(v["fuerza"] if isinstance(v, dict) else v for v in color.values()) else None


def check_scene(e, w="escena", project=None):
    if not isinstance(e, dict) or e.get("tipo") not in SCENES:
        raise VSError(f"{w}.tipo: usa {', '.join(SCENES)}")
    spec = SCENES[e["tipo"]]
    extra = set(e) - set(spec) - COMMON
    if extra:
        raise VSError(f"{w}: campo no implementado: {', '.join(sorted(extra))}. Admite: {', '.join([*spec, *sorted(COMMON - {'tipo'})])}")
    _value(e.get("dur"), N(1, 12), w + ".dur")
    if not isinstance(e.get("destello", False), bool):
        raise VSError(f"{w}.destello: true o false")
    if e.get("transicion", "zoom") not in TRANSITIONS:
        raise VSError(f"{w}.transicion: usa {', '.join(TRANSITIONS)}")
    if "locucion" in e:
        _value(e["locucion"], T(240), w + ".locucion")
    if "efectos" in e:
        looks.check_fx(e["efectos"], w + ".efectos")
    if "fondo" in e:
        e = {**e, "fondo": looks.check_background(e["fondo"], project, w + ".fondo")}
    if e["tipo"] == "cuenta" and isinstance(e.get("desde"), (int, float)) and e["dur"] < e["desde"] * 0.4 + 1:
        raise VSError(f"{w}: una cuenta desde {e['desde']:g} necesita {e['desde'] * 0.4 + 1:g} s o más")
    for f, (rule, need) in spec.items():
        if f in e:
            _value(e[f], rule, f"{w}.{f}")
            if rule[0] == "medio":
                if project is None:
                    raise VSError(f"{w}.{f}: hace falta un proyecto con fotos importadas")
                if media.kind_of(project.media(e[f])) != "imagen":
                    raise VSError(f"{w}.{f}: {e[f]} no es una foto")
        elif need:
            raise VSError(f"{w}.{f}: falta")
    return e


def validate(plan, project=None):
    extra = set(plan) - {"formato", "preset", "motion", "audio", "notas"}
    if extra:
        raise VSError(f"plan de motion: campo no admitido: {', '.join(sorted(extra))}")
    preset = plan.get("preset", "vertical1080p30")
    if preset not in FORMATS:
        raise VSError(f"plan.preset: un vídeo animado puede ser {', '.join(FORMATS)}")
    m = plan["motion"]
    known = {"tema", "musica", "recursos", "escenas", "voz", "subtitulos", "capas", "color", "fondo"}
    if not isinstance(m, dict) or set(m) - known:
        raise VSError(f"motion: solo admite {', '.join(sorted(known))}")
    res = {}
    for k, v in m.get("recursos", {}).items():
        p = Path(str(v["ruta"] if isinstance(v, dict) else v)).resolve()
        if k not in RESOURCES or p.suffix.lower() not in RESOURCES[k] or not p.is_file() or p.stat().st_size > 20e6:
            raise VSError(f"motion.recursos.{k}: archivo no válido o no admitido")
        res[k] = {"ruta": str(p), "sha256": sha256(p)}
    scenes = m.get("escenas")
    if not isinstance(scenes, list) or not 1 <= len(scenes) <= 60:
        raise VSError("motion.escenas: de 1 a 60 escenas")
    out = {"tema": check_theme(m.get("tema", {})), "musica": check_music(m.get("musica", {}), scenes), "recursos": res,
           "escenas": [check_scene(e, f"escenas[{i}]", project) for i, e in enumerate(scenes)]}
    if m.get("voz"):
        out["voz"] = voices.check(m["voz"], "motion.voz")
    if m.get("subtitulos"):
        out["subtitulos"] = subs.check(m["subtitulos"], "motion.subtitulos")
    if m.get("capas"):
        out["capas"] = layers.check_all(m["capas"], project)
    if m.get("color"):
        out["color"] = check_color(m["color"])
    if m.get("fondo"):
        out["fondo"] = looks.check_background(m["fondo"], project, "motion.fondo")
    return {"preset": preset, "motion": out}


def duration(plan):
    return sum(e["dur"] for e in plan["motion"]["escenas"])


# Un navegador lo más ligero posible: sin extensiones, sincronización ni servicios de fondo.
FLAGS = ["--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync", "--disable-background-networking", "--disable-component-update", "--disable-default-apps", "--mute-audio",
         "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-breakpad", "--disk-cache-size=1048576"]


def browser(prefer="chrome"):
    names = ["chrome", "google-chrome", "chromium", "chromium-browser", "msedge", "microsoft-edge"]
    paths = [Path(os.environ.get(v, "")) / s for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")
             for s in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")] if hw.WIN else []
    paths.sort(key=lambda p: prefer not in p.name)
    found = next((str(p) for p in paths if p.is_file()), None) or next(filter(None, map(shutil.which, names)), None)
    if not found:
        raise VSError("Hace falta Chrome, Edge o Chromium para los motion graphics.")
    return found


class Session:
    """Servidor en 127.0.0.1 con clave de un solo uso: recibe los fotogramas y los pasa a FFmpeg."""

    def __init__(self, job, work, files, targets, wav, enc, fps):
        self.job, self.work, self.files, self.targets = job, work, files, targets
        self.wav, self.enc, self.fps = wav, enc, fps
        self.events, self.lock = queue.Queue(), threading.Lock()
        self.proc = self.err = self.failure = None
        self.current, self.expected, self.last, self.opened = -1, 0, time.monotonic(), None  # opened: cuándo se ha abierto la página
        self.step = self.last  # último avance de verdad; 'last' es la última señal de vida
        self.frames, self.gop = {}, fps * 2  # frames: id de capa -> carpeta con sus fotogramas
        self.go, self.cut = threading.Event(), threading.Event()  # el trabajo y los fotogramas de las capas pueden llegar con la página ya abierta
        if work is not None:
            self.go.set()
            self.cut.set()
        self.token = secrets.token_urlsafe(24)
        self.low_ram = hw.memory_mb()[1]

    def frame(self, k, i, data):
        with self.lock:
            if self.failure:
                raise self.failure
            self.job.check()
            if self.failure:
                raise self.failure
            if i == 0 and k == self.current + 1:
                self.close_chunk()
                self.open_chunk(k)
            if k != self.current or i != self.expected or data[:2] != b"\xff\xd8":
                raise VSError("Fotograma fuera de orden.")
            self.proc.stdin.write(data)
            self.expected += 1
            self.job.done += 1
            self.last = self.step = time.monotonic()
            self.job.snapshot(data)
            if i % 15 == 0:
                self.low_ram = min(self.low_ram, hw.memory_mb()[1])
            first = self.work["fragmentos"][k][0]
            self.job.drawn((first + i) / self.fps, 0.95, self.scene((first + i) / self.fps))

    def wait(self, web, job=None):
        """Espera al final. Un equipo cargado puede ir muy lento: mientras el navegador viva y dé señales, se le deja seguir."""
        while True:
            try:
                e = self.events.get(timeout=1)
                if e:
                    raise e
                return
            except queue.Empty:
                if job and job.check():  # ha estado en pausa: el silencio era esperado
                    self.last = self.step = time.monotonic()
                now = time.monotonic()
                if web.poll() is not None:
                    raise VSError("El navegador que dibuja se ha cerrado antes de tiempo. Repite: lo ya hecho se conserva.") from None
                if now - self.last > (90 if self.opened else 300) or now - self.step > 600:
                    raise VSError("El motor de motion no responde: el equipo está muy ocupado. Cierra programas y repite; lo ya hecho se conserva.") from None

    def scene(self, t):
        es, a = self.work["guion"]["escenas"], 0.0
        for i, e in enumerate(es, 1):
            a += e["dur"]
            if t < a - 1e-6 or i == len(es):
                return f"escena {i} de {len(es)} · {e['tipo']}"

    def open_chunk(self, k):
        self.job.fragment(self.targets[k][0], "dibujando")
        self.current, self.expected = k, 0
        self.err = tempfile.TemporaryFile()
        cmd = [hw.tool("ffmpeg"), "-hide_banner", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg",
               "-framerate", str(self.fps), "-i", "pipe:0", "-an", "-vf",
               "scale=in_range=full:in_color_matrix=bt601:out_range=tv:out_color_matrix=bt709", *self.enc,
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
               "-g", str(self.gop), "-video_track_timescale", str(self.fps * 512), "-f", "mov",
               str(self.targets[k][1])]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=self.err, **hw.POPEN_FLAGS)

    def close_chunk(self):
        if not self.proc:
            return
        self.proc.stdin.close()
        code = self.proc.wait(timeout=60)
        self.job.peak = max(self.job.peak, hw.peak_mb(self.proc) or 0)
        self.err.seek(0)
        log = self.err.read().decode("utf-8", "replace")
        self.err.close()
        self.proc = None
        final, part, n = self.targets[self.current]
        if code or self.expected != n:
            raise VSError(f"FFmpeg ha fallado al codificar: {log[-600:]}")
        os.replace(part, final)
        self.job.fragment(final, "listo")

    def abort(self):
        with self.lock:
            if self.proc:
                self.proc.kill()
                self.proc.wait()
                with contextlib.suppress(OSError):
                    self.proc.stdin.close()
                self.proc = None
                self.err.close()

    def handler(self):
        ses = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            timeout = 120

            def log_message(self, *a):
                pass

            def reply(self, code, body=b"", kind="text/plain"):
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def route(self):
                host = f"127.0.0.1:{self.server.server_port}"
                pre = f"/{ses.token}/"
                return self.path[len(pre):] if self.headers.get("Host") == host and self.path.startswith(pre) else None

            def do_GET(self):
                r = self.route()
                if r == "trabajo":
                    ses.opened = ses.last = ses.step = time.monotonic()
                    ses.go.wait(120)
                    return self.reply(200, json.dumps(ses.work).encode(), "application/json")
                if r in ses.files:
                    p, kind = ses.files[r]
                    return self.reply(200, Path(p).read_bytes(), kind)
                shot = re.fullmatch(r"capa/(c\d+)/(\d{1,6})", r or "")
                if shot:
                    ses.cut.wait(120)
                if shot and shot[1] in ses.frames and (f := ses.frames[shot[1]] / f"{int(shot[2])}.jpg").is_file():
                    return self.reply(200, f.read_bytes(), "image/jpeg")
                self.reply(404)

            def do_POST(self):
                r, size = self.route(), int(self.headers.get("Content-Length", 0))
                if r is None or size > 60_000_000:
                    self.close_connection = True
                    return self.reply(404)
                data = self.rfile.read(size)
                try:
                    if r == "audio":
                        tmp = ses.wav.with_suffix(".tmp")
                        tmp.write_bytes(data)
                        os.replace(tmp, ses.wav)
                        ses.job.music(ses.wav)
                        ses.last = ses.step = time.monotonic()
                    elif r == "vivo":  # la página sigue en marcha aunque tarde
                        ses.last = time.monotonic()
                    elif re.fullmatch(r"latido/\d{1,3}", r):  # la música avanza
                        ses.job.write(musica=int(r[7:]))
                        ses.last = ses.step = time.monotonic()
                    elif r == "fin":
                        with ses.lock:
                            ses.close_chunk()
                        ses.events.put(None)
                    elif r == "error":
                        raise VSError("El motor de motion ha fallado: " + data.decode("utf-8", "replace"))
                    else:
                        m = re.fullmatch(r"fotograma/(\d+)/(\d+)", r)
                        if not m:
                            return self.reply(404)
                        ses.frame(int(m[1]), int(m[2]), data)
                except Exception as e:  # noqa: BLE001 - se vuelve a lanzar en el hilo principal
                    if not ses.failure:
                        ses.failure = e
                        ses.events.put(e)
                    return self.reply(409)
                self.reply(200)

        return Handler


def profile():
    """Carpeta del navegador sin ventana. Se reaprovecha: crearla y borrarla cada vez cuesta segundos. Devuelve (carpeta, hay que borrarla)."""
    fixed = Path(tempfile.gettempdir()) / "vs777-nav"
    try:
        if (fixed / "lockfile").exists():
            os.remove(fixed / "lockfile")  # si otro navegador la está usando, Windows no deja
        fixed.mkdir(exist_ok=True)
        return str(fixed), False
    except OSError:
        return tempfile.mkdtemp(prefix="vs777-nav-"), True


@contextlib.contextmanager
def engine(ses, *more):
    """Sirve la página del motor y abre un navegador sin ventana; al salir cierra solo lo que ha abierto. more: opciones de más para el navegador."""
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), ses.handler())
    srv.daemon_threads = True
    srv.handle_error = lambda *a: None  # el navegador corta conexiones al cerrarse; los fallos reales van por 'failure'
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    folder, throw = profile()
    web = leash = None
    try:
        web = subprocess.Popen([browser(), "--headless=new", f"--user-data-dir={folder}", *FLAGS, *more, "--window-size=400,300", f"http://127.0.0.1:{srv.server_port}/{ses.token}/"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **hw.POPEN_FLAGS)
        leash = hw.Leash(web)
        ses.last = ses.step = time.monotonic()
        yield web
    finally:
        srv.shutdown()
        srv.server_close()
        ses.abort()
        if web:
            close(web, leash)
        if throw:
            for _ in range(10):
                shutil.rmtree(folder, ignore_errors=True)
                if not os.path.exists(folder):
                    break
                time.sleep(0.3)


def close(web, leash):
    """Cierra el navegador que hemos abierto y sus procesos hijos, y nada más."""
    if leash and leash.cut():  # Windows ya los está cerrando: no hace falta esperar
        return
    if hw.WIN:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(web.pid)], capture_output=True, **hw.POPEN_FLAGS)
    else:
        web.terminate()
    with_timeout(web)


def scripts():
    return {"": (ASSETS / "index.html", "text/html; charset=utf-8")} | {js: (ASSETS / js, "text/javascript; charset=utf-8") for js in SCRIPTS}


def page(m, size, words, project, cache, **more):
    """Archivos que puede pedir la página, el trabajo que tiene que hacer y los vídeos de las capas."""
    files = scripts()
    fonts, images = {}, {}
    for k, v in m["recursos"].items():
        if sha256(v["ruta"]) != v["sha256"]:
            raise VSError(f"El recurso {k} ha cambiado desde que se creó el plan.")
        files[f"recurso/{k}"] = (v["ruta"], "application/octet-stream" if k.startswith("fuente") else "image/" + Path(v["ruta"]).suffix[1:].lower().replace("jpg", "jpeg"))
        if k == "avatar":
            images[k] = f"recurso/{k}"
        else:
            fonts[FONTS[k]] = f"recurso/{k}"
    guion = {k: m[k] for k in ("tema", "musica", "escenas")}
    words = words or subs.heard(m, project)
    guion["escenas"] = [{**e, "tiempos": at} if e["tipo"] in SCENES_ED and (at := cues(e["texto"], words, t, t + e["dur"])) else e for e, t in zip(m["escenas"], voices.starts(m["escenas"]))] if words else m["escenas"]
    with contextlib.suppress(OSError, AttributeError, VSError):  # la línea de tiempo de la aplicación enseña cada palabra en su sitio
        f = project.root / "vivo" / "palabras.json"
        said = [[round(a, 3), round(b, 3), w] for a, b, w in words]
        if f.parent.is_dir() and (read_json(f) if f.is_file() else []) != said:
            write_json(f, said)
    if words and m.get("subtitulos"):
        style = m["subtitulos"]
        # El cierre ya lleva nombre, enlace y firma en pantalla: repetirlo debajo los taparía.
        end = [(t, t + e["dur"]) for t, e in zip(voices.starts(m["escenas"]), m["escenas"]) if e["tipo"] == "cierre"]
        words = [w for w in words if not any(a <= w[0] < b for a, b in end)]
        guion["subs"] = {**style, "y": subs.PLACES[style["posicion"]] if size[1] > size[0] * 1.6 or style["posicion"] != "abajo" else 0.895, "grupos": subs.groups(words, style["palabras"])}
    guion["capas"], own, video = layers.scene(m, project, size, sum(e["dur"] for e in m["escenas"]), cache)
    guion["color"] = toned(m.get("color"))
    guion["fondo"], guion["fotos"] = m.get("fondo"), {}
    for mid, (src, sha) in looks.photos(m, project).items():
        guion["fotos"][mid] = sha
        own[f"medio/{mid}"] = (src, "image/" + src.suffix[1:].lower().replace("jpg", "jpeg"))
    return files | own, {"guion": guion, "fuentes": fonts, "imagenes": images, "ancho": size[0], "alto": size[1], **more}, video


def frame_key(m, guion, a, b):
    """Lo que influye en los segundos [a, b): sus escenas, las vecinas y las capas que lo tocan. Cambiar otra escena no obliga a repetir este trozo."""
    es, at = m["escenas"], voices.starts(m["escenas"])
    live = [i for i, e in enumerate(es) if at[i] < b and at[i] + e["dur"] > a]
    near = range(max(0, live[0] - 1), min(len(es), live[-1] + 2))
    look = [[at[i], i == 0, i == len(es) - 1, {k: v for k, v in es[i].items() if k != "locucion"}] for i in near]
    st = guion.get("subs")
    back = [es[i].get("fondo") or m.get("fondo") for i in near]
    beat = [m["musica"]["bpm"], at[min(m["musica"]["arranca"], len(es) - 1)]] if any(looks.BEAT & set(es[i].get("efectos", [])) for i in near) else None
    return [m["tema"], {k: v["sha256"] for k, v in m["recursos"].items()}, look,
            [{k: v for k, v in st.items() if k != "grupos"}, [g for g in st["grupos"] if g["a"] < b and g["b"] > a]] if st else None,
            [{k: v for k, v in c.items() if k not in ("id", "medio")} for c in guion.get("capas", []) if c["ini"] < b and c["fin"] > a], guion.get("color"),
            [[f, guion.get("fotos", {}).get(f.get("medio"))] if f else None for f in back], beat,
            [[guion.get("fotos", {}).get(es[i].get("medio")), guion["escenas"][i].get("tiempos") if "escenas" in guion else None] for i in near]]


def drawing():
    """Huella de los programas que dibujan."""
    return [sha256(ASSETS / f) for f in (*SCRIPTS, "index.html") if "musica" not in f]


def tune(m):
    """Huella de la música. Se compone entera una vez; no depende de los textos ni de la voz."""
    look = [[{k: v for k, v in e.items() if k in ("tipo", "dur", "destello", "transicion", "total", "desde")},
             {k: len(v) for k, v in e.items() if isinstance(v, list) and k != "efectos"}, bool(e.get("boton"))] for e in m["escenas"]]
    return fingerprint([VERSION, sha256(ASSETS / "musica.js"), sha256(ASSETS / "estilos_musica.js"), m["musica"].get("estilo"), m["musica"]["bpm"], m["musica"]["arranca"], look])[:23]


def render_frames(job, project, plan, size, fps, first, total, cache, encoder, quality):
    """Dibuja [first, first+total) y devuelve (fragmentos, wav, reutilizados, RAM libre mínima, palabras)."""
    m = plan["motion"]
    if any(e.get("locucion") for e in m["escenas"]):
        job.write(force=True, etapa="grabando la voz")
    voz = voices.narration(m, cache)
    files, work, video = page(m, size, voz["palabras"], project, cache, fps=fps)
    base = [VERSION, drawing(), size, fps, encoder, quality]
    step, frags = CHUNK_SECONDS * fps, []
    f = first
    while f < first + total:
        n = min(step - f % step, first + total - f)  # cortes fijos: la caché sirve aunque cambie el tramo
        frags.append((f, n, cache / f"m{fingerprint(base + [f, n, frame_key(m, work['guion'], f / fps, (f + n) / fps)])[:23]}.mov"))
        f += n
    missing = [(f, n, p) for f, n, p in frags if not p.exists()]
    for _, _, p in frags:
        if p.exists():
            os.utime(p)
    job.done += sum(n for _, n, p in frags if p.exists())
    job.fragments([(p, "listo" if p.exists() else "pendiente") for *_, p in frags])
    score = cache / f"m{tune(m)}.wav"
    low = hw.memory_mb()[1]
    if missing or not score.exists():
        work |= {"audio": not score.exists(), "fragmentos": [[f, n] for f, n, _ in missing]}
        targets = [(p, p.with_name(p.stem + ".part.mov"), n) for _, n, p in missing]
        layers.want(work["guion"]["capas"], video, ((f + i) / fps for f, n, _ in missing for i in range(n)))
        if any(v["n"] for v in video.values()):
            job.write(force=True, etapa="preparando los vídeos de las capas")
            layers.extract(lambda args, cwd: job.ffmpeg(args, 0, cwd), video)
        ses = Session(job, work, files, targets, score, hw.encoder_args(encoder, quality), fps)
        ses.frames = {k: v["dir"] for k, v in video.items()}
        with engine(ses) as web:
            job.write(force=True, etapa="componiendo la música" if work["audio"] else "dibujando")
            ses.wait(web, job)
        low = min(low, ses.low_ram)
    os.utime(score)
    job.write(force=True, etapa="mezclando el sonido")
    vol = m["voz"]["volumen"] if m.get("voz") else 1.0
    heard = layers.sounds(m, project, duration(plan))
    mixed = cache / f"m{fingerprint([VERSION, 'mezcla5', score.name, [[w.name, t] for w, t in voz['clips']], vol, m['musica']['volumen'], [{k: v for k, v in s.items() if k != 'ruta'} for s in heard]])[:23]}.wav"
    if not mixed.exists():
        tmp = mixed.with_suffix(".part.wav")
        job.ffmpeg(voices.mix_args(score, voz["clips"], vol, tmp, heard, m["musica"]["volumen"]))
        os.replace(tmp, mixed)
    job.music(mixed)
    wav = cache / f"m{fingerprint([mixed.name, first, total])[:23]}.wav"
    cut(mixed, wav, first / fps, total / fps)
    return [p for *_, p in frags], wav, len(frags) - len(missing), low, voz["palabras"]


class Stills(Session):
    """Fotogramas sueltos, sin vídeo: para ver una escena mientras se edita."""

    def __init__(self, work, files, outs):
        super().__init__(None, work, files, [], None, [], 30)
        self.outs = outs

    def frame(self, k, i, data):
        if data[:2] != b"\xff\xd8" or not 0 <= i < len(self.outs):
            raise VSError("Fotograma no válido.")
        tmp = self.outs[i].with_name(self.outs[i].name + ".part")
        tmp.write_bytes(data)
        os.replace(tmp, self.outs[i])


def stills(plan, project, times, outs, cache, short=540, with_layers=True):
    m = {**plan["motion"]}
    m["capas"] = layers.check_all(m.get("capas") or [], project) if with_layers else []  # un borrador a medio editar puede venir sin normalizar
    m["color"] = check_color(m.get("color") or {})
    m["escenas"] = [{**e, **({"fondo": looks.check_background(e["fondo"], project, f"escena {i}: fondo")} if e.get("fondo") else {}),
                     "efectos": looks.check_fx(e.get("efectos") or [], f"escena {i}: efectos")} for i, e in enumerate(m["escenas"], 1)]
    m["fondo"] = looks.check_background(m["fondo"], project) if m.get("fondo") else None
    try:
        words = voices.narration(m, cache, strict=False)["palabras"]
    except VSError:  # sin voz instalada todavía: se ve la escena sin subtítulos
        words = []
    words = words or subs.heard(plan["motion"], project)  # aunque se dibuje sin las capas, lo que dicen marca cuándo entra cada palabra
    from .plan import PRESETS
    w, h, _ = PRESETS[plan["preset"]]
    size = (round(w * short / min(w, h) / 2) * 2, round(h * short / min(w, h) / 2) * 2)
    end = duration(plan) - 0.02
    times = [min(max(0.0, t), end) for t in times]
    files, work, video = page(m, size, words, project, cache, fps=30, fotos=times)
    layers.want(work["guion"]["capas"], video, times)
    layers.extract(layers.quick, video)
    ses = Stills(work, files, outs)
    ses.frames = {k: v["dir"] for k, v in video.items()}
    with engine(ses) as web:
        ses.wait(web)


def cut(src, dst, start, length):
    with wave.open(str(src)) as a, wave.open(str(dst), "wb") as b:
        b.setparams(a.getparams())
        a.setpos(min(a.getnframes(), round(start * a.getframerate())))
        b.writeframes(a.readframes(round(length * a.getframerate())))


def with_timeout(proc):
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
