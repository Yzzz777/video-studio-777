"""Fondos, efectos, transiciones, escenas nuevas, reproducción rápida, imágenes libres, canales y pasos de los agentes. Nada de esto sale a internet."""
import copy
import http.server
import json
import os
import socket
import tempfile
import threading
import time
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from comun import ff, vs
from test_capas import Falso, pixel, volumen
import mcp_server
from vscore import VSError, channel, control, draft, library, looks, motion, plan, quick, render
from vscore.project import Project, fingerprint, sha256

FRASE = {"tipo": "frase", "dur": 2, "texto": "Hola"}
NUEVAS = [{"tipo": "lista", "dur": 4, "texto": "Tres **pasos**", "items": ["uno", "dos", "tres"]}, {"tipo": "comparacion", "dur": 4, "texto": "Así", "antes": "a mano", "despues": "con **ayuda**"},
          {"tipo": "cita", "dur": 4, "texto": "Una frase bastante larga que **no cabe** en una sola línea", "autor": "Nadie"}, {"tipo": "cuenta", "dur": 4, "desde": 5, "texto": "¡Ya!"},
          {"tipo": "grafico", "dur": 4, "texto": "Datos", "unidad": "%", "datos": [{"nombre": "Uno", "valor": 12.5}, {"nombre": "Dos", "valor": 40}, {"nombre": "Cero", "valor": 0}]}]


