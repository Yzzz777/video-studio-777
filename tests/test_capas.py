"""Capas, color, fotos y sonidos: validación, borrador, MCP y caché; al final, un proyecto real corto con FFmpeg y navegador."""
import copy
import json
import os
import struct
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from comun import ff, vs
import mcp_server
from vscore import VSError, control, draft, layers, media, motion, plan, render, voices
from vscore.project import Project, fingerprint, sha256

LIENZO = {"preset": "vertical720p30", "motion": {"musica": {"arranca": 0}, "escenas": [{"tipo": "lienzo", "dur": 5}, {"tipo": "frase", "dur": 5, "texto": "Hola"}]}}
FOTO = {"id": "c1", "tipo": "imagen", "medio": "m1", "ini": 1, "fin": 3}
VIDEO = {"id": "c2", "tipo": "video", "medio": "m2", "ini": 0, "fin": 4}
TEXTO = {"id": "c3", "tipo": "texto", "texto": "Hola **ya**", "ini": 0, "fin": 2}
SON = {"id": "c4", "tipo": "audio", "medio": "m3", "ini": 1, "fin": 2}


class Falso(unittest.TestCase):
    """Proyecto con medios de mentira: no necesita FFmpeg."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="vs777 capas ")
        self.dir = Path(self.tmp.name)
        self.p = Project.create(self.dir / "demo", "Demo")
        for mid, clase, nombre, dur, w, h in (("m1", "imagen", "foto.png", 0, 1200, 800), ("m2", None, "clip.mp4", 10, 1280, 720), ("m3", "audio", "son.mp3", 6, 0, 0)):
            f = self.dir / nombre
            f.write_bytes(nombre.encode())
            self.p.data["medios"][mid] = {"ruta": str(f), "sha256": sha256(f), "bytes": f.stat().st_size, "mtime": f.stat().st_mtime_ns, "duracion": dur,
                                          "ancho": w, "alto": h, "fps": 30, "audio": None if clase == "imagen" else "aac", **({"clase": clase} if clase else {})}
        self.p.save()
        self.p.add_plan(plan.validate(LIENZO, self.p))
        os.environ["VS777_PROYECTOS"] = str(self.dir)

    def tearDown(self):
        os.environ.pop("VS777_PROYECTOS")
        self.tmp.cleanup()

    def plan(self, *capas, **mas):
        d = copy.deepcopy(LIENZO)
        d["motion"] |= {"capas": list(capas), **mas}
        return plan.validate(d, self.p)["motion"]


class Validacion(Falso):
    def test_valores_por_defecto(self):
        foto, video, texto, son = self.plan(FOTO, VIDEO, TEXTO, SON)["capas"]
        self.assertEqual({k: foto[k] for k in ("x", "y", "ancho", "giro", "opacidad", "cubre", "movimiento", "forma", "sombra", "entrada", "salida", "claves")},
                         {"x": 0.5, "y": 0.5, "ancho": 0.6, "giro": 0, "opacidad": 1, "cubre": False, "movimiento": False, "forma": "libre", "sombra": False,
                          "entrada": "aparece", "salida": "aparece", "claves": []})
        self.assertEqual((video["desde"], video["volumen"], son["desde"], son["volumen"]), (0, 1, 0, 1))
        self.assertEqual((texto["tam"], texto["color"], "fondo" in texto), (90, "#FFFFFF", False))
        self.assertNotIn("capas", self.plan())
        self.assertEqual(self.plan(foto, video)["capas"], [foto, video])  # normalizar dos veces no cambia nada

    def test_rechazos(self):
        malas = {
            "campo": {**FOTO, "zoom": 1}, "campo de otro tipo": {**FOTO, "volumen": 1}, "tipo": {**FOTO, "tipo": "gif"}, "tipo raro": {**FOTO, "tipo": []}, "id": {**FOTO, "id": "x1"},
            "sin id": {k: v for k, v in FOTO.items() if k != "id"}, "sin fin": {k: v for k, v in FOTO.items() if k != "fin"}, "corta": {**FOTO, "fin": 1.05}, "al revés": {**FOTO, "fin": 0.5},
            "negativa": {**FOTO, "ini": -1}, "nan": {**FOTO, "x": float("nan")}, "verdadero": {**FOTO, "x": True}, "x": {**FOTO, "x": 1.6}, "ancho": {**FOTO, "ancho": 0.01},
            "opacidad": {**FOTO, "opacidad": 1.1}, "giro": {**FOTO, "giro": 400}, "cubre": {**FOTO, "cubre": 1}, "forma": {**FOTO, "forma": "estrella"}, "entrada": {**FOTO, "entrada": "salta"},
            "sin medio": {**FOTO, "medio": None}, "medio que no existe": {**FOTO, "medio": "m9"}, "clase": {**FOTO, "medio": "m2"}, "clase de sonido": {**SON, "medio": "m2"},
            "texto con medio": {**TEXTO, "medio": "m1"}, "vacío": {**TEXTO, "texto": " "}, "largo": {**TEXTO, "texto": "a" * 121}, "tam": {**TEXTO, "tam": 20}, "color": {**TEXTO, "color": "red"},
            "fondo": {**TEXTO, "fondo": "#12"}, "desde": {**VIDEO, "desde": 10}, "volumen": {**VIDEO, "volumen": 2}, "vídeo largo": {**VIDEO, "fin": 61},
            "clave sin t": {**FOTO, "claves": [{"x": 0}]}, "clave rara": {**FOTO, "claves": [{"t": 0, "tam": 3}]}, "clave fuera": {**FOTO, "claves": [{"t": 0, "x": 9}]},
            "muchas claves": {**FOTO, "claves": [{"t": i} for i in range(21)]}, "no es objeto": 5}
        for n, c in malas.items():
            with self.subTest(n), self.assertRaises(VSError):
                self.plan(c)
        with self.assertRaisesRegex(VSError, "repetidos: c1"):
            self.plan(FOTO, FOTO)
        with self.assertRaises(VSError):
            self.plan(*({**TEXTO, "id": f"c{i}"} for i in range(41)))
        with self.assertRaisesRegex(VSError, "m2 es un vídeo; esta capa necesita una foto"):
            self.plan({**FOTO, "medio": "m2"})

    def test_pasarse_del_final_no_es_error(self):
        m = self.plan({**FOTO, "fin": 99}, {**FOTO, "id": "c2", "ini": 50, "fin": 60})
        vistas = layers.scene(m, self.p, (720, 1280), 10, self.dir)[0]
        self.assertEqual([(c["id"], c["fin"]) for c in vistas], [("c1", 10)])

    def test_color_y_musica(self):
        self.assertEqual(self.plan(color={"brillo": 0.2})["color"], {"brillo": 0.2, "contraste": 0, "saturacion": 0, "temperatura": 0})
        self.assertEqual(self.plan()["musica"]["volumen"], 1)
        for mas in ({"color": {"brillo": 2}}, {"color": {"tono": 1}}, {"color": [1]}, {"musica": {"volumen": 1.6}}):
            with self.subTest(mas), self.assertRaises(VSError):
                self.plan(**mas)

    def test_segmentos(self):
        seg = lambda mid: {"preset": "720p30", "segmentos": [{"medio": mid, "inicio": 0, "fin": 1}]}  # noqa: E731
        with self.assertRaisesRegex(VSError, "m1 es una foto y los segmentos son solo de vídeo"):
            plan.validate(seg("m1"), self.p)
        with self.assertRaisesRegex(VSError, "m3 es un sonido"):
            plan.validate(seg("m3"), self.p)
        self.assertNotIn("color", plan.validate(seg("m2"), self.p))
        d = plan.validate({**seg("m2"), "color": {"saturacion": -1}}, self.p)
        self.assertEqual(d["color"]["saturacion"], -1)
        self.assertIn("eq=brightness=0.000:contrast=1.000:saturation=0.000", render.tone(d["color"]))
        self.assertIn("colortemperature=temperature=4000", render.tone({**d["color"], "temperatura": 1}))
        with self.assertRaises(VSError):
            plan.validate({**seg("m2"), "color": {"zoom": 1}}, self.p)


class Cuentas(Falso):
    def test_fotogramas_y_tamano(self):
        m = self.plan({**VIDEO, "ini": 1, "fin": 5, "desde": 9, "ancho": 0.5})
        c = layers.scene(m, self.p, (1080, 1920), 10, self.dir)[0][0]
        self.assertEqual([layers.frame(c, t) for t in (1, 1 + 1 / 30, 1.5, 4.9)], [0, 1, 15, 29])  # el original acaba: se queda el último
        self.assertEqual([layers.on(c, t) for t in (0.99, 1, 4.99, 5)], [False, True, True, False])
        size = lambda **k: layers.frame_size(self.plan({**VIDEO, **k})["capas"][0], self.p.media("m2"), (1080, 1920))  # noqa: E731
        self.assertEqual(size(ancho=0.5), [540, 304, 540, 304])
        self.assertEqual(size(ancho=0.5, claves=[{"t": 0, "ancho": 0.2}, {"t": 1, "ancho": 1}]), [1080, 608, 1080, 608])
        self.assertEqual(size(ancho=3), [1280, 720, 1280, 720])  # nunca se amplía el original
        self.assertEqual(size(forma="circulo", ancho=0.5), [960, 540, 540, 540])
        self.assertEqual(size(cubre=True), [1280, 720, 404, 720])

    def test_lo_que_suena(self):
        m = self.plan(FOTO, VIDEO, {**SON, "desde": 5.5}, {**SON, "id": "c5", "volumen": 0}, {**SON, "id": "c6", "ini": 20, "fin": 21})
        s = layers.sounds(m, self.p, 10)
        self.assertEqual([(x["ini"], x["dur"], x["apaga"]) for x in s], [(0, 4, True), (1, 0.5, False)])
        args = " ".join(map(str, voices.mix_args("m.wav", [("v.wav", 1)], 1, "o.wav", s, 0.5)))
        self.assertIn("[k][k2]amix", args)
        self.assertIn("volume=0.400[m]", args)

    def test_cache(self):
        def claves(*capas, **mas):
            m = self.plan(*capas, **mas)
            g = motion.page(m, (720, 1280), [], self.p, self.dir)[1]["guion"]
            return [fingerprint(motion.frame_key(m, g, a, a + 4)) for a in (0, 4)]
        nada, foto = claves(), claves(FOTO)
        self.assertNotEqual(nada[0], foto[0])
        self.assertEqual(nada[1], foto[1])  # la foto acaba antes: ese trozo no se repite
        self.assertNotEqual(foto[0], claves({**FOTO, "x": 0.4})[0])
        self.assertEqual(claves(VIDEO), claves({**VIDEO, "volumen": 0.2}))  # el volumen no cambia la imagen
        self.assertEqual(nada, claves(SON))
        self.assertEqual(nada, claves(color={"brillo": 0}))
        self.assertTrue(all(a != b for a, b in zip(nada, claves(color={"brillo": 0.1}))))
        self.assertNotEqual(claves(FOTO, TEXTO)[0], claves(TEXTO, FOTO)[0])  # el orden manda quién tapa a quién
        f = self.dir / "foto.png"
        f.write_bytes(b"otra foto")
        with self.assertRaisesRegex(VSError, "ha cambiado"):
            claves(FOTO)
        self.p.data["medios"]["m1"] |= {"sha256": sha256(f), "bytes": f.stat().st_size, "mtime": f.stat().st_mtime_ns}
        self.assertNotEqual(foto[0], claves(FOTO)[0])

    def test_limpieza(self):
        c = self.p.root / "cache"
        (c / "capa-a").mkdir()
        (c / "capa-a" / "1.jpg").write_bytes(b"x" * 100)
        (c / "capa-b.part").mkdir()
        (c / "m.mov").write_bytes(b"x")
        render.prune_cache(c, 1000)
        self.assertEqual({f.name for f in c.iterdir()}, {"capa-a", "m.mov"})
        render.prune_cache(c, 0)
        self.assertEqual(list(c.iterdir()), [])

    def test_nombre_y_carpeta(self):
        self.assertEqual(render.file_name(" Mi vídeo v1.2.mp4 "), "Mi vídeo v1.2")
        for malo in ("", "a/b", "a\\b", "c:x", "que?", "CON", "nul.txt", ".oculto", "punto.", "a" * 121, "a\nb"):
            with self.subTest(malo), self.assertRaises(VSError):
                render.file_name(malo)
        sal, to = self.p.root / "salidas", self.dir / "destino"
        to.mkdir()
        for e in (".mp4", ".srt", ".vtt"):
            (sal / f"v{e}").write_bytes(b"nuevo")
        (to / "v.srt").write_bytes(b"de otra cosa")
        self.assertEqual(render.deliver(sal / "v.mp4", to), to / "v_2.mp4")
        self.assertEqual((to / "v.srt").read_bytes(), b"de otra cosa")
        self.assertEqual({f.name for f in to.iterdir()}, {"v.srt", "v_2.mp4", "v_2.srt", "v_2.vtt"})
        self.assertEqual(render.deliver(sal / "v.mp4", sal), sal / "v.mp4")


class Borrador(Falso):
    def test_capas_paso_a_paso(self):
        draft.start(self.p, "v001")
        foto = {k: v for k, v in FOTO.items() if k != "id"}
        self.assertEqual(draft.add_layer(self.p, foto, "diseno")["capa"], "c1")
        self.assertEqual(draft.add_layer(self.p, {"tipo": "texto", "texto": "Hola", "ini": 0, "fin": 2, "fondo": "#112233"}, "diseno")["capa"], "c2")
        self.assertEqual(draft.edit_layer(self.p, "c1", {"x": 0.3, "claves": [{"t": 1, "x": 0.7}, {"t": 0, "x": 0.1}]})["ahora"]["claves"][0], {"t": 0, "x": 0.1})
        self.assertNotIn("fondo", draft.edit_layer(self.p, "c2", {"fondo": None, "tam": 120})["ahora"])
        self.assertEqual(draft.edit_layer(self.p, "c1", {"x": None})["ahora"]["x"], 0.5)
        draft.drop_layer(self.p, "c1", "diseno")
        self.assertEqual(draft.add_layer(self.p, foto)["capa"], "c1")  # el id libre se reaprovecha
        draft.edit_layer(self.p, "c2", {"tipo": "imagen", "medio": "m1"})
        draft.settings(self.p, {"color": {"brillo": 0.1}, "musica": {"volumen": 0.4}}, "sonido")
        draft.settings(self.p, {"color": {"contraste": 0.2}})
        s = draft.summary(self.p)
        self.assertEqual([(c["id"], c["tipo"]) for c in s["capas"]], [("c2", "imagen"), ("c1", "imagen")])
        self.assertEqual((s["color"]["brillo"], s["color"]["contraste"], s["musica"]["volumen"]), (0.1, 0.2, 0.4))
        self.assertEqual(s["medios"][0], {"id": "m1", "clase": "imagen", "archivo": "foto.png", "duracion": 0, "tamano": "1200x800"})
        self.assertEqual([m["clase"] for m in s["medios"]], ["imagen", "video", "audio"])
        draft.settings(self.p, {"color": None})
        self.assertIsNone(draft.summary(self.p)["color"])
        self.assertEqual(draft.commit(self.p)["plan"], "v002")
        self.assertEqual(len(control.tracks(self.p.load_plan("v002")[1])["capas"]), 2)
        pasos = [json.loads(x) for x in (self.p.root / "vivo" / "ia.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([x["capa"] for x in pasos if "capa" in x][:3], ["c1", "c2", "c1"])
        self.assertNotIn("capa", pasos[0])

    def test_errores_no_estropean_el_borrador(self):
        draft.start(self.p, "v001")
        draft.add_layer(self.p, {"tipo": "texto", "texto": "Hola", "ini": 0, "fin": 2})
        antes = draft.load(self.p)["plan"]
        for f in (lambda: draft.add_layer(self.p, FOTO), lambda: draft.add_layer(self.p, {"tipo": "imagen", "ini": 0, "fin": 2}), lambda: draft.add_layer(self.p, None), lambda: draft.edit_layer(self.p, "c9", {"x": 1}),
                  lambda: draft.edit_layer(self.p, "c1", {"id": "c5"}), lambda: draft.edit_layer(self.p, "c1", {}), lambda: draft.edit_layer(self.p, "c1", {"fin": 0}), lambda: draft.edit_layer(self.p, "c1", {"texto": None}),
                  lambda: draft.edit_layer(self.p, "c1", {"tipo": []}), lambda: draft.drop_layer(self.p, "c2"), lambda: draft.settings(self.p, {"color": {"x": 1}}), lambda: draft.settings(self.p, {"musica": 3})):
            with self.assertRaises(VSError):
                f()
        self.assertEqual(draft.load(self.p)["plan"], antes)


class Mcp(Falso):
    def test_capas(self):
        usa = lambda n, **a: mcp_server.call(n, {"proyecto": "demo", **a})  # noqa: E731
        usa("abrir_borrador", plan="v001")
        r = usa("nueva_capa", contenido={"tipo": "imagen", "medio": "m1", "ini": 0, "fin": 2}, agente="diseno")
        self.assertEqual(r["capa"], "c1")
        self.assertEqual(usa("editar_capa", capa="c1", cambios={"ancho": 0.9})["ahora"]["ancho"], 0.9)
        self.assertEqual(len(usa("ver_borrador")["capas"]), 1)
        self.assertEqual(usa("quitar_capa", capa="c1")["total"], 0)
        for n, a in (("quitar_capa", {"capa": "../c1"}), ("nueva_capa", {"contenido": "x"}), ("nueva_capa", {"contenido": {}, "agente": "otro"}), ("editar_capa", {"capa": "c1"})):
            with self.subTest(n), self.assertRaises(VSError):
                usa(n, **a)
        self.assertEqual([m["clase"] for m in usa("ver_proyecto")["medios"]], ["imagen", "video", "audio"])

    def test_agentes_solo_usan_herramientas_que_existen(self):
        d = json.loads((mcp_server.HERE.parent / "assets" / "ia" / "agentes.json").read_text(encoding="utf-8"))
        for a in d.values():
            self.assertFalse({t.removeprefix("mcp__estudio__") for t in a["tools"]} - set(mcp_server.TOOLS))
        for a in ("diseno", "sonido"):
            self.assertIn("mcp__estudio__nueva_capa", d[a]["tools"])

    def test_manejar_app(self):
        abre = mock.Mock()
        with mock.patch.object(control, "HOME", self.dir / "casa"), mock.patch.object(control, "open_app", abre), mock.patch.object(control.hw, "running", side_effect=[False, True, True]):
            f = self.dir / "casa" / "motor" / "control.jsonl"
            self.assertTrue(mcp_server.call("manejar_app", {"accion": "abrir_proyecto", "proyecto": "demo"})["abierta_ahora"])
            self.assertEqual(abre.call_args[0][0].root.name, "demo")
            mcp_server.call("manejar_app", {"accion": "ir_a", "segundo": 2.5})
            filas = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]
            self.assertEqual({k: v for k, v in filas[1].items() if k != "n"}, {"accion": "ir_a", "proyecto": None, "segundo": 2.5, "panel": None})
            self.assertGreater(filas[1]["n"], filas[0]["n"])
            f.write_bytes(b"x" * 100_001)
            mcp_server.call("manejar_app", {"accion": "panel", "panel": "medios"})
            self.assertEqual(json.loads(f.read_text(encoding="utf-8"))["panel"], "medios")
            self.assertEqual(abre.call_count, 1)
            for a in ({"accion": "borrar"}, {"accion": "ir_a"}, {"accion": "ir_a", "segundo": -1}, {"accion": "panel"}, {"accion": "panel", "panel": "otro"}, {"accion": "abrir_proyecto"}, {"accion": "abrir_proyecto", "proyecto": "../demo"}):
                with self.subTest(a), self.assertRaises(VSError):
                    mcp_server.call("manejar_app", a)

    def test_la_aplicacion_abre_versiones_con_todo_tipo_de_capas(self):
        L = {"ini": 0, "fin": 2}
        caps = [{**L, "id": "c1", "tipo": "forma", "figura": "tiza"}, {**L, "id": "c2", "tipo": "pegatina", "pegatina": "corona"}, {**L, "id": "c3", "tipo": "audio", "sonido": "golpe"}, {**L, "id": "c4", "tipo": "texto", "texto": "**Hola**"},
                {**L, "id": "c5", "tipo": "imagen", "medio": "m1"}]
        self.p.add_plan(plan.validate({"motion": {**LIENZO["motion"], "capas": caps}}, self.p))
        v = control.view(self.p)
        self.assertEqual([c["nombre"] for c in v["planes"][-1]["pistas"]["capas"]], ["Tiza", "Corona", "Golpe", "Hola", "m1"])

    def test_info(self):
        i = control.info()["capas"]
        self.assertEqual((i["entradas"], i["formas"]), (["ninguna", "aparece", "sube", "zoom", "rebota", "gira", "lateral", "medida"], ["libre", "redondeada", "circulo"]))


def girada(src, dst):
    """Marca un JPEG como los que hace un móvil en vertical (EXIF, orientación 6)."""
    d, tiff = src.read_bytes(), b"II*\0" + struct.pack("<IHHHIII", 8, 1, 0x112, 3, 1, 6, 0)
    dst.write_bytes(d[:2] + b"\xff\xe1" + struct.pack(">H", len(tiff) + 8) + b"Exif\0\0" + tiff + d[2:])


def pixel(f, t, x, y):
    """Color medio de un cuadro de 8x8 en el segundo t; x, y son fracciones."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", *(["-ss", str(t)] if t else []), "-i", str(f), "-frames:v", "1", "-vf", f"crop=8:8:iw*{x}-4:ih*{y}-4,scale=1:1:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    assert len(r.stdout) == 3, r.stderr[-400:]
    return tuple(r.stdout)


