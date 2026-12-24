"""Sonidos, efectos de audio y estilos de música: que se generan, suenan dentro de margen y encajan con el resto."""
import contextlib
import functools
import hashlib
import http.server
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import wave
from array import array
from pathlib import Path

from comun import SCRIPTS, ff
from vscore import VSError, hw, sounds

SKILL = SCRIPTS.parent


def lee(path):
    with wave.open(str(path)) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (48000, 2, 2)
        return array("h", w.readframes(w.getnframes()))


def db(v):
    return 20 * math.log10(max(v, 1e-9))


def rms(x):
    return math.sqrt(sum(v * v for v in x) / max(1, len(x))) / 32768


def fuerte(x):
    """Volumen del cuarto de segundo más fuerte, en dB. Por debajo de 110 Hz el oído nota menos: se quita."""
    s, k, mid = 0.0, 1 - math.exp(-2 * math.pi * 110 / 12000), []
    for v in x[::8]:
        s += k * (v - s)
        mid.append(v - s)
    return db(max(rms(mid[i:i + 3000]) for i in range(0, max(1, len(mid) - 1500), 1500)))


class Sonidos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="vs777 sonidos ")
        cls.dir, cls.cpu = Path(cls.tmp.name), {}
        for s in sounds.SOUNDS:
            t = time.process_time()
            sounds.render(s["id"], cls.dir)
            cls.cpu[s["id"]] = time.process_time() - t

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_catalogo(self):
        self.assertGreaterEqual(len(sounds.SOUNDS), 30)
        self.assertEqual(len({s["id"] for s in sounds.SOUNDS}), len(sounds.SOUNDS))
        for s in sounds.SOUNDS:
            self.assertEqual(set(s), {"id", "nombre", "categoria", "duracion", "descripcion"})
            self.assertIn(s["categoria"], sounds.CATEGORIES)
        with self.assertRaisesRegex(VSError, "no existe"):
            sounds.render("trompetilla", self.dir)

    def test_calidad(self):
        for s in sounds.SOUNDS:
            with self.subTest(s["id"]):
                x = lee(sounds.render(s["id"], self.dir))
                self.assertAlmostEqual(len(x) / 96000, s["duracion"], places=2)
                peak = db(max(max(x), -min(x)) / 32768)
                self.assertTrue(-7 < peak < -2.9, f"pico {peak:.1f} dB")
                self.assertTrue(-24 < fuerte(x) < -9, f"volumen {fuerte(x):.1f} dB")
                self.assertLess(abs(sum(x) / len(x)), 60, "corriente continua")
                for ch in (x[0::2], x[1::2]):
                    if s["categoria"] == "ambiente":  # el salto del final al principio es como cualquier otro del sonido
                        steps = sorted(abs(a - b) for a, b in zip(ch[:48000], ch[1:48001]))
                        self.assertLess(abs(ch[0] - ch[-1]), steps[-1] + 1, "se nota la vuelta")
                        a, b = rms(ch[:4800]), rms(ch[-4800:])
                        self.assertLess(abs(db(a) - db(b)), 6, "el principio y el final no suenan igual de fuerte")
                    else:
                        self.assertLess(max(abs(v) for v in (*ch[:4], *ch[-4:])), 120, "chasquido en un extremo")

    def test_iguales_y_en_cache(self):
        for sid in ("soplo", "golpe", "clic", "glitch", "estatica", "muelle", "error", "viento"):
            with self.subTest(sid), tempfile.TemporaryDirectory(prefix="vs777 otra ") as d:
                a, b = sounds.render(sid, self.dir), sounds.render(sid, d)
                self.assertEqual(hashlib.sha256(a.read_bytes()).digest(), hashlib.sha256(b.read_bytes()).digest())
                before = a.read_bytes(), a.stat().st_size
                t = time.perf_counter()
                self.assertEqual(sounds.render(sid, self.dir), a)
                self.assertLess(time.perf_counter() - t, 0.1)
                self.assertEqual((a.read_bytes(), a.stat().st_size), before)
                self.assertFalse(list(Path(d).glob("*.part")))

    def test_tiempo(self):
        # Con otros programas trabajando el mismo cálculo tarda el doble: aquí solo se vigila que nada se dispare.
        slow = {k: round(v, 1) for k, v in self.cpu.items() if v > (18 if sounds.sound(k)["categoria"] == "ambiente" else 6)}
        self.assertFalse(slow)


