"""Formatos, color ampliado, velocidad de las capas de vídeo y medidas del fotograma."""
import json
import tempfile
import time
import unittest
from pathlib import Path

from comun import ff, vs
from test_capas import Falso, pixel, volumen
from vscore import VSError, control, draft, layers, media, motion, plan, render, sounds, voices
from vscore.project import Project

FRASE = {"tipo": "frase", "dur": 3, "texto": "Hola"}


class Reglas(Falso):
    def motion(self, **mas):
        return plan.validate({"preset": "vertical720p30", "motion": {"escenas": [FRASE], **mas}}, self.p)["motion"]

    def test_formatos(self):
        for k in motion.FORMATS:
            self.assertEqual(plan.validate({"preset": k, "motion": {"escenas": [FRASE]}}, self.p)["preset"], k)
        with self.assertRaises(VSError):
            plan.validate({"preset": "1080p60", "motion": {"escenas": [FRASE]}}, self.p)
        f = {x["id"]: x for x in control.info()["formatos"]}
        self.assertEqual((f["retrato1080p30"]["ancho"], f["retrato1080p30"]["alto"], set(f["1080p30"])), (1080, 1350, {"id", "nombre", "ancho", "alto", "para"}))
        draft.start(self.p, "v001")
        self.assertEqual(draft.settings(self.p, {"formato": "1080p30"}), {"formato": "1080p30"})
        self.assertEqual(draft.summary(self.p)["formato"], "1080p30")
        for malo in ("8k", None, 3):
            with self.assertRaises(VSError):
                draft.settings(self.p, {"formato": malo})
        r = vs("draft", self.p.root, "format", "--preset", "cuadrado1080p30")
        self.assertEqual(r["formato"], "cuadrado1080p30")

    def test_color(self):
        self.assertEqual(set(self.motion(color={"brillo": .1})["color"]), set(motion.COLOR))
        c = self.motion(color={"sombras": {"color": "#112233"}, "vineta": 1, "grano": .2, "nitidez": 0})["color"]
        self.assertEqual((c["sombras"], c["vineta"]), ({"color": "#112233", "fuerza": .5}, 1))
        self.assertIsNone(motion.toned(motion.check_color({"luces": {"color": "#FFFFFF", "fuerza": 0}})))
        self.assertTrue(motion.toned(c))
        for malo in ({"sombras": "#112233"}, {"luces": {"color": "red"}}, {"medios": {"color": "#112233", "fuerza": 2}}, {"vineta": -1}, {"grano": True}):
            with self.subTest(malo), self.assertRaises(VSError):
                self.motion(color=malo)
        with self.assertRaises(VSError):
            plan.validate({"preset": "720p30", "segmentos": [{"medio": "m2", "inicio": 0, "fin": 1}], "color": {"vineta": 1}}, self.p)

    def test_velocidad(self):
        V = {"id": "c1", "tipo": "video", "medio": "m2", "ini": 1, "fin": 3}
        def fotos(**k):
            c = layers.scene(self.motion(capas=[{**V, **k}]), self.p, (720, 1280), 10, self.dir)[0][0]
            return [layers.frame(c, 1 + i / 30) for i in (0, 1, 30, 59)]
        self.assertEqual(fotos(), [0, 1, 30, 59])
        self.assertEqual(fotos(velocidad=.5), [0, 0, 15, 29])
        self.assertEqual(fotos(velocidad=4), [0, 1, 30, 59])  # saltados al extraer
        self.assertEqual(fotos(alreves=True), [59, 58, 29, 0])
        self.assertEqual(fotos(alreves=True, velocidad=.5), [29, 29, 14, 0])
        self.assertEqual(fotos(desde=9), [0, 1, 29, 29])
        s = layers.sounds(self.motion(capas=[{**V, "velocidad": 2}]), self.p, 10)[0]
        self.assertEqual((s["dur"], s["ritmo"], sounds.window(s, 2, 3)["desde"]), (2, 2, 2))
        self.assertEqual(layers.sounds(self.motion(capas=[{**V, "alreves": True}]), self.p, 10), [])
        for malo in ({"velocidad": .1}, {"velocidad": 5}, {"alreves": 1}):
            with self.subTest(malo), self.assertRaises(VSError):
                self.motion(capas=[{**V, **malo}])


