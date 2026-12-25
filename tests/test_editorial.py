"""Escenas editoriales, curvas, desenfoque, propuestas desde la voz y exportación a 60 fps."""
import json
import tempfile
import time
import unittest
import wave
from pathlib import Path

from comun import ff, vs
from test_capas import TEXTO, Falso, pixel
from vscore import VSError, control, draft, editorial, hw, layers, looks, motion, plan, propose, subs

TITULAR = {"tipo": "titular", "dur": 3, "texto": "Corta donde **duele** hoy"}
HABLA = ("¿Por qué nadie termina sus vídeos? | Eh, bueno | El problema es el ritmo. | Yo antes usaba efectos, pero ahora corto en la palabra. | "
         "Sube la retención un 40% con eso. | Primero busca el gancho. | Primero busca el gancho bien. | Sígueme para la parte dos.")


def palabras(texto=HABLA, paso=0.3):
    t, out = 0.5, []
    for frase in texto.split("|"):
        for w in frase.split():
            out.append([round(t, 3), round(t + paso - 0.05, 3), w])
            t += paso
        t += 0.7
    return out


class Reglas(Falso):
    def motion(self, *escenas, **mas):
        return plan.validate({"motion": {"escenas": list(escenas) or [TITULAR], **mas}}, self.p)["motion"]

    def test_escenas(self):
        buenas = [TITULAR, {**TITULAR, "medio": "m1", "figura": "murcielago", "alinea": "der", "letra": "condensada", "forma": "sesgo", "color": "tinta", "sobre": "a", "pie": "b"},
                  {"tipo": "recorte", "dur": 2, "texto": "Hola", "medio": "m1"}, {"tipo": "fantasma", "dur": 2, "palabra": "40%", "texto": "más"},
                  {"tipo": "ficha", "dur": 3, "texto": "Lista", "items": ["Uno|1", "Dos"]}, {"tipo": "partida", "dur": 2, "texto": "Antes", "otro": "Ahora"}]
        self.assertEqual(len(self.motion(*buenas)["escenas"]), 6)
        self.assertEqual({e["tipo"] for e in buenas}, set(editorial.SCENES_ED))
        for mala in ({"tipo": "recorte", "dur": 2, "texto": "x"}, {"tipo": "recorte", "dur": 2, "texto": "x", "medio": "m2"}, {**TITULAR, "medio": "m9"}, {**TITULAR, "medio": "../x"},
                     {**TITULAR, "figura": "logo"}, {**TITULAR, "tiempos": [1]}):
            with self.subTest(mala), self.assertRaises(VSError):
                self.motion(mala)
        js = (motion.ASSETS / "editorial.js").read_text(encoding="utf-8")
        for k in editorial.SCENES_ED:
            self.assertRegex(js, rf"\n  {k}\(")
            self.assertIn(k, editorial.EFFECTS_ED)

    def test_curva_y_desenfoque(self):
        c = self.motion(capas=[{**TEXTO, "desenfoque": 12, "claves": [{"t": 0, "x": 0.2, "desenfoque": 30, "curva": "expo"}, {"t": 1, "x": 0.8, "curva": [0.1, -0.5, 0.9, 1.5]}],
                                "entrada": "medida", "entra_con": {"dur": 0.8, "sube": -90, "curva": [0, 0, 1, 1]}, "salida": "medida", "letra": "serif"}])["capas"][0]
        self.assertEqual(c["claves"][0]["curva"], list(layers.CURVES["expo"]))
        self.assertEqual((c["entra_con"]["sube"], c["entra_con"]["desenfoque"], c["sale_con"]["curva"]), (-90, 14, list(layers.CURVES["suave"])))
        self.assertNotIn("entra_con", self.motion(capas=[{**TEXTO, "entra_con": {"dur": 1}}])["capas"][0])
        self.assertNotIn("desenfoque", self.motion(capas=[TEXTO])["capas"][0])  # lo ya guardado no cambia
        for mala in ({"desenfoque": 61}, {"claves": [{"t": 0, "curva": [0, 0, 1]}]}, {"claves": [{"t": 0, "curva": [2, 0, 1, 1]}]}, {"claves": [{"t": 0, "curva": "x"}]},
                     {"entrada": "medida", "entra_con": {"giro": 1}}, {"entrada": "medida", "entra_con": {"dur": 9}}):
            with self.subTest(mala), self.assertRaises(VSError):
                self.motion(capas=[{**TEXTO, **mala}])

    def test_paletas(self):
        i = control.info()
        self.assertEqual(i["paletas"][0]["id"], "gotham")
        self.assertEqual((set(i["capas"]["curvas"]), i["capas"]["medida"]["desenfoque"][1]), (set(layers.CURVES), 60))
        draft.start(self.p, "v001")
        for k, (_, _, tema, fondo) in looks.PALETTES.items():
            self.assertEqual(motion.check_theme(tema), tema)
            draft.settings(self.p, {"paleta": k})
            m = draft.load(self.p)["plan"]["motion"]
            self.assertEqual((m["tema"], m["fondo"]["tipo"]), (tema, fondo))
        with self.assertRaises(VSError):
            draft.settings(self.p, {"paleta": "rosa"})

    def test_palabras_en_su_segundo(self):
        w = palabras("corta donde duele de verdad hoy")
        at = editorial.cues(TITULAR["texto"], w, 0, 3)
        self.assertEqual((at[:3], at[3]), ([w[0][0], w[1][0], w[2][0]], w[5][0]))
        self.assertIsNone(editorial.cues("nada que ver aquí", w, 0, 3))
        at = editorial.cues("Corta siempre donde duele", w, 0, 3)  # «siempre» no se dice: va entre sus vecinas
        self.assertTrue(at[0] < at[1] < at[2])

    def transcribe(self, mid="m3", texto=HABLA):
        self.p.data["medios"][mid]["duracion"] = 60
        self.p.save()
        (self.p.root / "analisis").mkdir(exist_ok=True)
        (self.p.root / "analisis" / f"{mid}.palabras.json").write_text(json.dumps({"idioma": "es", "palabras": palabras(texto)}), encoding="utf-8")

    def test_lo_que_se_oye(self):
        self.transcribe()
        w = palabras()
        m = self.motion({**TITULAR, "dur": 5}, capas=[{"id": "c1", "tipo": "audio", "medio": "m3", "ini": 1, "fin": 3, "desde": w[2][0]}])
        o = subs.heard(m, self.p)
        self.assertEqual((o[0], o[-1][1] <= 3), ([1.0, round(1 + w[2][1] - w[2][0], 3), w[2][2]], True))
        self.assertEqual(subs.heard(self.motion(capas=[{"id": "c1", "tipo": "audio", "medio": "m3", "ini": 1, "fin": 3, "volumen": 0}]), self.p), [])

    def test_propuesta(self):
        self.transcribe()
        antes = self.p.plan_names()
        d = propose.make(self.p, "m3", 60)
        self.assertEqual(self.p.plan_names(), antes)  # proponer no crea nada
        self.assertEqual([x["tipo"] for x in d["frases"]], ["gancho", "sobra", "gancho", "contraste", "dato", "sobra", "paso", "llamada"])
        self.assertEqual([x["usar"] for x in d["frases"]], [True, False, True, True, True, False, True, True])
        self.assertIn("**40%**", d["frases"][4]["clave"])
        corta = propose.make(self.p, "m3", 6)
        self.assertLessEqual(corta["duracion"], 6)
        self.assertTrue(corta["frases"][0]["usar"])
        propose.make(self.p, "m3", 60)
        r = propose.apply(self.p, "m3")
        self.assertEqual((r["plan"] in antes, r["frases"]), (False, 6))
        m = self.p.load_plan(r["plan"])[1]["motion"]
        self.assertEqual([e["tipo"] for e in m["escenas"]], ["titular", "recorte", "partida", "fantasma", "recorte", "titular"])
        t = 0
        for e, c in zip(m["escenas"], m["capas"]):  # la voz arranca con su escena y todo dura fotogramas enteros
            self.assertAlmostEqual(c["ini"], t, delta=0.002)
            self.assertAlmostEqual(e["dur"] * 30, round(e["dur"] * 30), delta=0.01)
            t += e["dur"]
        dicho = subs.heard(m, self.p)
        for frase in (d["frases"][0], d["frases"][3]):  # no se come ninguna palabra
            self.assertTrue({propose.plain(w) for w in frase["texto"].split()} <= {propose.plain(w[2]) for w in dicho})
        self.assertEqual(len(self.p.load_plan(propose.apply(self.p, "m3", use=[1, 8])["plan"])[1]["motion"]["escenas"]), 2)
        for malo in (lambda: propose.apply(self.p, "m3", use=[99]), lambda: propose.apply(self.p, "m3", use=[]), lambda: propose.apply(self.p, "m3", "montaje"), lambda: propose.apply(self.p, "m2"),
                     lambda: propose.make(self.p, "m3", 1), lambda: propose.make(self.p, "m1")):
            with self.assertRaises(VSError):
                malo()
        self.transcribe("m2")
        propose.make(self.p, "m2", 60)
        s = self.p.load_plan(propose.apply(self.p, "m2", "montaje")["plan"])[1]["segmentos"]
        self.assertTrue(all(a["fin"] <= b["inicio"] for a, b in zip(s, s[1:])), s)

    def test_calidad(self):
        for enc in ("libx264", "h264_qsv"):
            self.assertEqual(len({" ".join(hw.encoder_args(enc, q)) for q in ("ligera", "final", "alta", "mbps12")}), 4)
            self.assertIn("12M", hw.encoder_args(enc, "mbps12"))