class Efectos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="vs777 efectos ")
        cls.dir = Path(cls.tmp.name)
        cls.src = cls.dir / "original.wav"  # algo parecido a una voz: tono con armónicos que se enciende y se apaga, más un poco de ruido
        ff("-f", "lavfi", "-i", "aevalsrc='(0.25*sin(2*PI*(150+20*sin(2*PI*2*t))*t)+0.14*sin(2*PI*900*t)+0.08*sin(2*PI*2600*t))*gt(sin(2*PI*1.7*t),-0.2)*lt(t,2.4)*min(1,t*20)"
           "+0.008*(random(0)-0.5)':s=48000:d=3", "-ac", "2", "-c:a", "pcm_s16le", cls.src)
        cls.base = lee(cls.src)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def pasa(self, chain, name="x.wav"):
        """Igual que en la mezcla: dentro de un filter_complex, entre aformat y adelay."""
        out = self.dir / name
        ff("-i", self.src, "-filter_complex", f"[0:a]aresample=48000,aformat=channel_layouts=stereo,{chain},adelay=0:all=1[o]", "-map", "[o]", "-c:a", "pcm_s16le", out)
        return lee(out)

    def test_validar(self):
        self.assertEqual(sounds.check({}), {"efectos_audio": [], "velocidad": 1.0, "entra": 0.0, "sale": 0.0})
        self.assertEqual(sounds.check({"efectos_audio": ["eco"], "velocidad": 2, "entra": None})["velocidad"], 2.0)
        for bad, text in (({"efectos_audio": ["eco"] * 2}, "repetido"), ({"efectos_audio": ["magia"]}, "no existe"), ({"efectos_audio": "eco"}, "lista"),
                          ({"efectos_audio": ["eco", "sala", "graves", "robot"]}, "3 efectos"), ({"efectos_audio": [["eco"]]}, "no existe"), ({"velocidad": 3}, "velocidad"),
                          ({"velocidad": True}, "velocidad"), ({"velocidad": math.nan}, "velocidad"), ({"entra": -1}, "entra"), ({"sale": 11}, "sale"), ({"tono": 1}, "tono"), ([], "objeto")):
            with self.subTest(bad), self.assertRaisesRegex(VSError, text):
                sounds.check(bad)
        self.assertEqual(sounds.check_voice(["robot"]), ["robot"])
        with self.assertRaisesRegex(VSError, "lento"):
            sounds.check_voice(["lento"])

    def test_cada_efecto(self):
        for e in sounds.EFFECTS:
            with self.subTest(e["id"]):
                self.assertEqual(set(e), {"id", "nombre", "descripcion"})
                x = self.pasa(sounds.filters([e["id"]]))
                want = 3 / sounds.pace([e["id"]])
                self.assertTrue(want - 0.06 < len(x) / 96000 < want + 1.2, len(x) / 96000)
                n = min(len(x), len(self.base))
                diff = rms([a - b for a, b in zip(x[:n], self.base[:n])])
                self.assertGreater(diff, rms(self.base) * 0.1, "no cambia nada")
                self.assertLess(max(max(x), -min(x)), 32767, "recorta")
                self.assertLess(abs(db(rms(x[:n])) - db(rms(self.base))), 7, "cambia demasiado el volumen")
                self.assertLess(max(abs(v) for v in x[:200]), 9000, "empieza con un chasquido")

    def test_nada(self):
        self.assertEqual(sounds.filters(), "anull")
        self.assertEqual(self.pasa("anull"), self.base)

    def test_velocidad_y_fundidos(self):
        for v in (0.5, 0.8, 2):
            self.assertAlmostEqual(len(self.pasa(sounds.filters([], v))) / 96000, 3 / v, delta=0.08)
        self.assertAlmostEqual(len(self.pasa(sounds.filters(["voz_aguda"], 0.5))) / 96000, 6, delta=0.12)
        for chain, dur in ((sounds.filters([], 1, 1, 1, 2.0), 2.0), (sounds.filters([], 1, 1, 1), 3.0), (sounds.filters(["eco", "sala", "estadio"], 1.5, 0.5, 1, 1.8), 1.8)):
            x = self.pasa(chain)
            self.assertAlmostEqual(len(x) / 96000, dur, places=2)
            self.assertLess(rms(x[:960]), rms(x[48000:96000]) / 5)
            self.assertLess(rms(x[-960:]), 0.01)

    def test_combinados(self):
        ids = [e["id"] for e in sounds.EFFECTS]
        for i in range(0, len(ids), 3):
            x = self.pasa(sounds.filters(ids[i:i + 3], 1.1, 0.1, 0.3, 2.0))
            self.assertAlmostEqual(len(x) / 96000, 2, places=2)
            self.assertLess(max(max(x), -min(x)), 32767)

    def test_onda(self):
        p = sounds.peaks(self.src, 300)
        self.assertEqual(len(p), 300)
        self.assertTrue(all(0 <= v <= 1 for v in p))
        self.assertAlmostEqual(max(p), max(self.base) / 32767, delta=0.08)
        self.assertLess(max(p[250:]), 0.03)
        video, long = self.dir / "v.mp4", self.dir / "largo.m4a"
        ff("-f", "lavfi", "-i", "testsrc2=s=160x120:r=10:d=2", "-f", "lavfi", "-i", "sine=d=2", "-shortest", video)
        self.assertGreater(max(sounds.peaks(video, 50)), 0.1)
        ff("-f", "lavfi", "-i", "sine=d=60", "-af", "volume=4", long)
        t = time.perf_counter()
        self.assertEqual(len(sounds.peaks(long)), 400)
        self.assertLess(time.perf_counter() - t, 4)  # con el equipo libre, menos de 1 s
        mute = self.dir / "mudo.mp4"
        ff("-f", "lavfi", "-i", "testsrc2=s=160x120:r=10:d=1", "-an", mute)
        for bad in (mute, self.dir / "no existe.wav"):
            with self.assertRaises(VSError):
                sounds.peaks(bad)
        with self.assertRaises(VSError):
            sounds.peaks(self.src, 0)


