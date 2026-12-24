"""Escenas 3D: validación de cada tipo, perfiles nuevos y fotogramas de verdad que no salen en negro ni todos iguales."""
import json
import os
import re
import tempfile
import unittest
from pathlib import Path

from comun import SCRIPTS, ff
from vscore import VSError, motion, styles, voices
from vscore.scenes3d import EFFECTS3D, SCENES3D

ASSETS = SCRIPTS.parent / "assets"
BIEN = {
    "texto3d": {"texto": "VICTORIA", "estilo": "oro", "movimiento": "cae", "sub": "Nivel superado"},
    "cubo": {"texto": "Tres **claves**", "items": ["escudo: Seguro", "Rápido", "Sin prisa"]},
    "bloques": {"texto": "La carrera **final**", "accion": "corre", "escenario": "ciudad", "personajes": ["Leo", "Nora"], "colores": ["rojo", "#22AA88"]},
    "mundo": {"texto": "ISLA PERDIDA", "escenario": "isla", "sub": "Ya disponible"},
    "ranking3d": {"texto": "Top 3", "items": ["Uno|10 pts", "Dos", "Tres"]},
    "carta": {"nombre": "Corona solar", "rareza": "legendario", "sub": "Solo hoy", "precio": "250"},
}
MAL = {  # tipo: cambios que tienen que rechazarse
    "texto3d": [{"texto": "x" * 15}, {"texto": None}, {"estilo": "plata"}, {"movimiento": "baila"}, {"color": "rojo"}],
    "cubo": [{"items": ["uno"]}, {"items": ["a"] * 7}, {"items": "uno"}, {"items": ["a", ""]}],
    "bloques": [{"accion": "nada"}, {"escenario": "luna"}, {"personajes": []}, {"personajes": ["a"] * 5}, {"personajes": ["x" * 15]}, {"accion": None}],
    "mundo": [{"escenario": "bosque"}, {"texto": "x" * 25}, {"items": ["a", "b"]}],
    "ranking3d": [{"items": ["uno"]}, {"items": ["a"] * 6}, {"texto": ""}],
    "carta": [{"rareza": "mítico"}, {"nombre": "x" * 21}, {"precio": "x" * 13}, {"objeto": "coche"}, {"rareza": None}],
}


def escena(tipo, **cambios):
    e = {"tipo": tipo, "dur": 3, **BIEN[tipo], **cambios}
    return {k: v for k, v in e.items() if v is not None}


class Validacion(unittest.TestCase):
    def test_correctas(self):
        self.assertEqual(set(SCENES3D), set(BIEN))
        for t in BIEN:
            with self.subTest(t):
                motion.check_scene(escena(t))

    def test_todas_las_opciones(self):
        for t, campos in SCENES3D.items():
            for f, (regla, _) in campos.items():
                for v in regla[1:] if regla[0] == "opcion" else ():
                    with self.subTest(f"{t}.{f}={v}"):
                        motion.check_scene(escena(t, **{f: v}))

    def test_rechazos(self):
        for t, casos in MAL.items():
            for c in casos:
                with self.subTest(f"{t} {c}"), self.assertRaises(VSError):
                    motion.check_scene(escena(t, **c))

    def test_efectos_para_la_linea_de_tiempo(self):
        self.assertEqual(set(EFFECTS3D), set(SCENES3D))
        for t, efectos in EFFECTS3D.items():
            for nombre, desde, hasta in efectos:
                self.assertTrue(isinstance(nombre, str) and nombre and isinstance(desde, (int, float)) and isinstance(hasta, (int, float)), t)
        plan = {"motion": {"escenas": [escena(t) for t in BIEN], "musica": {"arranca": 0}}}
        self.assertGreater(len(motion.tracks(plan)["efectos"]), len(BIEN))

    def test_el_dibujo_conoce_cada_opcion(self):
        js = (ASSETS / "motion" / "tresd.js").read_text(encoding="utf-8")
        for t in SCENES3D:
            self.assertRegex(js, rf"\n  {t}\(e, t, d")
        for campos in SCENES3D.values():
            for regla, _ in campos.values():
                for v in regla[1:] if regla[0] == "opcion" else ():
                    self.assertRegex(js, rf"\b{v}\b")
        self.assertNotRegex(js, r"Math\.random|Date\.now|performance\.now")  # el mismo instante sale siempre igual


class Perfiles(unittest.TestCase):
    def test_nuevos(self):
        d = json.loads((ASSETS / "perfiles.json").read_text(encoding="utf-8"))
        ids = [x["id"] for x in d]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertLessEqual({"yzz777", "limpio", "bloques", "gotham", "neon", "cine", "minimal", "retro"}, set(ids))
        for x in d:
            with self.subTest(x["id"]):
                self.assertLessEqual(set(x), styles.FIELDS)
                self.assertRegex(x["id"], r"^[a-z0-9-]{1,30}$")
                voices.check(x["voz"])
                motion.check_theme(x["tema"])
                motion.check_music({"bpm": x["bpm"]}, 1)
                self.assertTrue(len(x["inspiracion"]) <= 1500 and len(x["instrucciones"]) <= 3000)


class Dibujo(unittest.TestCase):
    def test_fotogramas(self):
        """Un fotograma a media escena de cada tipo: ni negro, ni plano, ni igual a otro; y repetirlo da lo mismo."""
        with tempfile.TemporaryDirectory(prefix="vs777 tresd ") as d:
            d = Path(d)
            es = [escena(t) for t in BIEN]
            plan = {"preset": "vertical720p30", "motion": {"tema": motion.check_theme({}), "musica": {"bpm": 120, "arranca": 0, "volumen": 1.0}, "recursos": {}, "escenas": es}}
            at = [i * 3 + 1.8 for i in range(len(es))]
            outs = [d / f"f{i}.jpg" for i in range(len(es) + 1)]
            motion.stills(plan, None, [*at, at[0]], outs, d, 360)
            for o, e in zip(outs, es):
                with self.subTest(e["tipo"]):
                    log = ff("-i", o, "-vf", "signalstats,metadata=print", "-f", "null", "-")
                    medio, bajo, alto = (float(re.search(rf"signalstats\.{k}=([\d.]+)", log)[1]) for k in ("YAVG", "YLOW", "YHIGH"))
                    self.assertGreater(medio, 24, "sale casi en negro")
                    self.assertGreater(alto - bajo, 25, "sale plano")
            datos = [o.read_bytes() for o in outs]
            self.assertEqual(len(set(datos)), len(es))
            self.assertEqual(datos[0], datos[-1])


if __name__ == "__main__":
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    unittest.main()