class Validacion(Falso):
    def motion(self, *escenas, **mas):
        return plan.validate({"preset": "vertical720p30", "motion": {"escenas": list(escenas) or [FRASE], **mas}}, self.p)["motion"]

    def test_fondos(self):
        self.assertNotIn("fondo", self.motion())
        self.assertEqual(self.motion(fondo={"tipo": "ciudad"})["fondo"], {"tipo": "ciudad", "intensidad": 0.6})
        self.assertEqual(self.motion({**FRASE, "fondo": {"tipo": "foto", "medio": "m1", "intensidad": 1}})["escenas"][0]["fondo"], {"tipo": "foto", "intensidad": 1, "medio": "m1"})
        for malo in ("ciudad", {}, {"tipo": "playa"}, {"tipo": []}, {"tipo": "liso", "intensidad": 2}, {"tipo": "liso", "intensidad": True}, {"tipo": "liso", "medio": "m1"}, {"tipo": "foto"}, {"tipo": "foto", "medio": "m2"},
                     {"tipo": "foto", "medio": "m9"}, {"tipo": "liso", "color": "x"}):
            with self.subTest(malo), self.assertRaises(VSError):
                self.motion(fondo=malo or {"intensidad": 1})  # vacío cuenta como no puesto
            with self.subTest(malo), self.assertRaises(VSError):
                self.motion({**FRASE, "fondo": malo})

    def test_efectos_transiciones_y_escenas(self):
        m = self.motion({**FRASE, "efectos": ["glitch", "vhs", "cine"]}, {**FRASE, "transicion": "persiana"}, *NUEVAS)
        self.assertEqual(len(m["escenas"]), 7)
        malas = [{**FRASE, "efectos": x} for x in ("glitch", ["nada"], ["vhs", "vhs"], ["vhs", "cine", "foco", "humo"], [[]])] + [
            {**FRASE, "transicion": "salto"}, {**NUEVAS[0], "items": ["uno"]}, {**NUEVAS[1], "etiquetas": ["una"]}, {**NUEVAS[3], "desde": 2}, {**NUEVAS[3], "desde": 10, "dur": 3},
            {**NUEVAS[4], "datos": [{"nombre": "a", "valor": 1}]}, {**NUEVAS[4], "datos": [{"nombre": "a", "valor": -1}, {"nombre": "b", "valor": 1}]}, {**NUEVAS[4], "datos": [{"nombre": "a"}, {"nombre": "b", "valor": 1}]}]
        for e in malas:
            with self.subTest(e), self.assertRaises(VSError):
                self.motion(e)

    def test_catalogo(self):
        i = control.info()
        for k, n in (("fondos", 15), ("efectos", 13), ("transiciones", 12)):
            self.assertEqual(len(i[k]), n)
            self.assertTrue(all(set(x) == {"id", "nombre", "descripcion"} and all(x.values()) for x in i[k]))
        self.assertEqual(i["catalogo"]["grafico"]["campos"]["datos"], {"regla": ["datos", 2, 6], "obligatorio": True})
        js = {f: (motion.ASSETS / f).read_text(encoding="utf-8") for f in motion.SCRIPTS}
        for lista, f in ((looks.BACKGROUNDS, "fondos.js"), (looks.FX, "efectos.js"), (motion.SCENES, "motor.js")):  # todo lo que se ofrece está dibujado
            for k in lista:
                if lista is not motion.SCENES or k not in motion.SCENES3D and k not in motion.SCENES_ED:
                    self.assertRegex(js[f], rf"\n  {k}\(")
        for f in motion.SCRIPTS:
            self.assertIn(f'src="{f}"', (motion.ASSETS / "index.html").read_text(encoding="utf-8"))

    def test_sonido(self):
        m = self.motion(capas=[{"id": "c1", "tipo": "audio", "sonido": "golpe", "ini": 0, "fin": 1}, {"id": "c2", "tipo": "video", "medio": "m2", "ini": 0, "fin": 1, "efectos_audio": ["eco"], "entra": 0.5}], musica={"estilo": "epica"})
        self.assertNotIn("medio", m["capas"][0])
        self.assertEqual((m["musica"]["estilo"], m["musica"]["bpm"], self.motion()["musica"]["estilo"]), ("epica", 100, "ritmo"))
        A = {"id": "c1", "tipo": "audio", "ini": 0, "fin": 1}
        for mala in (A, {**A, "sonido": "nada"}, {**A, "sonido": "golpe", "medio": "m3"}, {**A, "medio": "m3", "velocidad": 3}, {**A, "tipo": "video", "medio": "m2", "efectos_audio": ["lento"]}, {**A, "tipo": "video", "medio": "m2", "velocidad": 9},
                     {**A, "tipo": "imagen", "medio": "m1", "sonido": "golpe"}):
            with self.subTest(mala), self.assertRaises(VSError):
                self.motion(capas=[mala])
        with self.assertRaises(VSError):
            self.motion(musica={"estilo": "polca"})
        i = control.info()
        self.assertTrue(all(x["archivo"].startswith(f"sonido-{x['id']}-") for x in i["sonidos"]))
        self.assertTrue({"id", "nombre", "descripcion"} <= set(i["musicas"][0]) and {"id", "nombre", "descripcion"} <= set(i["efectos_audio"][0]))
        base, otra = (motion.tune(self.motion(musica={"estilo": e, "bpm": 120})) for e in ("ritmo", "noche"))
        self.assertNotEqual(base, otra)
        k = lambda e: fingerprint(motion.frame_key(self.motion(musica={"estilo": e, "bpm": 120}), {}, 0, 2))  # noqa: E731
        self.assertEqual(k("ritmo"), k("noche"))  # cambiar la música no obliga a dibujar otra vez

    def test_pistas(self):
        t = motion.tracks({"motion": self.motion({**FRASE, "efectos": ["vhs"]}, {**FRASE, "transicion": "persiana"}, {**FRASE, "transicion": "giro"}, *NUEVAS)})
        n = {x["nombre"]: x for x in t["efectos"]}
        self.assertEqual((n["cinta vhs"]["ini"], n["cinta vhs"]["fin"]), (0, 2))
        self.assertEqual((n["transición persiana"]["ini"], n["transición giro"]["ini"]), (2, 3.78))
        self.assertTrue(all(0 <= x["ini"] < x["fin"] for x in t["efectos"]), t["efectos"])

    def test_cache(self):
        def claves(*escenas, **mas):
            m = self.motion(*escenas, **mas)
            g = motion.page(m, (720, 1280), [], self.p, self.dir)[1]["guion"]
            return [fingerprint(motion.frame_key(m, g, a, a + 2)) for a in (0, 6)]
        E = [FRASE] * 5
        base = claves(*E)
        self.assertTrue(all(a != b for a, b in zip(base, claves(*E, fondo={"tipo": "ciudad"}))))
        una = claves({**FRASE, "fondo": {"tipo": "ciudad"}}, *E[1:])
        self.assertNotEqual(base[0], una[0])
        self.assertEqual(base[1], una[1])  # el fondo de la primera no obliga a repetir la cuarta
        self.assertEqual(base, claves(*E, musica={"bpm": 90}))  # el ritmo solo importa si algo late con él
        P = [{**FRASE, "efectos": ["pulso"]}, *E[1:]]
        self.assertNotEqual(claves(*P)[0], claves(*P, musica={"bpm": 90})[0])
        F = [{**FRASE, "fondo": {"tipo": "foto", "medio": "m1"}}, *E[1:]]
        antes, f = claves(*F), self.dir / "foto.png"
        f.write_bytes(b"otra foto")
        self.p.data["medios"]["m1"] |= {"sha256": sha256(f), "bytes": f.stat().st_size, "mtime": f.stat().st_mtime_ns}
        self.assertNotEqual(antes[0], claves(*F)[0])