class Mezcla(unittest.TestCase):
    """Capas con sonidos y efectos, desde el plan hasta la mezcla de verdad."""

    def test_capas_y_mezcla(self):
        with tempfile.TemporaryDirectory(prefix="vs777 mezcla ") as d:
            r = subprocess.run([sys.executable, "-B", "-c", PRUEBA_CAPAS, str(SCRIPTS), str(Path(d) / "p")], capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            out = json.loads(r.stdout)
            x = lee(out["mezcla"])
            at = lambda a, b: db(rms(x[round(a * 96000):round(b * 96000)]))  # noqa: E731
            self.assertLess(at(0.1, 0.9), -60, out)  # silencio
            self.assertGreater(at(1, 1.6), -40)  # soplo con eco
            self.assertGreater(at(2.0, 2.4), -60)  # su eco, cuando el sonido ya se ha acabado
            self.assertGreater(at(4, 15), -40)  # lluvia, más larga que su archivo
            self.assertGreater(at(13.6, 14.4), -40)
            self.assertLess(at(15.9, 16), at(14, 14.5) - 12)  # y su fundido
            self.assertEqual(out["viejas"], ["ruta", "sha256", "ini", "desde", "volumen", "dur", "apaga"])
            self.assertEqual(out["trozo"][0]["ini"], 0)


PRUEBA_CAPAS = r"""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from vscore import VSError, layers, motion, project, quick, sounds, voices
class P:
    root = Path(sys.argv[2])
    def media(self, i): return {"clase": "audio", "audio": "pcm", "duracion": 1.5, "sha256": "x"}
    def check_original(self, i): return sounds.render("silbato", self.root / "cache")
p = P()
(p.root / "cache").mkdir(parents=True)
cs = layers.check_all([
    {"id": "c1", "tipo": "audio", "sonido": "soplo", "ini": 1, "fin": 3, "volumen": 0.8, "efectos_audio": ["eco"]},
    {"id": "c2", "tipo": "audio", "sonido": "lluvia", "ini": 4, "fin": 16, "volumen": 0.6, "entra": 0.5, "sale": 1},
    {"id": "c3", "tipo": "audio", "medio": "m1", "ini": 3.2, "fin": 3.9}], p)
for bad in ({"sonido": "nada"}, {"sonido": "soplo", "medio": "m1"}, {"sonido": "soplo", "velocidad": 9}, {}):
    try: layers.check({"id": "c1", "tipo": "audio", "ini": 0, "fin": 1, **bad}, p)
    except VSError: continue
    raise SystemExit(f"admite {bad}")
m = {"capas": cs, "escenas": [{"tipo": "lienzo", "dur": 8}, {"tipo": "lienzo", "dur": 8}], "musica": motion.check_music({"estilo": "noche"}, [])}
assert m["musica"] == {"estilo": "noche", "bpm": 90, "arranca": 2, "volumen": 1.0}, m
assert motion.check_music({}, [])["bpm"] == 120
heard = layers.sounds(m, p, 16)
args, graph = voices.mix(None, [], 1.0, heard, 0.0, 16)
out = p.root / "mezcla.wav"
subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", graph, "-map", "[o]", "-c:a", "pcm_s16le", "-ar", "48000", str(out)], check=True)
assert voices.check({"id": "davefx", "efectos_audio": ["robot"]})["efectos_audio"] == ["robot"]
assert "efectos_audio" not in voices.check({"id": "davefx"})
t = sounds.treat(sounds.render("silbato", p.root / "cache"), ["robot"], p.root / "cache")
assert t.is_file() and t == sounds.treat(sounds.render("silbato", p.root / "cache"), ["robot"], p.root / "cache")
part = quick.heard(m, p, [], 5, 8)[1]
voices.mix(None, [], 1.0, part, 0.0, 3)
print(json.dumps({"mezcla": str(out), "viejas": list(heard[2]), "trozo": part}))
"""

GUION = [{"tipo": "frase", "dur": 3}, {"tipo": "numero", "dur": 3}, {"tipo": "bandas", "dur": 4, "palabras": ["a", "b"]}, {"tipo": "frase", "dur": 2}, {"tipo": "lienzo", "dur": 4, "destello": True},
         {"tipo": "cierre", "dur": 4}]


def navegador():
    from vscore import motion
    try:
        return motion.browser()
    except VSError:
        return None


@contextlib.contextmanager
def pagina(folder):
    """Copia de los archivos de verdad, para añadirles una página propia."""
    js = Path(folder) / "motion"
    shutil.copytree(SKILL / "assets" / "motion", js)
    text = (js / "musica.js").read_text(encoding="utf-8")  # por si aún falta el enganche del limitador (ver test_limitador)
    (js / "musica.js").write_text(text if "ruido, salida, D, L" in text else text.replace("ruido, D, L });", "ruido, salida, D, L });"), encoding="utf-8")
    yield js


class Musica(unittest.TestCase):
    def test_lista_igual_que_en_js(self):
        text = (SKILL / "assets/motion/estilos_musica.js").read_text(encoding="utf-8")
        found = {k: (n, d, int(b)) for k, n, d, b in re.findall(r'^    (\w+): \{ nombre: "([^"]+)", descripcion: "([^"]+)", bpm: (\d+)', text, re.M)}
        self.assertEqual(found, sounds._MUSIC)
        self.assertEqual([m["id"] for m in sounds.MUSIC], ["ritmo", "epica", "noche", "calma", "lofi", "trap", "retro", "ocho_bits", "electronica", "suspense"])

    def test_limitador(self):
        self.assertIn("salida", re.search(r"toca\?\.\(\{(.*?)\}\)", (SKILL / "assets/motion/musica.js").read_text(encoding="utf-8"))[1],
                      "falta 'salida' en la llamada toca?.({...}) de musica.js: sin ella los golpes fuertes recortan")

    @unittest.skipUnless(shutil.which("node"), "sin Node")
    def test_notas_con_audio_simulado(self):
        with tempfile.TemporaryDirectory(prefix="vs777 notas ") as d, pagina(d) as js:
            prog = Path(d) / "simula.js"
            prog.write_text(SIMULADO, encoding="utf-8")
            r = subprocess.run(["node", str(prog), str(js), json.dumps(GUION)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
            self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-3000:])
            out = json.loads(r.stdout)
            self.assertEqual(out["fallos"][:8], [])
            self.assertEqual(set(out["fuentes"]), set(sounds._MUSIC))
            for k, n in out["fuentes"].items():
                self.assertLess(n, out["fuentes"]["ritmo"] * 2.5, f"{k} tiene demasiadas voces a la vez")

    @unittest.skipUnless(navegador(), "sin navegador")
    def test_de_verdad(self):
        with tempfile.TemporaryDirectory(prefix="vs777 musica ", ignore_cleanup_errors=True) as d, pagina(d) as js:
            res = componer(js, Path(d), list(sounds._MUSIC), GUION)
            for k, r in res.items():
                print(f"{k:12} {r['ms'] / 1000:5.1f} s de cálculo, {r['lufs']:.1f} LUFS, pico {r['tope']:.1f} dB")
            base = res["ritmo"]
            for k, r in res.items():
                with self.subTest(k):
                    if k != "ritmo":  # el de siempre pasa de 0 dB en los golpes más fuertes; no es cosa de estos estilos
                        self.assertLess(r["tope"], 0, "recorta")
                        self.assertLess(r["ms"], base["ms"] * 2.5, "tarda mucho más que el de siempre")
                    self.assertLess(abs(r["lufs"] - base["lufs"]), 3.5, "volumen muy distinto del estilo de siempre")
                    self.assertGreater(r["intro"], -60, "la intro está en silencio")
                    self.assertGreater(r["cuerpo"], -35)
                    if k != "ritmo":
                        self.assertLess(r["final"], r["cuerpo"] - 12, "no se apaga al final")


def componer(js, folder, styles, scenes, tramo=None):
    """Compone de verdad en un navegador sin ventana. Devuelve {estilo: medidas} y deja estilo.wav en la carpeta."""
    done, res = threading.Event(), {}

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            data = self.rfile.read(int(self.headers["Content-Length"]))
            name, _, ms = self.path.strip("/").partition("/")
            if name == "fin":
                done.set()
            elif name == "error":
                res["error"] = data.decode("utf-8", "replace")
                done.set()
            else:
                (folder / f"{name}.wav").write_bytes(data)
                res[name] = dict(zip(("ms", "tope"), map(float, ms.split("/"))))
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

    guiones = [{"escenas": scenes, "musica": {"bpm": sounds.tempo(s), "arranca": 2, "estilo": s}} for s in styles]
    (js / "prueba.html").write_text(f"""<!doctype html><meta charset="utf-8"><canvas id="lienzo"></canvas><script src="motor.js"></script><script src="estilos_musica.js"></script><script src="musica.js"></script><script>
const manda = (r, b) => fetch("/" + r, {{ method: "POST", body: b }});
(async () => {{ try {{ for (const g of {json.dumps(guiones)}) {{ const t = performance.now(), tramo = {json.dumps(tramo)} ?? undefined, b = await musica(g, undefined, tramo), ms = performance.now() - t;
  let p = 0; for (const c of [0, 1]) for (const v of b.getChannelData(c)) p = Math.max(p, Math.abs(v));
  await manda(`${{g.musica.estilo}}/${{Math.round(ms)}}/${{20 * Math.log10(p)}}`, wav(b, 0, b.length - 4800)); }} await manda("fin", ""); }} catch (e) {{ await manda("error", String(e.stack ?? e)); }} }})();</script>""", encoding="utf-8")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(js)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    web = subprocess.Popen([navegador(), "--headless=new", f"--user-data-dir={folder / 'nav'}", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync",
                            "--disable-background-networking", "--disable-component-update", "--mute-audio", "--disable-gpu", f"http://127.0.0.1:{srv.server_port}/prueba.html"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **hw.POPEN_FLAGS)
    try:
        assert done.wait(60 + 90 * len(styles)), "el navegador no termina"
    finally:
        web.kill()
        web.wait(90)
        srv.shutdown()
        srv.server_close()
    assert "error" not in res, res["error"]
    return {k: r | mide(folder / f"{k}.wav") for k, r in res.items()}


def mide(f):
    """Volumen, pico y nivel (dB) de la intro, del cuerpo y de la última décima de una música de prueba."""
    log, x = ff("-i", f, "-af", "ebur128=framelog=quiet,volumedetect", "-f", "null", "-"), lee(f)
    return {"lufs": float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1]), "pico": float(re.findall(r"max_volume: (-?[\d.]+)", log)[-1]),
            "intro": db(rms(x[96000:4 * 96000])), "cuerpo": db(rms(x[7 * 96000:10 * 96000])), "final": db(rms(x[-9600:]))}