class Real(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="vs777 editorial ñ ", ignore_cleanup_errors=True)
        cls.d = Path(cls.tmp.name)
        cls.root = cls.d / "p"
        ff("-f", "lavfi", "-i", "color=white:s=300x300", "-frames:v", "1", cls.d / "f.png")
        ff("-f", "lavfi", "-i", "aevalsrc='0.5*sin(2*PI*900*t)*lt(mod(t,1),0.1)':d=5", cls.d / "clics.wav")  # un pitido cada segundo justo
        assert vs("init", cls.root)["ok"] and vs("import", cls.root, cls.d / "f.png", cls.d / "clics.wav")["ok"]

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

    def plan(self, preset="vertical720p30", **m):
        j = self.d / "g.json"
        j.write_text(json.dumps({"preset": preset, "audio": {"normalizar": False}, "motion": {"tema": looks.PALETTES["editorial"][2], "musica": {"volumen": 0}, **m}}), encoding="utf-8")
        return self.good("plan", self.root, j)["plan"]

    def test_1_se_ve(self):
        L = {"tipo": "lienzo", "dur": 2}
        v = self.plan(fondo={"tipo": "crema"}, escenas=[L, {**L, "fondo": {"tipo": "carbon"}, "transicion": "corte"}, {**L, "fondo": {"tipo": "acento"}, "transicion": "corte"}],
                      capas=[{"id": "c1", "tipo": "imagen", "medio": "m1", "ini": 0, "fin": 2, "ancho": 0.2, "y": 0.5, "entrada": "ninguna", "salida": "ninguna",
                              "claves": [{"t": 0, "x": 0.1, "curva": [1, 0, 1, 0]}, {"t": 2, "x": 0.9}]},
                             {"id": "c2", "tipo": "forma", "figura": "rectangulo", "color": "#000000", "ini": 4, "fin": 6, "ancho": 0.3, "alto": 1, "desenfoque": 60, "entrada": "ninguna", "salida": "ninguna"}])
        self.good("still", self.root, "--plan", v, "--at", 1, 2.01, 3, 5)
        f = [self.root / "vivo" / f"foto{i}.jpg" for i in (1, 2, 3, 4)]
        self.assertGreater(min(pixel(f[0], 0, .8, .2)), 190)  # crema
        self.assertLess(max(pixel(f[1], 0, .8, .2)), 70)  # corte: el fondo cambia en el primer fotograma, sin fundirse
        r = pixel(f[3], 0, .1, .1)
        self.assertGreater(r[0], r[2] + 90)  # acento
        self.assertGreater(min(pixel(f[0], 0, .1, .5)), 245)  # con esa curva, a mitad de camino la foto casi no se ha movido
        borde = pixel(f[3], 0, .35, .5)
        self.assertTrue(25 < borde[0] < 190, borde)  # el borde del rectángulo está difuminado

    def test_2_a_60_y_a_tiempo(self):
        v = self.plan(escenas=[{**TITULAR, "dur": 5}], capas=[{"id": "c1", "tipo": "audio", "medio": "m2", "ini": 0, "fin": 5}])
        otro = self.plan("cuadrado1080p30", escenas=[{"tipo": "ficha", "dur": 2, "texto": "Hola", "items": ["a|1", "b|2"]}])
        for x in (v, otro):
            self.good("approve", self.root, "--plan", x, "--direct")
        r = self.good("batch", self.root, "--plan", v, otro, "--fps", 60, "--short", 720, "--quality", "ligera")
        self.assertEqual([(x["fps"], x["tamano"]) for x in r["exportados"]], [(60, "720x1280"), (60, "720x720")])
        self.assertEqual(r["fallos"], [])
        self.assertTrue(all(x["desajuste_audio_s"] < 0.05 for x in r["exportados"]), r)
        f = self.d / "s.wav"
        ff("-i", self.root / r["exportados"][0]["archivo"], "-ac", "1", "-ar", "8000", f)
        with wave.open(str(f)) as w:
            s = memoryview(w.readframes(w.getnframes())).cast("h")
        for seg in range(1, 5):  # cada pitido sigue en su segundo: no hay deriva
            i = next(i for i in range(int((seg - .3) * 8000), int((seg + .3) * 8000)) if abs(s[i]) > 3000)
            self.assertAlmostEqual(i / 8000, seg, delta=0.03)
        self.assertFalse(vs("batch", self.root, "--plan", self.plan(escenas=[TITULAR]))["ok"])  # sin aprobar, ni empieza


if __name__ == "__main__":
    unittest.main()
