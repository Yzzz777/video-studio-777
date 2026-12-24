"""Elementos: validación de formas, pegatinas, máscaras, mezclas y textos animados, y dibujo real cuando ya están enganchados."""
import re
import tempfile
import unittest
from pathlib import Path

from comun import SCRIPTS
from vscore import VSError, elements, layers, motion

JS = (SCRIPTS.parent / "assets" / "motion" / "elementos.js").read_text(encoding="utf-8")
ENGANCHADO = "forma" in layers.TYPES and "elementos.js" in motion.SCRIPTS


class Validacion(unittest.TestCase):
    def test_correctas(self):
        for f in elements.SHAPES:
            r = elements.check({"tipo": "forma", "figura": f, "borde": {"color": "#112233", "grosor": 8}, "trazo": True, "mezcla": "luz"})
            self.assertEqual((r["figura"], r["relleno"], r["trazo"]), (f, f not in elements.LINES, True))
        for p, v in elements.STICKERS.items():
            r = elements.check({"tipo": "pegatina", "pegatina": p, "color": "#112233"})
            self.assertEqual((r.get("texto"), r["anima"]), (v[3], True))
        for m in elements.MASKS:
            r = elements.check({"tipo": "imagen", "mascara": m, "suave": 0.5})
            self.assertEqual(r["forma"], "circulo" if m in elements.SQUARE else "libre")
        for t in elements.TEXT_FX:
            for f in elements.FONTS:
                elements.check({"tipo": "texto", "anima_texto": t, "letra": f})
        self.assertEqual(elements.check({"tipo": "texto"}), {})  # las capas de siempre no cambian
        self.assertEqual(elements.check({"tipo": "imagen", "mascara": None}), {})

    def test_rechazos(self):
        for c in (
            {"tipo": "forma"}, {"tipo": "forma", "figura": "rombo"}, {"tipo": "forma", "figura": "circulo", "color": "rojo"}, {"tipo": "forma", "figura": "circulo", "alto": 9},
            {"tipo": "forma", "figura": "linea", "relleno": True}, {"tipo": "forma", "figura": "circulo", "borde": {"ancho": 3}}, {"tipo": "forma", "figura": "circulo", "borde": {"grosor": 0}},
            {"tipo": "forma", "figura": "circulo", "trazo": 1}, {"tipo": "pegatina"}, {"tipo": "pegatina", "pegatina": "gato"}, {"tipo": "pegatina", "pegatina": "fuego", "texto": "a"},
            {"tipo": "pegatina", "pegatina": "teclado", "texto": "ENTER"}, {"tipo": "pegatina", "pegatina": "nuevo", "texto": " "}, {"tipo": "pegatina", "pegatina": ["fuego"]},
            {"tipo": "imagen", "mascara": "nube"}, {"tipo": "imagen", "suave": 0.5}, {"tipo": "video", "mascara": "tira", "suave": 2}, {"tipo": "imagen", "mascara": "tira", "cubre": True},
            {"tipo": "texto", "anima_texto": "salto"}, {"tipo": "texto", "letra": "comic"}, {"tipo": "texto", "mezcla": "suma"},
        ):
            with self.subTest(c), self.assertRaises(VSError):
                elements.check(c)

    def test_listas_para_la_app(self):
        for k, lista in elements.info().items():
            self.assertTrue(lista, k)
            for x in lista:
                self.assertTrue({"id", "nombre", "descripcion", "categoria"} <= set(x) and all(x[c] for c in ("id", "nombre", "descripcion", "categoria")), x)
        self.assertEqual((len(elements.SHAPES), len(elements.STICKERS)), (14, 40))

    def test_el_dibujo_conoce_cada_id(self):
        for p in elements.STICKERS:
            self.assertRegex(JS, rf'\n  {p}: \["#[0-9A-F]{{6}}", ')
        for k in (*elements.SHAPES, *elements.MASKS, *elements.BLENDS, *elements.TEXT_FX, *elements.FONTS):
            self.assertRegex(JS, rf"\b{k}\b")
        self.assertIsNone(re.search(r"Math\.random|Date\.now|performance\.now", JS))


@unittest.skipUnless(ENGANCHADO, "elementos.js todavía no está enganchado: ver references/elementos.md")
class Dibujo(unittest.TestCase):
    def test_se_ven_y_se_repiten(self):
        with tempfile.TemporaryDirectory(prefix="vs777 elementos ") as d:
            d = Path(d)
            capas = [{"tipo": "forma", "figura": "estrella", "trazo": True}, {"tipo": "pegatina", "pegatina": "fuego"}, {"tipo": "texto", "texto": "Hola **ya**", "anima_texto": "rebote"}]
            capas = [{"id": f"c{i + 1}", "ini": i * 2 + 1, "fin": i * 2 + 2, **c} for i, c in enumerate(capas)]
            plan = {"preset": "vertical720p30", "motion": {"tema": motion.check_theme({}), "musica": {"bpm": 120, "arranca": 0, "volumen": 1.0}, "recursos": {}, "escenas": [{"tipo": "lienzo", "dur": 7}], "capas": capas}}
            outs = [d / f"{i}.jpg" for i in range(5)]
            motion.stills(plan, None, [0.5, 1.6, 3.6, 5.7, 3.6], outs, d, 360)
            n = [len(o.read_bytes()) for o in outs]
            self.assertTrue(all(x > n[0] * 1.08 for x in n[1:4]), n)  # con algo dibujado, la imagen pesa más que el fondo solo
            self.assertEqual(outs[2].read_bytes(), outs[4].read_bytes())


if __name__ == "__main__":
    unittest.main()