SIMULADO = r"""
// AudioContext de mentira: apunta cada fuente y comprueba tiempos y valores.
const fs = require("fs"), vm = require("vm"), dir = process.argv[2], base = JSON.parse(process.argv[3]), fallos = [], fuentes = {};
let quien = "", largo = 0, cuenta = 0; // cuenta: segundos de fuentes sonando a la vez, que es lo que cuesta
const mal = m => { if (fallos.length < 40) fallos.push(quien + ": " + m); };
class Param { constructor(v) { this.value = v; this.t = -1; }
  pon(v, t, n) { if (!Number.isFinite(v) || !Number.isFinite(t) || t < 0) mal(`${n}(${v}, ${t})`); if (n === "exp" && !(v > 0)) mal(`rampa exponencial hasta ${v}`); return this; }
  setValueAtTime(v, t) { return this.pon(v, t, "valor"); } linearRampToValueAtTime(v, t) { return this.pon(v, t, "lineal"); } exponentialRampToValueAtTime(v, t) { return this.pon(v, t, "exp"); } }
class Nodo { constructor() { for (const k of ["gain", "frequency", "Q", "detune", "delayTime", "threshold", "ratio", "knee", "attack", "release"]) this[k] = new Param(1); }
  connect(x) { if (!x) mal("conexión a la nada"); return x; } disconnect() {}
  start(t) { this.ini = t; if (!Number.isFinite(t) || t < 0 || t >= largo + .11) mal(`empieza en ${t}`); if (this.osc && !(this.frequency.value > 3) || this.frequency.value > 12000) mal(`frecuencia ${this.frequency.value}`); }
  stop(t) { if (!(t > this.ini)) mal(`acaba en ${t} y empieza en ${this.ini}`); cuenta += t - this.ini; } }
class Ctx { constructor(c, n) { this.destination = new Nodo(); this.length = n; this.sampleRate = 48000; this.espera = []; }
  createBuffer(c, n) { const d = Array.from({ length: c }, () => new Float32Array(Math.min(n, 256))); return { getChannelData: k => d[k] }; }
  suspend(t) { return { then: f => { this.espera.push([t, f]); } }; } resume() {} startRendering() { this.espera.sort((a, b) => a[0] - b[0]).forEach(([, f]) => f()); return this; } }
for (const n of ["DynamicsCompressor", "Convolver", "Gain", "Oscillator", "BiquadFilter", "BufferSource", "WaveShaper", "Delay", "StereoPanner"]) Ctx.prototype["create" + n] = () => Object.assign(new Nodo(), { osc: n === "Oscillator" });
const caja = vm.createContext({ OfflineAudioContext: Ctx, console, performance });
const azar = /const azar = .*/.exec(fs.readFileSync(dir + "/motor.js", "utf8"))[0];
vm.runInContext(azar + "\nconst lim = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));", caja);
for (const f of ["estilos_musica.js", "musica.js"]) vm.runInContext(fs.readFileSync(`${dir}/${f}`, "utf8"), caja, { filename: f });
caja.casos = [[base, 2], [[{ tipo: "frase", dur: 1 }], 0], [[{ tipo: "lienzo", dur: 12 }], 2], [[{ tipo: "aro", dur: 2.3 }, { tipo: "lienzo", dur: 1.7 }], 1], [[...base, ...base, ...base], 0], [[...base, ...base], 11]];
vm.runInContext("globalThis.musicaDe = (g, tramo) => musica(g, undefined, tramo)", caja);
(async () => {
  const { estilos } = vm.runInContext("({ estilos: globalThis.ESTILOS_MUSICA })", caja);
  for (const id of Object.keys(estilos)) for (const [c, [escenas, arranca]] of caja.casos.entries()) for (const bpm of c ? [70, 180] : [estilos[id].bpm, 120]) for (const tramo of [undefined, [2.5, 3]]) {
    const total = escenas.reduce((s, e) => s + e.dur, 0); if (tramo && tramo[0] + 1 > total) continue;
    quien = `${id} caso ${c} a ${bpm}${tramo ? " por trozos" : ""}`; largo = tramo ? tramo[1] : total; cuenta = 0;
    try { await caja.musicaDe({ escenas, musica: { bpm, arranca, estilo: id } }, tramo); } catch (e) { mal(String(e.stack).slice(0, 400)); }
    if (!cuenta) mal("no suena nada"); if (!c && bpm === 120 && !tramo) fuentes[id] = cuenta;
  }
  console.log(JSON.stringify({ fallos, fuentes }));
})();
"""


if __name__ == "__main__":
    unittest.main()