def volumen(f, a, b, extra=""):
    log = ff("-i", f, "-vn", "-af", f"atrim={a}:{b},{extra}volumedetect", "-f", "null", "-")
    return float(log.split("mean_volume:")[1].split()[0])


class Real(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="vs777 capas ñ ")
        cls.d = Path(cls.tmp.name)
        cls.p = cls.d / "proyecto"
        ff("-f", "lavfi", "-i", "color=0x20C040:s=1200x800,drawbox=w=600:h=800:c=0xE02020:t=fill", "-frames:v", 1, cls.d / "mi foto 100%.png")
        # azul los dos primeros segundos y naranja después: enseña si cada fotograma sale en su momento
        ff("-f", "lavfi", "-i", "color=0x2040E0:s=640x360:r=25:d=4,drawbox=c=0xF08010:t=fill:enable='gte(t,2)'", "-f", "lavfi", "-i", "sine=f=880:d=4,volume=6dB",
           "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", cls.d / "clip.mp4")
        ff("-f", "lavfi", "-i", "sine=f=300:d=2,volume=6dB", cls.d / "son.mp3")
        assert vs("init", cls.p)["ok"]
        cls.medios = vs("import", cls.p, cls.d / "mi foto 100%.png", cls.d / "clip.mp4", cls.d / "son.mp3")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def good(self, *a):
        for _ in range(60):  # la aplicación abierta también usa el motor: se espera el turno
            r = vs(*a)
            if "otro trabajo" not in r.get("error", ""):
                break
            time.sleep(2)
        self.assertTrue(r["ok"], r)
        return r

    def cerca(self, a, b, tol=30):
        self.assertTrue(all(abs(x - y) <= tol for x, y in zip(a, b)), (a, b))

    def test_1_importacion(self):
        m = self.medios
        self.assertTrue(m["ok"], m)
        self.assertEqual([(m[k]["clase"], m[k]["duracion"], m[k]["ancho"], m[k]["alto"], bool(m[k]["audio"])) for k in ("m1", "m2")], [("imagen", 0, 1200, 800, False), ("video", 4, 640, 360, True)])
        self.assertEqual((m["m3"]["clase"], m["m3"]["ancho"], m["m1"]["fps"]), ("audio", 0, 0))
        self.assertAlmostEqual(m["m3"]["duracion"], 2, delta=0.1)
        self.assertEqual(Path(m["m1"]["ruta"]).parent, self.p.resolve() / "medios")
        self.assertEqual(Path(m["m2"]["ruta"]), (self.d / "clip.mp4").resolve())
        v = self.good("view", self.p)["medios"]
        self.assertEqual([(x["clase"], x["mini"], x["existe"]) for x in v], [("imagen", "medios/mini/m1.jpg", True), ("video", "medios/mini/m2.jpg", True), ("audio", "", True)])
        mini = media.probe(self.p / "medios" / "mini" / "m1.jpg", "imagen")
        self.assertEqual((mini["ancho"], mini["alto"]), (360, 240))
        self.cerca(pixel(self.p / "medios" / "mini" / "m1.jpg", 0, 0.25, 0.5), (0xE0, 0x20, 0x20))
        self.assertEqual({x["original"] for x in self.good("status", self.p, "--verify")["medios"].values()}, {"intacto (SHA-256)"})

        q = self.d / "otro"
        self.good("init", q)
        ff("-f", "lavfi", "-i", "color=red:s=400x200", "-frames:v", 1, self.d / "a.jpg")
        girada(self.d / "a.jpg", self.d / "movil.JPG")
        r = self.good("import", q, self.d / "movil.JPG")["m1"]
        self.assertEqual((r["ancho"], r["alto"]), (200, 400))
        self.assertEqual(self.good("import", q, self.d / "movil.JPG")["m1"], r)  # repetido: no se copia otra vez
        ff("-f", "lavfi", "-i", "color=red@0.0:s=60x40,format=rgba", "-frames:v", 1, self.d / "claro.webp")
        self.assertEqual(self.good("import", q, self.d / "claro.webp")["m2"]["alto"], 40)
        (self.d / "rota.png").write_bytes(b"\x89PNG\r\n\x1a\nnada")
        (self.d / "falsa.png").write_bytes((self.d / "clip.mp4").read_bytes())
        (self.d / "texto.mp3").write_bytes(b"hola " * 500)
        with open(self.d / "enorme.jpg", "wb") as f:
            f.truncate(41_000_000)
        for malo in ("rota.png", "falsa.png", "texto.mp3", "enorme.jpg"):
            with self.subTest(malo):
                self.assertFalse(vs("import", q, self.d / malo)["ok"])
        self.assertEqual({f.name for f in (q / "medios").iterdir()}, {"movil.jpg", "claro.webp", "mini"})  # lo que falla no deja restos
        self.assertIn("foto no se analiza", vs("analyze", q, "m1")["error"])
        self.assertAlmostEqual(self.good("analyze", self.p, "m3")["duracion"], 2, delta=0.1)

    def test_2_capas_de_verdad(self):
        capas = [{"id": "c1", "tipo": "imagen", "medio": "m1", "ini": 0, "fin": 9, "y": 0.2, "ancho": 0.8, "forma": "redondeada", "sombra": True, "entrada": "ninguna", "salida": "ninguna"},
                 {"id": "c2", "tipo": "video", "medio": "m2", "ini": 0.5, "fin": 3, "desde": 1, "y": 0.5, "ancho": 0.7, "claves": [{"t": 0, "x": 0.5}, {"t": 1.6, "x": 0.5}, {"t": 2, "x": 0.9}]},
                 {"id": "c3", "tipo": "texto", "texto": "Hola **ñ**", "ini": 0.5, "fin": 4, "y": 0.8, "tam": 120, "fondo": "#22D3EE", "color": "#000000", "entrada": "rebota"},
                 {"id": "c4", "tipo": "audio", "medio": "m3", "ini": 3.5, "fin": 4.2}]
        d = {"preset": "vertical1080p30", "audio": {"normalizar": False}, "motion": {"musica": {"arranca": 0, "volumen": 0}, "capas": capas, "escenas": [{"tipo": "lienzo", "dur": 2.5}, {"tipo": "lienzo", "dur": 2.5, "transicion": "barrido"}]}}
        j = self.d / "plan.json"
        j.write_text(json.dumps(d), encoding="utf-8")
        self.good("plan", self.p, j)
        self.good("still", self.p, "--plan", "v001", "--at", 1.4, 1.6, 2.95)
        a, b, c = (self.p / "vivo" / f"foto{i}.jpg" for i in (1, 2, 3))
        self.cerca(pixel(a, 0, 0.3, 0.2), (0xE0, 0x20, 0x20))
        self.cerca(pixel(a, 0, 0.7, 0.2), (0x20, 0xC0, 0x40))
        self.assertLess(sum(pixel(a, 0, 0.105, 0.052)), 150)  # la esquina redondeada deja ver el fondo
        self.cerca(pixel(a, 0, 0.5, 0.5), (0x20, 0x40, 0xE0))   # segundo 1.9 del original
        self.cerca(pixel(b, 0, 0.5, 0.5), (0xF0, 0x80, 0x10))   # segundo 2.1 del original
        self.assertLess(sum(pixel(c, 0, 0.3, 0.5)), 150)  # las claves lo han llevado a la derecha
        self.cerca(pixel(a, 0, 0.5, 0.763), (0x22, 0xD3, 0xEE))

        t = self.good("preview", self.p, "--duration", 5)
        self.assertEqual((t["tamano"], t["fotogramas"]), ("540x960", 150))
        f = self.p / t["archivo"]
        self.cerca(pixel(f, 1.4, 0.3, 0.2), (0xE0, 0x20, 0x20))
        self.cerca(pixel(f, 1.43, 0.5, 0.5), (0x20, 0x40, 0xE0))
        self.cerca(pixel(f, 1.57, 0.5, 0.5), (0xF0, 0x80, 0x10))
        self.assertLess(sum(pixel(f, 3.3, 0.5, 0.5)), 150)  # ya ha salido
        vols = {n: volumen(f, *x) for n, x in {"nada": (0.05, 0.4), "vídeo": (0.7, 2.6), "hueco": (3.1, 3.4), "audio": (3.6, 3.9), "final": (4.4, 4.9)}.items()}
        print("\nVOLUMEN dB", vols)
        self.assertTrue(vols["nada"] < -60 and vols["hueco"] < -60 and vols["final"] < -60 and vols["vídeo"] > -25 and vols["audio"] > -25, vols)
        self.assertGreater(volumen(f, 0.7, 2.6, "bandpass=f=880:w=80,"), volumen(f, 0.7, 2.6, "bandpass=f=300:w=80,") + 15)
        otra = self.good("preview", self.p, "--duration", 5)
        self.assertEqual(otra["fragmentos_reutilizados"], otra["fragmentos"], otra)

        self.good("still", self.p, "--plan", "v001", "--at", 1.4, "--no-layers")
        self.assertLess(sum(pixel(a, 0, 0.3, 0.2)), 150)
        d["motion"]["color"] = {"saturacion": -1, "temperatura": 0}
        j.write_text(json.dumps(d), encoding="utf-8")
        self.good("plan", self.p, j)
        self.good("still", self.p, "--plan", "v002", "--at", 1.4)
        r = pixel(a, 0, 0.3, 0.2)
        self.assertLess(max(r) - min(r), 14, r)

        destino = self.d / "mis vídeos"
        destino.mkdir()
        self.good("approve", self.p, "--plan", "v001", "--note", "prueba")
        self.assertIn("No existe la carpeta", vs("export", self.p, "--plan", "v001", "--to", self.d / "nada")["error"])
        self.assertIn("Nombre no válido", vs("export", self.p, "--plan", "v001", "--name", "a/b")["error"])
        (destino / "Mi vídeo final.mp4").write_bytes(b"no tocar")
        e = self.good("export", self.p, "--plan", "v001", "--name", "Mi vídeo final", "--to", destino, "--short", "720")
        print("EXPORTACIÓN", json.dumps(e, ensure_ascii=False))
        self.assertEqual((e["tamano"], e["archivo"], e["copiado_a"]), ("720x1280", "salidas/Mi vídeo final.mp4", str(destino.resolve() / "Mi vídeo final_2.mp4")))
        self.assertEqual((destino / "Mi vídeo final.mp4").read_bytes(), b"no tocar")
        self.assertEqual(sha256(e["copiado_a"]), sha256(self.p / e["archivo"]))
        self.cerca(pixel(e["copiado_a"], 1.57, 0.5, 0.5), (0xF0, 0x80, 0x10))

    def test_3_color_en_montajes(self):
        p, j = self.d / "montaje", self.d / "montaje.json"
        self.good("init", p)
        self.good("import", p, self.d / "clip.mp4", self.d / "mi foto 100%.png")
        seg = {"preset": "vertical720p30", "segmentos": [{"medio": "m1", "inicio": 0, "fin": 4}]}
        j.write_text(json.dumps({**seg, "color": {"saturacion": -1, "brillo": 0.4}}), encoding="utf-8")
        self.good("plan", p, j)
        f = p / self.good("preview", p, "--duration", 5)["archivo"]
        r = pixel(f, 1, 0.5, 0.5)
        self.assertLess(max(r) - min(r), 10, r)
        self.assertLess(sum(pixel(f, 1, 0.5, 0.1)), 20)  # las bandas siguen negras aunque suba el brillo
        j.write_text(json.dumps({**seg, "segmentos": [{"medio": "m2", "inicio": 0, "fin": 1}]}), encoding="utf-8")
        self.assertIn("m2 es una foto", vs("plan", p, j)["error"])

    def test_4_mezcla(self):
        """La música baja mientras suena una capa y vuelve después; con volumen 0.5 suena 6 dB menos."""
        musica, o = self.d / "musica.wav", self.d / "mezcla.wav"
        ff("-f", "lavfi", "-i", "sine=f=200:r=48000:d=4", "-ac", 2, musica)
        s = [{"ruta": str(self.d / "clip.mp4"), "ini": 1, "desde": 0.5, "dur": 1.5, "volumen": 1, "apaga": True}]
        baja = "lowpass=f=300:p=2,lowpass=f=300:p=2,lowpass=f=300:p=2,"
        ff(*voices.mix_args(musica, [], 1, o, s))
        antes, durante, luego = (volumen(o, a, b, baja) for a, b in ((0.2, 0.9), (1.4, 2.3), (3.4, 3.9)))
        self.assertTrue(durante < antes - 6 and abs(luego - antes) < 1.5, (antes, durante, luego))
        ff(*voices.mix_args(musica, [], 1, o, s, 0.5))
        self.assertAlmostEqual(volumen(o, 0.2, 0.9, baja), antes - 6, delta=0.7)


if __name__ == "__main__":
    unittest.main()
