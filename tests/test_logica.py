"""Rápidas, sin FFmpeg."""
import tempfile
import unittest
from pathlib import Path

import comun  # noqa: F401
from vscore import VSError, hw, plan, project, render

MEDIA = {"duracion": 60.0, "ancho": 1920, "alto": 1080, "fps": 30, "audio": "aac"}


class FakeProject:
    def media(self, mid):
        if mid != "m1":
            raise VSError("no importado")
        return MEDIA


def seg(a, b, **k):
    return {"medio": "m1", "inicio": a, "fin": b, **k}


class Plan(unittest.TestCase):
    def ok(self, **k):
        return plan.validate({"segmentos": [seg(0, 5)], **k}, FakeProject())

    def test_valores_por_defecto(self):
        p = self.ok()
        self.assertEqual((p["preset"], p["encaje"], p["audio"]["lufs"]), ("1080p30", "bandas", -14))

    def test_rechazos(self):
        malos = [
            {"segmentos": []}, {"segmentos": [seg(5, 5)]}, {"segmentos": [seg(-1, 5)]},
            {"segmentos": [seg(0, 61)]}, {"segmentos": [seg("0", 5)]}, {"segmentos": [seg(0, float("nan"))]},
            {"segmentos": [seg(True, 5)]}, {"segmentos": [{**seg(0, 5), "medio": "m9"}]},
            {"segmentos": [seg(0, 5, zoom=2)]}, {"transiciones": []}, {"preset": "8k"}, {"encaje": "x"},
            {"audio": {"lufs": 0}}, {"audio": {"normalizar": "si"}}, {"audio": []},
        ]
        for m in malos:
            with self.subTest(m), self.assertRaises(VSError):
                self.ok(**m)

    def test_silencios(self):
        a = {"duracion": 12.0, "silencios": [[0, 1], [3, 5], [8, 12]]}
        s = plan.without_silences("m1", a, "1080p30")["segmentos"]
        self.assertEqual([(x["inicio"], x["fin"]) for x in s], [(0.88, 3.12), (4.88, 8.12)])

    def test_todo_silencio(self):
        with self.assertRaises(VSError):
            plan.without_silences("m1", {"duracion": 9.0, "silencios": [[0, 9.0]]}, "1080p30")

    def test_ventana(self):
        p = plan.slice_plan({"segmentos": [seg(0, 4), seg(10, 20)]}, 2, 5)
        self.assertEqual([(x["inicio"], x["fin"]) for x in p["segmentos"]], [(2, 4), (10, 13)])


class Motor(unittest.TestCase):
    def test_sin_deriva(self):
        """300 cortes de 0.35 s: el total no puede alejarse más de un fotograma."""
        segs = [seg(i * 0.1, i * 0.1 + 0.35) for i in range(300)]
        n = sum(c["frames"] for c in render.chunks({"segmentos": segs}, 30, 30))
        self.assertLessEqual(abs(n - 300 * 0.35 * 30), 1)

    def test_fragmentos_continuos(self):
        c = render.chunks({"segmentos": [seg(1, 41)]}, 30, 30)
        self.assertEqual([(x["inicio"], x["frames"]) for x in c], [(1, 900), (31, 300)])

    def test_perfiles(self):
        self.assertEqual([hw.profile_name(m) for m in (3916, 7900, 16200, 32500)], ["4gb", "8gb", "16gb", "32gb"])

    def test_bloqueo_unico(self):
        with render.heavy_lock():
            with self.assertRaises(VSError):
                with render.heavy_lock():
                    pass


class Proyecto(unittest.TestCase):
    def test_salida_no_sobrescribe_ni_escapa(self):
        with tempfile.TemporaryDirectory() as d:
            p = project.Project.create(Path(d) / "p", "../../malo")
            a = p.new_output("salidas", p.data["nombre"], ".mp4")
            self.assertEqual(a.parent, p.root / "salidas")
            a.touch()
            self.assertNotEqual(a, p.new_output("salidas", p.data["nombre"], ".mp4"))
            with self.assertRaises(VSError):
                project.Project.create(p.root)
            with self.assertRaises(VSError):
                p.load_plan("../proyecto")


if __name__ == "__main__":
    unittest.main()
