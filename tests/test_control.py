"""Control del proyecto y servidor MCP: permisos, validación y versiones. Rápido: no usa FFmpeg ni navegador."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from comun import SCRIPTS
from test_motion import GUION
import mcp_server
from vscore import VSError, control, draft, motion, plan, subs
from vscore.project import Project, fingerprint, write_json


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="vs777 control ")
        self.dir = Path(self.tmp.name)
        self.p = Project.create(self.dir / "demo", "Demo")
        self.p.add_plan(plan.validate(GUION, self.p))
        os.environ["VS777_PROYECTOS"] = str(self.dir)

    def tearDown(self):
        os.environ.pop("VS777_PROYECTOS")
        self.tmp.cleanup()


class Control(Base):
    def test_cada_escena_tiene_efectos(self):
        self.assertEqual(set(motion.EFFECTS), set(motion.SCENES))

    def test_pistas(self):
        t = control.tracks(self.p.load_plan("v001")[1])
        self.assertEqual([(e["ini"], e["fin"]) for e in t["escenas"]], [(0, 2), (2, 4), (4, 6)])
        for k in ("textos", "efectos", "musica"):
            for b in t[k]:
                self.assertTrue(0 <= b["ini"] < b["fin"] <= 6, (k, b))

    def test_editar_crea_version(self):
        es = self.p.load_plan("v001")[1]["motion"]["escenas"]
        es[0]["texto"] = "Otra"
        self.assertEqual(control.save_scenes(self.p, "v001", es), "v002")
        self.assertEqual(self.p.load_plan("v001")[1]["motion"]["escenas"][0]["texto"], "Hola **mundo**")
        es[0]["dur"] = 900
        with self.assertRaises(VSError):
            control.save_scenes(self.p, "v001", es)
        self.assertEqual(self.p.plan_names(), ["v001", "v002"])

    def test_rechazar_quita_el_permiso(self):
        d = self.p.load_plan("v001")[1]
        self.p.data["aprobaciones"]["v001"] = {"huella": fingerprint(d), "fecha": "", "nota": ""}
        self.assertTrue(self.p.is_approved("v001", d))
        control.reject(self.p, "v001")
        self.assertFalse(Project(self.p.root).is_approved("v001", d))

    def test_senales(self):
        with self.assertRaises(VSError):
            control.signal(self.p, "pause")
        write_json(self.p.root / "estado.json", {"estado": "en curso", "pid": os.getpid()})
        control.signal(self.p, "pause")
        self.assertTrue((self.p.root / "pausa").exists())
        control.signal(self.p, "cancel")
        self.assertTrue((self.p.root / "cancelar").exists() and not (self.p.root / "pausa").exists())

    def test_proceso_muerto(self):
        dead = subprocess.Popen([sys.executable, "-c", ""])
        dead.wait()
        write_json(self.p.root / "estado.json", {"estado": "en curso", "pid": dead.pid})
        self.assertEqual(control.job(self.p)["estado"], "interrumpido")


class Mcp(Base):
    def habla(self, *lineas):
        text = "\n".join(x if isinstance(x, str) else json.dumps(x) for x in lineas) + "\n"
        r = subprocess.run([sys.executable, str(SCRIPTS / "mcp_server.py")], input=text.encode(), capture_output=True, timeout=30)
        return [json.loads(x) for x in r.stdout.splitlines()]

    def usa(self, *usos):
        rs = self.habla(*({"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": n, "arguments": a}} for i, (n, a) in enumerate(usos)))
        rs.sort(key=lambda r: r["id"])  # el servidor contesta según va acabando
        return [(r["result"]["isError"], json.loads(r["result"]["content"][0]["text"])) for r in rs]

    def test_protocolo(self):
        r = self.habla({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
                       {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                       {"jsonrpc": "2.0", "id": 3, "method": "otra/cosa"}, "esto no es json")
        self.assertEqual(r[0]["result"]["protocolVersion"], "2025-03-26")
        self.assertTrue(all(t["inputSchema"]["additionalProperties"] is False for t in r[1]["result"]["tools"]))
        self.assertEqual((r[2]["error"]["code"], r[3]["error"]["code"], len(r)), (-32601, -32700, 4))

    def test_permisos(self):
        malos = [("ver_proyecto", {"proyecto": "../demo"}), ("ver_proyecto", {"proyecto": str(self.p.root)}), ("ver_plan", {"proyecto": "demo", "plan": "../../x"}),
                 ("progreso", {"proyecto": "demo", "extra": 1}), ("progreso", {"proyecto": 5}), ("progreso", {}), ("controlar", {"proyecto": "demo", "accion": "borrar"}),
                 ("exportar", {"proyecto": "demo", "plan": "v001"}), ("aprobar", {"proyecto": "demo", "plan": "v001"}),
                 ("editar_escena", {"proyecto": "demo", "escena": 1, "cambios": {"dur": 2}}), ("nuevo_proyecto", {"nombre": "../.."}), ("guardar_montaje", {"proyecto": "demo", "montaje": {"segmentos": []}}),
                 ("ver_fotogramas", {"proyecto": "demo", "segundos": [1], "plan": "../x"})]
        for uso, (mal, r) in zip(malos, self.usa(*malos)):
            with self.subTest(uso):
                self.assertTrue(mal and r["error"])

    def test_trabajo(self):
        r = self.usa(("listar_proyectos", {}), ("ver_proyecto", {"proyecto": "demo"}), ("tipos_de_escena", {}), ("progreso", {"proyecto": "demo"}), ("listar_voces", {}))
        self.assertFalse(any(mal for mal, _ in r), r)
        self.assertEqual((r[0][1]["proyectos"], len(r[1][1]["planes"])), (["demo"], 1))
        self.assertNotIn("carpeta", r[1][1])


class Borrador(Base):
    def test_edicion_paso_a_paso(self):
        draft.start(self.p, "v001")
        draft.edit(self.p, 1, {"texto": "Otra **cosa**", "transicion": "barrido"}, "guionista")
        draft.add(self.p, 2, {"tipo": "aro", "dur": 2, "texto": "Ya"}, "diseno")
        draft.move(self.p, 2, 1, "diseno")
        draft.settings(self.p, {"voz": {"id": "davefx"}, "subtitulos": {"estilo": "caja"}, "tema": {"a": "#112233"}}, "sonido")
        draft.edit(self.p, 2, {"transicion": None})
        es = draft.summary(self.p)["escenas"]
        self.assertEqual([e["tipo"] for e in es], ["aro", "frase", "numero", "cierre"])
        self.assertNotIn("transicion", es[1])
        self.assertEqual(self.p.load_plan("v001")[1]["motion"]["escenas"][0]["texto"], "Hola **mundo**")  # la versión guardada no se toca
        self.assertEqual(draft.commit(self.p)["plan"], "v002")
        self.assertFalse(draft.file(self.p).exists())
        pasos = [json.loads(x) for x in (self.p.root / "vivo" / "ia.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual({x["agente"] for x in pasos}, {"director", "guionista", "diseno", "sonido"})

    def test_errores_no_estropean_el_borrador(self):
        draft.start(self.p, "v001")
        antes = draft.load(self.p)["plan"]
        for f in (lambda: draft.edit(self.p, 9, {"texto": "x"}), lambda: draft.edit(self.p, 1, {"dur": 99}), lambda: draft.edit(self.p, 1, {"zoom": 1}),
                  lambda: draft.edit(self.p, 1, {"tipo": "magia"}), lambda: draft.add(self.p, 1, {"tipo": "aro", "dur": 2}), lambda: draft.settings(self.p, {"voz": {"id": "nadie"}}),
                  lambda: draft.settings(self.p, {"preset": "x"}), lambda: draft.edit(self.p, True, {"texto": "x"})):
            with self.assertRaises(VSError):
                f()
        self.assertEqual(draft.load(self.p)["plan"], antes)

    def test_varios_agentes_a_la_vez(self):
        draft.start(self.p, "v001")
        with ThreadPoolExecutor(4) as ex:
            rs = list(ex.map(lambda i: mcp_server.call("editar_escena", {"proyecto": "demo", "escena": i % 3 + 1, "cambios": {"dur": 2 + i % 4}}), range(24)))
        self.assertEqual(len(rs), 24)
        self.assertEqual(len(draft.summary(self.p)["escenas"]), 3)


class Subtitulos(unittest.TestCase):
    P = [[0.0, 0.3, "Hola,"], [0.35, 0.6, "esto"], [0.6, 0.8, "es"], [0.8, 1.2, "Quarki."], [2.0, 2.4, "Funciona"]]

    def test_grupos(self):
        g = subs.groups(self.P, 3)
        self.assertEqual([[w[2] for w in x["p"]] for x in g], [["Hola,"], ["esto", "es", "Quarki."], ["Funciona"]])
        self.assertTrue(all(a["b"] <= b["a"] for a, b in zip(g, g[1:])))

    def test_archivos_y_ass(self):
        with tempfile.TemporaryDirectory() as d:
            subs.write_files(self.P, Path(d) / "x")
            self.assertIn("00:00:02,000 --> 00:00:02,", (Path(d) / "x.srt").read_text(encoding="utf-8"))
            self.assertTrue((Path(d) / "x.vtt").read_text(encoding="utf-8").startswith("WEBVTT"))
        a = subs.ass([[0.5, 1.0, "a{\\b1}\\N"], [5, 6, "fuera"]], subs.check({}), (1080, 1920), 0.4, 2)
        self.assertNotIn("fuera", a)
        self.assertNotIn("\\b1", a)
        self.assertIn("0:00:00.10,", a)


class Cache(Base):
    def test_solo_se_repite_lo_cambiado(self):
        m = self.p.load_plan("v001")[1]["motion"]
        k = lambda m, a, b: fingerprint(motion.frame_key(m, {}, a, b))  # noqa: E731
        otro = json.loads(json.dumps(m))
        otro["escenas"].append({"tipo": "aro", "dur": 2, "texto": "x"})
        self.assertEqual(k(m, 0, 1), k(otro, 0, 1))
        self.assertNotEqual(k(m, 4, 6), k(otro, 4, 6))
        otro = json.loads(json.dumps(m))
        otro["escenas"][0]["locucion"] = "la voz no cambia la imagen"
        self.assertEqual(k(m, 0, 2), k(otro, 0, 2))


if __name__ == "__main__":
    unittest.main()
