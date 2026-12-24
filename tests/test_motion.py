"""Motion graphics: validación, servidor local protegido y un render corto de verdad."""
import copy
import http.client
import http.server
import json
import tempfile
import threading
import unittest
from pathlib import Path

from comun import ff, vs
from vscore import VSError, motion, plan

GUION = {"preset": "vertical720p30", "motion": {"musica": {"bpm": 120, "arranca": 1}, "escenas": [
    {"tipo": "frase", "dur": 2, "texto": "Hola **mundo**"},
    {"tipo": "numero", "dur": 2, "hasta": 42, "texto": "prueba", "destello": True},
    {"tipo": "cierre", "dur": 2, "nombre": "Fin"}]}}


class Validacion(unittest.TestCase):
    def test_correcto(self):
        self.assertEqual(plan.duration(plan.validate(GUION, None)), 6)

    def test_rechazos(self):
        def cambia(f):
            g = copy.deepcopy(GUION)
            f(g)
            return g
        e0 = lambda g: g["motion"]["escenas"][0]  # noqa: E731
        for n, f in {
            "tipo": lambda g: e0(g).update(tipo="magia"), "campo": lambda g: e0(g).update(zoom=1),
            "falta": lambda g: e0(g).pop("texto"), "dur": lambda g: e0(g).update(dur=60),
            "texto largo": lambda g: e0(g).update(texto="a" * 200), "vacío": lambda g: g["motion"].update(escenas=[]),
            "color": lambda g: g["motion"].update(tema={"a": "red;}"}), "preset": lambda g: g.update(preset="1080p60"),
            "recurso": lambda g: g["motion"].update(recursos={"avatar": __file__}),
            "mezcla": lambda g: g.update(segmentos=[]),
        }.items():
            with self.subTest(n), self.assertRaises(VSError):
                plan.validate(cambia(f), None)


class Servidor(unittest.TestCase):
    def test_clave_y_host(self):
        ses = motion.Session(None, {"x": 1}, {}, [], None, [], 30)
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), ses.handler())
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def pide(ruta, host=None):
            c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=5)
            c.request("GET", ruta, headers={"Host": host or f"127.0.0.1:{srv.server_port}"})
            code = c.getresponse().status
            c.close()
            return code
        try:
            self.assertEqual(pide(f"/{ses.token}/trabajo"), 200)
            self.assertEqual(pide("/trabajo"), 404)
            self.assertEqual(pide(f"/{ses.token}/trabajo", "malo.com"), 404)
            self.assertEqual(pide(f"/{ses.token}/../../vs777.py"), 404)
        finally:
            srv.shutdown()
            srv.server_close()


class Render(unittest.TestCase):
    def test_corto(self):
        with tempfile.TemporaryDirectory(prefix="vs777 motion ") as d:
            p, j = Path(d) / "p", Path(d) / "g.json"
            j.write_text(json.dumps(GUION), encoding="utf-8")
            self.assertTrue(vs("init", p)["ok"])
            self.assertTrue(vs("plan", p, j)["ok"])
            a = vs("preview", p, "--duration", "5")
            self.assertTrue(a["ok"], a)
            self.assertEqual((a["tamano"], a["fotogramas"]), ("540x960", 150))
            log = ff("-i", p / a["archivo"], "-af", "volumedetect", "-vf", "blackdetect=d=0.5:pix_th=0.02", "-f", "null", "-")
            self.assertNotIn("black_start", log)
            self.assertGreater(float(log.split("max_volume:")[1].split()[0]), -20)
            b = vs("preview", p, "--duration", "5")
            self.assertEqual(b["fragmentos_reutilizados"], b["fragmentos"], b)


if __name__ == "__main__":
    unittest.main()
