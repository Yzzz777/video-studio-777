"""Reproducir al momento un trozo del vídeo mientras se edita: poca calidad, caché por segundos y sin tocar estado.json."""
import contextlib
import math
import os
import threading
import time

from . import VERSION, VSError, layers, media, motion, voices
from . import plan as plans
from .draft import load, pick
from .project import fingerprint, read_json, write_json

SHORT, FPS, KEEP = 288, 15, 6  # lado corto en píxeles, fotogramas por segundo y archivos que se conservan
VOICE = 14  # segundos que se espera, como mucho, a que se grabe la voz: solo arrancarla cuesta unos 7 en un Celeron
PATIENCE = 3000  # ms desde que abre el motor que se espera, como mucho, a la música


class Quiet:
    """Hace de Job sin escribir nada: la aplicación no tiene que creer que se está exportando."""
    done = peak = 0
    first = None  # cuándo llegó el primer fotograma

    def snapshot(self, data):
        self.first = self.first or time.monotonic()

    def __getattr__(self, name):
        return lambda *a, **k: None


class Clock:
    """Cuánto se lleva cada paso."""

    def __init__(self):
        self.start = self.last = time.monotonic()
        self.steps = {}

    def mark(self, name, t=None):
        t = t or time.monotonic()
        self.steps[name] = round(self.steps.get(name, 0) + t - self.last, 2)
        self.last = t

    def total(self):
        return round(time.monotonic() - self.start, 1)


class Speech:
    """La voz de las escenas que se van a oír. Lo que falte se graba aparte y se espera poco: si no llega, sonará la próxima vez."""

    def __init__(self, m, a, b, cache):
        self.m, self.cache, self.files = m, cache, {}
        es, at = m["escenas"], voices.starts(m["escenas"])
        self.near = [i for i, e in enumerate(es) if e.get("locucion") and at[i] < b and at[i] + e["dur"] > a]
        self.want = [es[i]["locucion"] for i in self.near]
        self.files = self.record(self.want)

    def record(self, texts, calm=False):
        try:
            return voices.speak_aside(self.m["voz"], texts, self.cache, calm) if texts and self.m.get("voz") else {}
        except VSError:  # voz sin instalar: se sigue en silencio
            return {}

    def ready(self):
        return all(t in self.files and self.files[t][0].is_file() for t in self.want)

    def wait(self, until):
        while self.files and not self.ready() and time.monotonic() < until:
            time.sleep(0.1)
        return self.ready()

    def clips(self):
        """Clips y palabras de lo que ya esté grabado."""
        es = [{k: v for k, v in e.items() if k != "locucion" or i in self.near and self.files.get(v, [self.cache / "no"])[0].is_file()} for i, e in enumerate(self.m["escenas"])]
        return voices.narration({**self.m, "escenas": es}, self.cache, strict=False) if any("locucion" in e for e in es) else {"clips": [], "palabras": []}


def heard(m, project, clips, a, b):
    """Voz y sonidos que caen en [a, b), con sus tiempos contados desde a."""
    voice = [(w, t - a) if t >= a else (w, 0, a - t) for w, t in clips if t < b and t + length(w) > a]
    out = [x for s in layers.sounds(m, project, motion.duration({"motion": m})) if (x := layers.audio.window(s, a, b))]
    return voice, out


def length(wav):
    import wave
    with wave.open(str(wav)) as w:
        return w.getnframes() / w.getframerate()


def tidy(folder):
    """Deja los últimos; si la aplicación tiene alguno abierto, se borrará otro día."""
    for f in sorted(folder.glob("rapida-*.mp4"), key=lambda f: f.stat().st_mtime, reverse=True)[KEEP:]:
        for x in (f, f.with_suffix(".json")):
            with contextlib.suppress(OSError):
                x.unlink(missing_ok=True)