class Pasos(Falso):
    def pasos(self):
        return [json.loads(x) for x in (self.p.root / "vivo" / "ia.jsonl").read_text(encoding="utf-8").splitlines()]

    def test_borrador(self):
        draft.start(self.p, "v001")
        draft.settings(self.p, {"fondo": {"tipo": "foto", "medio": "m1"}}, "efectos")
        draft.settings(self.p, {"fondo": {"intensidad": 0.9}}, "efectos")
        self.assertEqual(draft.summary(self.p)["fondo"], {"tipo": "foto", "intensidad": 0.9, "medio": "m1"})
        self.assertEqual(draft.settings(self.p, {"fondo": {"tipo": "lluvia"}})["fondo"], {"tipo": "lluvia", "intensidad": 0.9})
        draft.edit(self.p, 1, {"fondo": {"tipo": "papel"}, "efectos": ["vhs"], "transicion": "giro", "dur": 3, "locucion": "hola"}, "montaje")
        draft.edit(self.p, 1, {"fondo": None})
        draft.settings(self.p, {"fondo": None})
        self.assertIsNone(draft.summary(self.p)["fondo"])
        for f in (lambda: draft.edit(self.p, 1, {"fondo": {"tipo": "x"}}), lambda: draft.edit(self.p, 1, {"efectos": ["x"]}), lambda: draft.settings(self.p, {"fondo": {"tipo": "foto", "medio": "m3"}})):
            with self.assertRaises(VSError):
                f()
        cid = draft.add_layer(self.p, {"tipo": "imagen", "medio": "m1", "ini": 0, "fin": 2}, "buscador")["capa"]
        draft.commit(self.p)
        ps = self.pasos()
        self.assertEqual([x["panel"] for x in ps if x["agente"] == "montaje"], ["fondos", "efectos", "efectos", "tiempo", "voces"])
        busca = next(x for x in ps if x["agente"] == "buscador")
        self.assertEqual((busca["panel"], busca["medio"], busca["capa"]), ("medios", "m1", cid))
        self.assertEqual(ps[-1]["panel"], "exportar")
        self.assertTrue(all(x["panel"] in draft.PANELS for x in ps))

    def test_consultas_con_cursor(self):
        usa = mcp_server.call
        for n, a in (("perfil_de_estilo", {}), ("listar_voces", {}), ("tipos_de_escena", {}), ("ver_proyecto", {}), ("ver_plan", {"plan": "v001"}), ("progreso", {})):
            usa(n, {"proyecto": "demo", "agente": "buscador", **a})
        usa("listar_voces", {})  # sin proyecto también vale: no deja paso
        with mock.patch.object(mcp_server, "cli", return_value={"imagenes": [], "paginas": 1}) as c:
            usa("buscar_imagenes", {"proyecto": "demo", "texto": "city night", "agente": "buscador"})
        self.assertEqual(c.call_args[0][1:], ("search-images", "city night", "--page", 1))
        with mock.patch.object(mcp_server, "cli", return_value={"medio": "m1", "titulo": "Noche"}):
            usa("usar_imagen", {"proyecto": "demo", "id": "x", "agente": "buscador"})
        with mock.patch.object(mcp_server, "cli", return_value={"fotos": [], "bloqueado": True}):
            self.assertTrue(usa("mirar_canal", {"proyecto": "demo", "url": "https://x.com/a"})["bloqueado"])
        ps = self.pasos()
        self.assertEqual([x["panel"] for x in ps], ["estilo", "voces", "escenas", "archivos", "escenas", "exportar", "medios", "medios", "estilo"])
        self.assertEqual((ps[6]["valor"], ps[7]["medio"], ps[8]["agente"]), ("city night", "m1", "director"))
        with self.assertRaises(VSError):
            usa("ver_proyecto", {"proyecto": "../demo", "agente": "buscador"})

    def test_agentes(self):
        d = json.loads((mcp_server.HERE.parent / "assets" / "ia" / "agentes.json").read_text(encoding="utf-8"))
        self.assertEqual(set(d), set(draft.AGENTS) - {"director", "persona"})
        for k, a in d.items():
            self.assertFalse({t.removeprefix("mcp__estudio__") for t in a["tools"]} - set(mcp_server.TOOLS), k)
            self.assertIn(f'agente="{k}"', a["prompt"])
        for n, (_, spec) in mcp_server.TOOLS.items():  # todo lo que toca un proyecto deja ver quién lo hace
            if "proyecto" in spec["inputSchema"]["properties"]:
                self.assertIn("agente", spec["inputSchema"]["properties"], n)
                self.assertNotIn("agente", spec["inputSchema"]["required"], n)