class Real(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="vs777 formatos ñ ")
        cls.d = Path(cls.tmp.name)
        cls.root = cls.d / "p"
        # el gris sube con el tiempo: dice qué segundo se ve; el tono cambia a los 2 s
        ff("-f", "lavfi", "-i", "color=black:s=640x360:r=30:d=4,geq=lum='20+T*50':cb=128:cr=128", "-f", "lavfi", "-i", "aevalsrc='0.4*sin(2*PI*if(lt(t,2),400,1600)*t)':d=4", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", cls.d / "v.mp4")
        assert vs("init", cls.root)["ok"] and vs("import", cls.root, cls.d / "v.mp4")["ok"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def good(self, *a):
        for _ in range(60):
            r = vs(*a)
            if "otro trabajo" not in r.get("error", ""):
                break
            time.sleep(2)
        self.assertTrue(r["ok"], r)
        return r

    def plan(self, preset, **mas):
        j = self.d / "g.json"
        j.write_text(json.dumps({"preset": preset, "audio": {"normalizar": False}, "motion": {"musica": {"volumen": 0}, "escenas": [{"tipo": "lienzo", "dur": 5}], **mas}}), encoding="utf-8")
        return self.good("plan", self.root, j)["plan"]

    def test_1_tamanos(self):
        p = Project(self.root)
        for k, foto, rapida in (("1080p30", (960, 540), "512x288"), ("cuadrado1080p30", (540, 540), "288x288"), ("retrato1080p30", (540, 676), "288x360")):
            v = self.plan(k, fondo={"tipo": "papel"})
            self.good("still", self.root, "--plan", v, "--at", 1)
            f = self.root / "vivo" / "foto1.jpg"
            i = media.probe(f, "imagen")
            self.assertEqual((i["ancho"], i["alto"]), foto)
            for x, y in ((.02, .03), (.98, .97), (.5, .99)):  # el fondo llega a todas las esquinas
                self.assertGreater(sum(pixel(f, 0, x, y)), 420, (k, x, y))
            self.assertEqual(self.good("quick", self.root, "--plan", v, "--duration", 1)["tamano"], rapida)
        t = self.good("preview", self.root, "--plan", self.plan("1080p30"), "--duration", 5)
        self.assertEqual(t["tamano"], "960x540")
        self.good("approve", self.root, "--plan", t["plan"])
        e = self.good("export", self.root, "--plan", t["plan"], "--short", 720)
        self.assertEqual((e["tamano"], e["fotogramas"]), ("1280x720", 150))

    def test_2_velocidad_de_verdad(self):
        C = {"tipo": "video", "medio": "m1", "cubre": True, "entrada": "ninguna", "salida": "ninguna"}
        v = self.plan("720p30", capas=[{**C, "id": "c1", "ini": 0, "fin": 1.5, "velocidad": 2}, {**C, "id": "c2", "ini": 1.5, "fin": 3, "alreves": True, "desde": 1}, {**C, "id": "c3", "ini": 3, "fin": 5, "velocidad": .5, "desde": 2}])
        f = self.root / self.good("quick", self.root, "--plan", v, "--duration", 5)["archivo"]
        gris = lambda t: pixel(f, t, .5, .5)[1]  # noqa: E731
        ve = {t: gris(t) for t in (.2, 1.2, 1.7, 2.8, 3.2, 4.2)}
        print("\nGRISES", ve)
        self.assertTrue(ve[1.2] > ve[.2] + 60 and ve[1.7] > ve[2.8] + 40 and 15 < ve[4.2] - ve[3.2] < 50, ve)
        agudo, grave = "highpass=f=1000:p=2,", "lowpass=f=700:p=2,"
        self.assertGreater(volumen(f, .1, .8, grave), volumen(f, .1, .8, agudo) + 10)  # a velocidad 2 el corte llega en el segundo 1, con el tono de siempre
        self.assertGreater(volumen(f, 1.15, 1.45, agudo), volumen(f, 1.15, 1.45, grave) + 10)
        self.assertLess(volumen(f, 1.75, 2.8), -55)  # al revés, en silencio
        self.assertGreater(volumen(f, 3.3, 4.6), -30)

    def test_3_medidas_y_color(self):
        v = self.plan("cuadrado1080p30", fondo={"tipo": "liso"}, tema={"fondo": "#000000"})
        a = self.good("scopes", self.root, "--plan", v, "--at", 1)
        self.assertEqual(([len(x) for x in a["histograma"].values()], a["reutilizado"]), ([64] * 4, False))
        self.assertLess(a["luma_media"], 12)
        self.good("still", self.root, "--plan", v, "--at", 1)
        b = self.good("scopes", self.root, "--plan", v, "--at", 1)
        self.assertTrue(b["reutilizado"])
        self.assertAlmostEqual(a["luma_media"], b["luma_media"], delta=3)
        self.plan("cuadrado1080p30", fondo={"tipo": "liso"}, tema={"fondo": "#808080"})
        v = self.plan("cuadrado1080p30", fondo={"tipo": "liso"}, tema={"fondo": "#808080"}, color={"medios": {"color": "#FF2000", "fuerza": 1}, "vineta": 1})
        self.good("still", self.root, "--plan", v, "--at", 1)
        f = self.root / "vivo" / "foto1.jpg"
        c, e = pixel(f, 0, .5, .5), pixel(f, 0, .03, .03)
        self.assertTrue(c[0] > c[2] + 40 and sum(e) < sum(c) * .5, (c, e))


if __name__ == "__main__":
    unittest.main()
