"""Con FFmpeg de verdad. Pantalla blanca = tono, negra = silencio: mide la sincronía tras los cortes."""
import json
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from comun import CLI, ff, vs
from vscore.project import sha256

ON = "lt(t,3)+between(t,5,8)+gte(t,10)"


class Video(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="vs777 prueba ñ ")
        cls.d = Path(cls.tmp.name)
        cls.src = cls.d / "mi vídeo.mp4"
        ff("-f", "lavfi", "-i", f"color=black:s=1280x720:r=30:d=12,drawbox=t=fill:c=white:enable='{ON}'",
           "-f", "lavfi", "-i", f"sine=f=440:r=44100:d=12,volume='0.3*({ON})':eval=frame:precision=double",
           "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", cls.src)
        cls.hash = sha256(cls.src)
        cls.p = cls.d / "proyecto"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def good(self, *a):
        r = vs(*a)
        self.assertTrue(r["ok"], r)
        return r

    def bad(self, text, *a):
        r = vs(*a)
        self.assertFalse(r["ok"], r)
        self.assertIn(text, r["error"])

    def test_1_flujo_completo(self):
        p = self.p
        self.good("init", p, "--name", "Demo")
        self.assertIn("m1", self.good("import", p, self.src))
        a = self.good("analyze", p, "m1")
        self.assertEqual(len(a["silencios"]), 2)
        self.assertEqual(len(a["escenas"]), 4)
        r = self.good("propose", p, "m1", "--preset", "1080p30")
        self.assertAlmostEqual(r["duracion_nueva"], 8.48, delta=0.15)
        self.bad("no está aprobado", "export", p, "--plan", "v001")
        self.bad("prueba vigente", "approve", p, "--plan", "v001")
        t = self.good("preview", p, "--duration", "6")
        self.assertTrue((p / t["archivo"]).is_file() and (p / t["hoja"]).is_file())
        self.good("approve", p, "--plan", "v001", "--note", "test")
        e = self.good("export", p, "--plan", "v001")
        print("\nEXPORTACIÓN", json.dumps(e, ensure_ascii=False))
        out = p / e["archivo"]
        log = ff("-i", out, "-vf", "blackdetect=d=0.1:pix_th=0.2", "-af",
                 "silencedetect=noise=-35dB:d=0.1,ebur128=framelog=quiet", "-f", "null", "-")
        v = [float(x) for m in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log) for x in m]
        s = [float(x) for x in re.findall(r"silence_(?:start|end): ([\d.]+)", log)]
        self.assertEqual((len(v), len(s)), (4, 4), log[-1500:])
        gaps = [round(abs(x - y) * 1000) for x, y in zip(v, s)]
        print("DESAJUSTE IMAGEN-SONIDO (ms)", gaps)
        self.assertLess(max(gaps), 45)
        lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])
        print("VOLUMEN", lufs)
        self.assertAlmostEqual(lufs, -14, delta=1)
        # repetir: reutiliza todo y no sobrescribe
        e2 = self.good("export", p, "--plan", "v001")
        self.assertEqual(e2["fragmentos_reutilizados"], e2["fragmentos"])
        self.assertNotEqual(e["archivo"], e2["archivo"])
        # cambiar el plan a mano anula la aprobación
        f = p / "planes" / "v001.json"
        d = json.loads(f.read_text(encoding="utf-8"))
        d["segmentos"][0]["fin"] = 2
        f.write_text(json.dumps(d), encoding="utf-8")
        self.bad("no está aprobado", "export", p, "--plan", "v001")
        self.assertIn("SHA-256", self.good("status", p, "--verify")["medios"]["m1"]["original"])
        self.assertEqual(sha256(self.src), self.hash)

    def test_2_cancelar_y_reanudar(self):
        p = self.d / "cancelar"
        self.good("init", p)
        self.good("import", p, self.src)
        j = self.d / "plan.json"
        j.write_text(json.dumps({"preset": "1080p30", "segmentos": [
            {"medio": "m1", "inicio": i, "fin": i + 2} for i in range(6)]}), encoding="utf-8")
        self.good("plan", p, j)
        self.good("preview", p, "--duration", "5")
        self.good("approve", p, "--plan", "v001")
        proc = subprocess.Popen([sys.executable, str(CLI), "export", str(p), "--plan", "v001", "--encoder", "libx264"],
                                stdout=subprocess.PIPE, text=True, encoding="utf-8")
        for _ in range(600):
            try:
                st = json.loads((p / "estado.json").read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                st = {}
            if st.get("tipo") == "exportación" and st.get("etapa", "").startswith("fragmento 2"):
                break
            time.sleep(0.1)
        self.good("cancel", p)
        out, _ = proc.communicate(timeout=40)
        self.assertIn("cancelado", json.loads(out)["error"])
        self.assertEqual(json.loads((p / "estado.json").read_text(encoding="utf-8"))["estado"], "cancelado")
        self.assertEqual(list((p / "salidas").iterdir()), [])
        e = self.good("export", p, "--plan", "v001", "--encoder", "libx264")
        self.assertGreaterEqual(e["fragmentos_reutilizados"], 1)

    def test_3_vertical_sin_audio_y_seguridad(self):
        mudo = self.d / "mudo.mkv"
        ff("-f", "lavfi", "-i", "testsrc2=s=854x480:r=25:d=6", "-c:v", "libx264", "-preset", "ultrafast", mudo)
        p = self.d / "vertical"
        self.good("init", p)
        self.good("import", p, mudo)
        j = self.d / "v.json"
        j.write_text(json.dumps({"preset": "vertical720p30", "encaje": "recortar", "audio": {"reducir_ruido": True},
                                 "segmentos": [{"medio": "m1", "inicio": 0.5, "fin": 6}]}), encoding="utf-8")
        self.good("plan", p, j)
        self.good("preview", p, "--duration", "5")
        self.good("approve", p, "--plan", "v001")
        e = self.good("export", p, "--plan", "v001")
        self.assertEqual((e["tamano"], e["duracion"], e["volumen_normalizado"]), ("720x1280", 5.5, False))
        lista = self.d / "trampa.m3u8"
        lista.write_text("#EXTM3U\n#EXTINF:5,\nmudo.mkv\n#EXT-X-ENDLIST\n")
        self.assertFalse(vs("import", p, lista)["ok"])
        with open(mudo, "ab") as f:
            f.write(b"x")
        self.bad("ha cambiado", "export", p, "--plan", "v001")


if __name__ == "__main__":
    unittest.main()