ID = "81fff0fb-f37f-455e-810b-dadd78962ef1"
FICHA = {"id": ID, "title": "K\u00c3\u00b6ln <b>de\nnoche", "creator": "Alguien", "license": "by", "license_version": "2.0", "url": "https://live.staticflickr.com/1/2_b.jpg", "width": 1024, "height": 686,
         "foreign_landing_url": "https://www.flickr.com/photos/1/2", "mature": False}


class Biblioteca(Falso):
    def test_buscar_y_traer(self):
        ff("-f", "lavfi", "-i", "color=0xE02020:s=640x480", "-frames:v", 1, self.dir / "orig.jpg")
        jpg, vistos = (self.dir / "orig.jpg").read_bytes(), []
        malas = [{**FICHA, "id": "../../x"}, {**FICHA, "id": ID[:-1] + "2", "license": "by-nc"}, {**FICHA, "id": ID[:-1] + "3", "mature": True}, {**FICHA, "id": ID[:-1] + "4", "unstable__sensitivity": ["x"]}]

        def falso(url, limit, timeout=30):
            vistos.append(url)
            return json.dumps({"results": [FICHA, *malas], "result_count": 5, "page_count": 1}).encode() if "?" in url else json.dumps(FICHA).encode() if url.endswith(f"{ID}/") else jpg
        with mock.patch.object(library, "get", falso):
            r = library.search(self.p, "  ciudad   de noche ")
            self.assertEqual([x["id"] for x in r["imagenes"]], [ID])
            x = r["imagenes"][0]
            self.assertEqual((x["titulo"], x["licencia"], x["mini"], x["hay_que_citar"]), ("Köln b de noche", "CC BY 2.0", f"medios/busqueda/{ID}.jpg", True))
            self.assertIn("Alguien", x["cita"])
            self.assertTrue((self.p.root / x["mini"]).is_file())
            self.assertIn("q=ciudad+de+noche&license_type=commercial%2Cmodification&mature=false", vistos[0])
            self.assertFalse(any("demo" in u.lower() for u in vistos))  # nada del proyecto sale de aquí
            m = library.add(self.p, ID)
        self.assertEqual((m["medio"], m["ancho"], m["origen"]), ("m4", 640, "https://www.flickr.com/photos/1/2"))
        v = control.view(Project(self.p.root))["medios"][3]
        self.assertEqual((v["licencia"], v["hay_que_citar"], v["clase"]), ("CC BY 2.0", True, "imagen"))
        usa = lambda **k: library.credits(self.p, {"motion": {"escenas": [FRASE], **k}})  # noqa: E731
        self.assertEqual((usa(), len(usa(capas=[{"medio": "m4"}, {"medio": "m1"}, {"tipo": "texto"}])), len(usa(fondo={"tipo": "foto", "medio": "m4"}))), ([], 1, 1))
        with mock.patch.object(library, "get", lambda *a: json.dumps({**FICHA, "license": "by-nc-nd"}).encode()), self.assertRaisesRegex(VSError, "licencia"):
            library.add(self.p, ID)
        with mock.patch.object(library, "get", lambda u, *a: json.dumps(FICHA).encode() if u.endswith(f"{ID}/") else b"<html>"), self.assertRaisesRegex(VSError, "no es JPG"):
            library.add(self.p, ID)
        for malo in ("../x", "", f"{ID}/../.."):
            with self.assertRaises(VSError):
                library.add(self.p, malo)

    def test_red(self):
        for host in ("localhost", "127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "::1", "0.0.0.0", "::ffff:127.0.0.1"):
            with self.subTest(host), self.assertRaisesRegex(VSError, "no permitida"):
                library.public_address(host, 443)
        with mock.patch.object(socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443)), (2, 1, 6, "", ("10.0.0.1", 443))]), self.assertRaises(VSError):
            library.public_address("mezcla.example", 443)  # basta una dirección interna para no fiarse
        for u in ("http://api.openverse.org/x", "file:///c:/x", "ftp://a.b/c", "https://u:p@a.b/c", "https://a.b:8443/c", "https:///x"):
            with self.subTest(u), self.assertRaises(VSError):
                library.get(u, 10)
        with self.assertRaises(VSError):
            library.Redirect().redirect_request(None, None, 302, "", {}, "http://127.0.0.1/x")
        abre = mock.Mock()
        with mock.patch.object(library, "opener", return_value=abre):
            for e, t in ((urllib.error.HTTPError("u", 429, "", {}, None), "esperar"), (urllib.error.HTTPError("u", 404, "", {}, None), "disponible"), (urllib.error.URLError("x"), "conexión"), (TimeoutError(), "tarda")):
                abre.open.side_effect = e
                with self.subTest(t), self.assertRaisesRegex(VSError, t):
                    library.get("https://api.openverse.org/x", 10)
            r = mock.MagicMock()
            r.__enter__.return_value = r
            r.headers, r.read.return_value, abre.open.side_effect, abre.open.return_value = {}, b"x" * 11, None, r
            with self.assertRaisesRegex(VSError, "pesa más"):
                library.get("https://api.openverse.org/x", 10)
            self.assertEqual({k.lower() for k in abre.open.call_args[0][0].headers}, {"user-agent", "accept"})