class Take:
    """Un trozo por reproducir: qué fotogramas y qué sonidos hacen falta, y cómo se llama el resultado."""

    def __init__(self, p, plan, first, n, speech):
        self.p, self.m, self.first, self.n, self.speech = p, plan["motion"], first, n, speech
        self.a, self.b, self.cache = first / FPS, (first + n) / FPS, p.root / "cache"
        total = round(motion.duration(plan) * FPS)
        w, h, _ = plans.PRESETS[plan["preset"]]
        self.size = tuple(round(x * SHORT / min(w, h) / 2) * 2 for x in (w, h))
        self.spoken, voz = speech.ready(), speech.clips()
        self.files, self.work, self.video = motion.page(self.m, self.size, voz["palabras"], p, self.cache, fps=FPS)
        base, self.parts = [VERSION, "rapida1", motion.drawing(), self.size, FPS], []
        for k in range(first // FPS, (first + n - 1) // FPS + 1):  # trozos fijos de un segundo: al cambiar una escena se repiten solo los suyos
            f, c = k * FPS, min(FPS, total - k * FPS)
            self.parts.append((f, c, self.cache / f"q{fingerprint([*base, f, c, motion.frame_key(self.m, self.work['guion'], f / FPS, (f + c) / FPS)])[:23]}.mov"))
        tune = motion.tune(self.m)
        self.loud, self.vol = self.m["musica"]["volumen"], self.m["voz"]["volumen"] if self.m.get("voz") else 1.0
        self.score, self.bit = self.cache / f"m{tune}.wav", self.cache / f"q{fingerprint([tune, first, n])[:23]}.wav"  # la música entera, si ya está hecha, y la de este trozo
        self.hear(voz["clips"])

    def hear(self, clips):
        self.voice, self.sounds = heard(self.m, self.p, clips, self.a, self.b)
        key = fingerprint([[x.name for *_, x in self.parts], self.first, self.n, self.score.name, self.loud, self.vol, [[c[0].name, *c[1:]] for c in self.voice],
                           [{k: v for k, v in s.items() if k != "ruta"} for s in self.sounds]])[:20]
        self.out = self.p.root / "vivo" / f"rapida-{key}.mp4"
        self.note = self.out.with_suffix(".json")

    def tune(self):
        """La música que haya hecha para este trozo; nunca se compone entera aquí."""
        return None if not self.loud else self.score if self.score.is_file() else self.bit if self.bit.is_file() else None

    def done(self):
        """Lo que ya se hizo, si sigue siendo lo mejor que se puede dar."""
        if self.out.is_file() and self.note.is_file():
            old = read_json(self.note)
            if old["voz"] == self.spoken and (old["musica"] or not self.tune()):
                with contextlib.suppress(OSError):
                    os.utime(self.out)
                return old
        return None

    def missing(self):
        return [x for x in self.parts if not x[2].is_file()]

    def compose(self):
        return bool(self.loud) and not self.tune()


def draw(take, ses, clock):
    """Encarga a la página ya abierta lo que falte. Los vídeos de las capas se extraen mientras se cargan las demás cosas."""
    missing = take.missing()
    layers.want(take.work["guion"]["capas"], take.video, ((f + i) / FPS for f, c, _ in missing for i in range(c)))
    ses.files, ses.wav, ses.targets = take.files, take.bit, [(x, x.with_name(x.stem + ".part.mov"), c) for _, c, x in missing]
    ses.frames, ses.gop = {k: v["dir"] for k, v in take.video.items()}, 1  # todos los fotogramas completos: se puede cortar por cualquiera
    ses.work = take.work | {"audio": False, "tramo": [take.a, take.n / FPS] if take.compose() else None, "espera": PATIENCE, "fragmentos": [[f, c] for f, c, _ in missing]}

    def pull():
        t = time.monotonic()
        try:
            layers.extract(layers.quick, take.video)
        except Exception as e:  # noqa: BLE001 - se vuelve a lanzar en el hilo principal
            ses.failure = ses.failure or e
            ses.events.put(e)
        ses.cut.set()
        clock.steps["video_de_capas"] = round(time.monotonic() - t, 2)  # a la vez que lo demás: no se suma
    threading.Thread(target=pull, daemon=True).start()
    ses.go.set()


def join(take, clock):
    """Une los trozos y el sonido en un solo paso."""
    a, n, tune = take.first, take.n, take.tune()
    piece = take.cache / f"{take.out.stem}.part.wav"
    lst, part = take.cache / f"{take.out.stem}.part.txt", take.out.with_name(take.out.stem + ".part.mp4")
    rows = []
    for f, c, x in take.parts:
        os.utime(x)
        i, o = max(a - f, 0), min(a + n - f, c)
        rows.append(f"file {x.name}\n" + (f"inpoint {math.ceil(i / FPS * 1e6) / 1e6:.6f}\n" if i else "") + (f"outpoint {math.floor(o / FPS * 1e6) / 1e6:.6f}\n" if o < c else ""))
    try:
        if tune == take.score:
            motion.cut(tune, piece, take.a, n / FPS)
        lst.write_text("ffconcat version 1.0\n" + "".join(rows), encoding="utf-8")
        args, graph = voices.mix(piece if tune == take.score else tune, take.voice, take.vol, take.sounds, take.loud, n / FPS)
        layers.quick(["-v", "error", *args, "-f", "concat", "-safe", "1", *media.SAFE_INPUT, "-i", str(lst), "-filter_complex", graph, "-map", f"{args.count('-i')}:v", "-map", "[o]", "-c:v", "copy",
                      "-frames:v", str(n), "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-t", f"{n / FPS:.4f}", "-movflags", "+faststart", str(part)], take.cache)
        os.replace(part, take.out)
    finally:
        for x in (lst, part, piece):
            x.unlink(missing_ok=True)
    clock.mark("unir")
    res = {"archivo": take.out.relative_to(take.p.root).as_posix(), "desde": round(take.a, 3), "duracion": round(n / FPS, 3), "musica": not take.loud or tune is not None,
           "voz": take.spoken, "tamano": f"{take.size[0]}x{take.size[1]}", "fps": FPS}
    write_json(take.note, res)
    tidy(take.out.parent)
    return res


def warm(p, name):
    """Va grabando, sin estorbar, las voces que falten: así al reproducir ya están."""
    m = plans.validate(pick(p, name), p).get("motion", {})
    (p.root / "cache").mkdir(exist_ok=True)
    texts = [e["locucion"] for e in m.get("escenas", []) if e.get("locucion")]
    files = Speech(m, 0, 0, p.root / "cache").record(texts, calm=True) if texts else {}
    return {"voces": len(texts), "faltan": sum(not w.is_file() for w, _ in files.values())}


def play(p, name, start=0.0, seconds=8.0):
    from .render import heavy_lock
    clock = Clock()
    if not 1 <= seconds <= 60:
        raise VSError("La duración tiene que estar entre 1 y 60 segundos.")
    raw = pick(p, name)
    if "motion" not in raw:
        raise VSError("Solo para vídeos animados. Un vídeo grabado se reproduce directamente.")
    tag = {"plan": name, **({"cambio": load(p).get("cambio")} if name == "borrador" else {})}
    plan = plans.validate(raw, p)
    total = round(motion.duration(plan) * FPS)
    first = max(0, min(math.floor(start * FPS + 0.01), total - FPS))
    n = min(math.ceil(seconds * FPS - 0.01), total - first)
    for x in ("cache", "vivo"):
        (p.root / x).mkdir(exist_ok=True)
    speech, until = Speech(plan["motion"], first / FPS, (first + n) / FPS, p.root / "cache"), clock.start + VOICE
    take = Take(p, plan, first, n, speech) if speech.ready() or not speech.files else None
    clock.mark("preparar")
    if take and (old := take.done()):
        return {**old, **tag, "segundos": clock.total()}
    with heavy_lock(wait=20):
        clock.mark("turno")
        if not take or take.missing() or take.compose():
            old = None
            job = Quiet()
            ses = motion.Session(job, None, motion.scripts(), [], None, ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "26", "-bf", "0", "-pix_fmt", "yuv420p"], FPS)
            with motion.engine(ses, "--disable-gpu") as web:  # a este tamaño la tarjeta gráfica solo retrasa el primer fotograma; el navegador se va abriendo mientras se graba la voz
                if not take:
                    speech.wait(until)
                    take = Take(p, plan, first, n, speech)
                    clock.mark("esperar_voz")
                    old = take.done()
                if not old and (take.missing() or take.compose()):
                    draw(take, ses, clock)
                    ses.wait(web)
                    if ses.opened > clock.last:
                        clock.mark("abrir_navegador", ses.opened)
                    if job.first:
                        clock.mark("primer_fotograma", job.first)
                    clock.mark("dibujar")
            clock.mark("cerrar_navegador")
            if old:
                return {**old, **tag, "segundos": clock.total(), "pasos": clock.steps}
        if not take.spoken and speech.wait(until):  # la voz ha llegado mientras se dibujaba
            take.spoken = True
            take.hear(speech.clips()["clips"])
        res = join(take, clock)
    return {**res, **tag, "segundos": clock.total(), "pasos": clock.steps}