class Canal(unittest.TestCase):
    BIEN = {"url": "https://www.tiktok.com/@a", "titulo": "a", "texto": "vídeos", "tapa": "", "cubre": 0, "imgs": 12, "alto": 4000}

    def test_direcciones(self):
        for u in ("https://www.tiktok.com/@quantum.os", "https://youtube.com/@x", "https://m.youtube.com/c/x", "https://x.com/a", "https://instagram.com/a/"):
            self.assertTrue(channel.allowed(u), u)
        for u in ("http://youtube.com/@x", "https://youtube.com.malo.com/", "https://notyoutube.com/", "https://youtube.com@malo.com/", "https://youtube.com:8080/", "file:///c:/x", "javascript:alert(1)", "", "https://localhost/", None, "https://[mal"):
            self.assertFalse(channel.allowed(u), u)

    def test_avisos(self):
        self.assertIsNone(channel.blocked(self.BIEN))
        for cambia, dice in (({"url": "https://consent.youtube.com/m"}, "cookies"), ({"cubre": 6, "tapa": "Usamos cookies", "imgs": 2}, "cookies"), ({"cubre": 9, "tapa": "Drag the slider to fit the puzzle"}, "robot"),
                             ({"url": "https://www.instagram.com/accounts/login/"}, "sesión"), ({"cubre": 5, "tapa": "Inicia sesión para seguir"}, "sesión"), ({"imgs": 0, "texto": "Log in"}, "sesión"),
                             ({"imgs": 0, "texto": ""}, "enseñar nada"), ({"url": "https://otra.example/"}, "otro sitio")):
            with self.subTest(cambia):
                self.assertIn(dice, channel.blocked({**self.BIEN, **cambia}))


class Real(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="vs777 efectos ñ ")
        cls.d = Path(cls.tmp.name)
        cls.root = cls.d / "proyecto"
        ff("-f", "lavfi", "-i", "color=0xE02020:s=900x1600", "-frames:v", 1, cls.d / "roja.png")
        assert vs("init", cls.root)["ok"] and vs("import", cls.root, cls.d / "roja.png")["ok"]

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

    def test_1_todo_se_dibuja(self):
        """Un fotograma de cada fondo, efecto, transición y escena: ninguno falla ni sale negro, y los fondos son distintos."""
        p = Project(self.root)
        es, ts, a = [], [], 0
        for f in looks.BACKGROUNDS:
            es.append({"tipo": "lienzo", "dur": 1, "transicion": "disolver", "fondo": {"tipo": f, **({"medio": "m1"} if f == "foto" else {})}})
        es += [{**FRASE, "transicion": t, "efectos": [f], "fondo": {"tipo": "papel" if i % 2 else "aurora"}} for i, (f, t) in enumerate(zip(looks.FX, [*looks.TRANSITIONS, *looks.TRANSITIONS]))]
        es += NUEVAS + [{**e, "fondo": {"tipo": "papel"}} for e in NUEVAS]
        for i, e in enumerate(es):
            ts += [a + 0.8] if i < len(looks.BACKGROUNDS) else [a - 0.05, a + 0.1, a + e["dur"] - 0.6]
            a += e["dur"]
        d = plan.validate({"preset": "vertical720p30", "motion": {"musica": {"arranca": 0}, "escenas": es + [{"tipo": "lienzo", "dur": 1}]}}, p)
        outs = [self.d / f"f{i}.jpg" for i in range(len(ts))]
        with render.heavy_lock(wait=100):
            motion.stills(d, p, ts, outs, p.root / "cache", short=180)
        self.assertEqual(len({sha256(f) for f in outs[:len(looks.BACKGROUNDS)]}), len(looks.BACKGROUNDS))
        for f, n in zip(outs, range(len(outs))):
            self.assertGreater(f.stat().st_size, 1500, n)
        papel, foto = outs[list(looks.BACKGROUNDS).index("papel")], outs[list(looks.BACKGROUNDS).index("foto")]
        self.assertGreater(sum(pixel(papel, 0, 0.5, 0.5)), 600)
        r, g, b = pixel(foto, 0, 0.5, 0.5)
        self.assertGreater(r, 2 * max(g, b))

    def test_2_reproducir_al_momento(self):
        p = self.root
        self.good("draft", p, "start")
        b = p / "borrador.json"
        d = json.loads(b.read_text(encoding="utf-8"))
        d["plan"]["motion"] |= {"musica": {"bpm": 120, "arranca": 0}, "escenas": [{**FRASE, "dur": 4, "fondo": {"tipo": "foto", "medio": "m1", "intensidad": 1}}, {**NUEVAS[0]}, {"tipo": "lienzo", "dur": 2}]}
        b.write_text(json.dumps(d), encoding="utf-8")
        una = self.good("quick", p, "--plan", "borrador", "--start", 0, "--duration", 4)
        print("\nRÁPIDA primera", una)
        f = p / una["archivo"]
        self.assertEqual((una["desde"], una["duracion"], una["plan"], una["cambio"]), (0, 4, "borrador", d["cambio"]))
        self.assertRegex(una["archivo"], r"^vivo/rapida-[0-9a-f]{20}\.mp4$")
        self.assertFalse((p / "estado.json").exists())  # la aplicación no cree que se está exportando
        self.assertEqual(render.verify(f, (288, 512), 15, 60)["fotogramas"], 60)
        r, g, _ = pixel(f, 2, 0.1, 0.1)
        self.assertGreater(r, 2 * g)
        if una["musica"]:
            self.assertGreater(volumen(f, 0.5, 3.5), -40)
        dos = self.good("quick", p, "--plan", "borrador", "--start", 0, "--duration", 4)
        print("RÁPIDA repetida", dos["segundos"])
        self.assertEqual(dos["archivo"], una["archivo"])
        self.assertLess(dos["segundos"], 2)
        movs = lambda: {x.name for x in (p / "cache").glob("q*.mov")}  # noqa: E731
        antes = movs()
        self.assertEqual(len(antes), 4)
        a = self.good("quick", p, "--plan", "borrador", "--start", 1.2, "--duration", 2.4)  # otro trozo de lo ya dibujado
        print("RÁPIDA otro trozo", a["segundos"], a["musica"])
        self.assertEqual((a["desde"], a["duracion"], movs()), (1.2, 2.4, antes))
        self.assertEqual(render.verify(p / a["archivo"], (288, 512), 15, 36)["fotogramas"], 36)
        fin = self.good("quick", p, "--plan", "borrador", "--start", 8.5, "--duration", 30)
        self.assertEqual((fin["desde"], fin["duracion"]), (8.467, 1.533))
        d["plan"]["motion"]["escenas"][0]["texto"] = "Otra"
        d["cambio"] = "app1"
        b.write_text(json.dumps(d), encoding="utf-8")
        otra = self.good("quick", p, "--plan", "borrador", "--start", 0, "--duration", 4)
        self.assertNotEqual(otra["archivo"], una["archivo"])
        self.assertEqual(otra["cambio"], "app1")
        self.assertTrue(f.exists())
        for x in ("0.5", "61"):
            self.assertFalse(vs("quick", p, "--plan", "borrador", "--duration", x)["ok"])
        for i in range(9):
            (p / "vivo" / f"rapida-{i}.mp4").write_bytes(b"x")
            os.utime(p / "vivo" / f"rapida-{i}.mp4", (1000 + i, 1000 + i))
        with open(p / "vivo" / "rapida-0.mp4", "rb"):  # abierto por la aplicación: no se puede borrar y no pasa nada
            quick.tidy(p / "vivo")
        self.assertLessEqual(len(list((p / "vivo").glob("rapida-*.mp4"))), quick.KEEP + 1)
        self.assertTrue((p / otra["archivo"]).exists())

    def test_3_creditos_al_exportar(self):
        p = self.root
        pr = json.loads((p / "proyecto.json").read_text(encoding="utf-8"))
        pr["medios"]["m1"] |= {"cita": "«Roja», de Alguien. Licencia CC BY 4.0.", "licencia": "CC BY 4.0", "hay_que_citar": True}
        (p / "proyecto.json").write_text(json.dumps(pr), encoding="utf-8")
        j, to = self.d / "g.json", self.d / "destino"
        to.mkdir()
        j.write_text(json.dumps({"preset": "vertical720p30", "motion": {"musica": {"arranca": 0}, "fondo": {"tipo": "foto", "medio": "m1"}, "escenas": [{**FRASE, "dur": 1.5}, {**FRASE, "dur": 1.5, "transicion": "cortina", "efectos": ["aberracion"]}]}}), encoding="utf-8")
        v = self.good("plan", p, j)["plan"]
        self.good("preview", p, "--plan", v, "--duration", 5)
        self.good("approve", p, "--plan", v)
        e = self.good("export", p, "--plan", v, "--name", "Con foto", "--to", to)
        self.assertEqual(e["creditos"], "Con foto.creditos.txt")
        self.assertIn("«Roja», de Alguien", (to / "Con foto.creditos.txt").read_text(encoding="utf-8"))

    def test_3b_sonidos_a_mitad(self):
        """Un tono al doble de velocidad y lluvia de la biblioteca, empezando a reproducir a mitad del tono."""
        ff("-f", "lavfi", "-i", "sine=f=300:d=4,volume=6dB", self.d / "tono.wav")
        mid = next(k for k, m in self.good("import", self.root, self.d / "tono.wav").items() if k != "ok")
        capas = [{"id": "c1", "tipo": "audio", "medio": mid, "ini": 1, "fin": 6, "velocidad": 2, "efectos_audio": ["brillante"]}, {"id": "c2", "tipo": "audio", "sonido": "lluvia", "ini": 4, "fin": 9, "entra": 0.2}]
        p, j = Project(self.root), self.d / "sonido.json"
        j.write_text(json.dumps({"preset": "vertical720p30", "motion": {"musica": {"volumen": 0}, "capas": capas, "escenas": [{"tipo": "lienzo", "dur": 10}]}}), encoding="utf-8")
        v = self.good("plan", self.root, j)["plan"]
        r = self.good("quick", self.root, "--plan", v, "--start", 2, "--duration", 4)
        vols = [volumen(self.root / r["archivo"], *x) for x in ((0.1, 0.8), (1.2, 1.8), (2.4, 3.8))]
        print("\nSONIDO A MITAD dB", vols, r["pasos"])
        self.assertTrue(vols[0] > -30 and vols[1] < -60 and vols[2] > -55, vols)  # el tono dura 2 s: a velocidad 2 gasta el doble
        m = plan.validate(json.loads(j.read_text(encoding="utf-8")), p)["motion"]
        s = quick.heard(m, p, [], 2, 6)[1]
        self.assertEqual((s[0]["ini"], s[0]["desde"], s[0]["dur"], s[1]["ini"]), (0, 2, 1, 2))
        self.assertEqual(library.credits(p, {"motion": m}), [])
        self.assertIn("Lluvia", [x["nombre"] for x in motion.tracks({"motion": m})["capas"]])

    def test_4_mirar_una_pagina(self):
        """El navegador de verdad, contra una página de este equipo."""
        img = (self.d / "roja.png").read_bytes()
        paginas = {"/bien": "<title>Canal</title>" + "<img src=/i.png width=200 height=300>" * 30, "/robot": "<title>x</title><div role=dialog style='position:fixed;inset:0;background:#fff'>Verify you are human: drag the slider</div>" + "<img src=/i.png width=200>" * 9,
                   "/entra": "<title>x</title><p>Log in to continue</p>"}

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                d = img if self.path == "/i.png" else paginas.get(self.path, "").encode()
                self.send_response(200)
                self.send_header("Content-Type", "image/png" if self.path == "/i.png" else "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(d)))
                self.end_headers()
                self.wfile.write(d)

            def log_message(self, *a):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        p, base = Project(self.root), f"http://127.0.0.1:{srv.server_port}"
        try:
            with mock.patch.object(channel, "allowed", lambda u: True):
                r = channel.look(p, base + "/bien")
                self.assertEqual((r["bloqueado"], r["titulo"], len(r["fotos"]) > 1), (False, "Canal", True))
                self.assertGreater(pixel(p.root / r["fotos"][0], 0, 0.1, 0.05)[0], 200)
                for x, dice in (("/robot", "robot"), ("/entra", "sesión")):
                    r = channel.look(p, base + x)
                    self.assertTrue(r["bloqueado"] and dice in r["motivo"] and r["que_hacer"], r)
                self.assertEqual(list((p.root / "vivo").glob("canal*.jpg")), [])
        finally:
            srv.shutdown()
            srv.server_close()
        self.assertIn("Solo se pueden mirar", vs("look-channel", self.root, "https://example.com/")["error"])


if __name__ == "__main__":
    unittest.main()
