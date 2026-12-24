"""Imágenes de licencia libre con la API pública de Openverse. Solo se envía el texto buscado; nada de la persona ni del proyecto."""
import http.client
import ipaddress
import json
import re
import socket
import ssl
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import VERSION, VSError, media
from .project import slug

API = "https://api.openverse.org/v1/images/"
AGENT = f"VideoStudio777/{VERSION}"
LICENSES = {"by": True, "by-sa": True, "cc0": False, "pdm": False}  # permiten uso comercial y cambios: si piden citar al autor
MAX = 40 * 2**20
UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
OFFLINE = "No hay conexión con Openverse. Comprueba tu internet y repite."


def public_address(host, port):
    """Direcciones de un servidor, solo si todas son de internet: nunca de este equipo ni de su red."""
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        raise VSError(f"No se encuentra {host}. Comprueba tu internet y repite.") from None
    if not found or not all(ipaddress.ip_address(x[4][0].split("%")[0]).is_global for x in found):
        raise VSError(f"Dirección no permitida: {host}")
    return [x[4][0] for x in found]


class Safe(http.client.HTTPSConnection):
    """Se conecta a la misma dirección que se ha comprobado."""

    def connect(self):
        last = None
        for ip in public_address(self.host, self.port):
            try:
                sock = socket.create_connection((ip, self.port), self.timeout)
                break
            except OSError as e:
                last = e
        else:
            raise last
        self.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=self.host)


class Https(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(Safe, req)


class Redirect(urllib.request.HTTPRedirectHandler):
    max_redirections = 4

    def redirect_request(self, req, fp, code, msg, headers, url):
        if not url.startswith("https://"):
            raise VSError("La imagen redirige a una dirección que no es segura.")
        return super().redirect_request(req, fp, code, msg, headers, url)


def opener():
    o = urllib.request.OpenerDirector()  # sin los demás manejadores: ni file://, ni ftp://, ni http://
    for h in (Https(), Redirect(), urllib.request.HTTPDefaultErrorHandler(), urllib.request.HTTPErrorProcessor()):
        o.add_handler(h)
    return o


def get(url, limit, timeout=30):
    p = urllib.parse.urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.port not in (None, 443):
        raise VSError("Dirección no permitida: solo https.")
    try:
        with opener().open(urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/json, image/*"}), timeout=timeout) as r:
            if int(r.headers.get("Content-Length") or 0) > limit:
                raise VSError(f"El archivo pesa más de {limit // 2**20} MB.")
            data = r.read(limit + 1)
    except urllib.error.HTTPError as e:
        raise VSError({429: "Openverse pide esperar: se han hecho demasiadas búsquedas seguidas. Prueba en un rato.", 404: "Esa imagen ya no está disponible. Elige otra.",
                       403: "La página donde está la imagen no deja descargarla. Elige otra."}.get(e.code, f"El servidor ha respondido con un error {e.code}. Repite o elige otra.")) from None
    except TimeoutError:
        raise VSError("La descarga tarda demasiado. Repite o elige otra.") from None
    except (urllib.error.URLError, OSError, http.client.HTTPException):
        raise VSError(OFFLINE) from None
    if len(data) > limit:
        raise VSError(f"El archivo pesa más de {limit // 2**20} MB.")
    return data


def ask(url):
    try:
        d = json.loads(get(url, 4 * 2**20))
    except ValueError:
        raise VSError("Openverse ha respondido algo que no se entiende. Repite.") from None
    if not isinstance(d, dict):
        raise VSError("Openverse ha respondido algo que no se entiende. Repite.")
    return d


def text(v, other):
    """Los títulos vienen de otras páginas: una línea, corta y con las tildes en su sitio."""
    s = str(v or "")
    try:
        s = s.encode("latin-1").decode("utf-8")
    except UnicodeError:
        pass
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f<>]", " ", s)).strip()[:120] or other


def card(x):
    kind = x["license"]
    name = {"cc0": "CC0", "pdm": "Dominio público"}.get(kind) or f"CC {kind.upper()} {x.get('license_version') or ''}".strip()
    title, author, home = text(x.get("title"), "Sin título"), text(x.get("creator"), "autor desconocido"), str(x.get("foreign_landing_url") or "")
    home = home if re.fullmatch(r"https?://[^\s<>\"]{4,400}", home) else ""
    must = LICENSES[kind]
    terms = f" (https://creativecommons.org/licenses/{kind}/{x.get('license_version') or '4.0'}/)" if must else ""
    return {"id": x["id"], "titulo": title, "autor": author, "licencia": name, "ancho": x.get("width") or 0, "alto": x.get("height") or 0,
            "cita": f"«{title}», de {author}. Licencia {name}{terms}. {home}".strip(),
            "hay_que_citar": must, "origen": home}


def usable(x):
    return (isinstance(x, dict) and re.fullmatch(UUID, str(x.get("id"))) and x.get("license") in LICENSES and not x.get("mature") and not x.get("unstable__sensitivity"))


def search(p, words, page=1):
    words = re.sub(r"\s+", " ", str(words)).strip()
    if not 2 <= len(words) <= 120:
        raise VSError("Escribe qué imagen buscas, entre 2 y 120 letras.")
    if not 1 <= page <= 12:
        raise VSError("Página entre 1 y 12.")
    d = ask(API + "?" + urllib.parse.urlencode({"q": words, "license_type": "commercial,modification", "mature": "false", "page_size": 20, "page": page}))
    found = [x for x in d.get("results", []) if usable(x)][:20]
    folder = p.root / "medios" / "busqueda"
    folder.mkdir(parents=True, exist_ok=True)

    def mini(x):
        f = folder / f"{x['id']}.jpg"
        if not f.is_file():
            try:
                data = get(f"{API}{x['id']}/thumb/", 3 * 2**20, 20)
                if data[:3] != b"\xff\xd8\xff" and data[:4] != b"\x89PNG" and data[8:12] != b"WEBP":
                    return ""
                f.write_bytes(data)
            except VSError:
                return ""
        return f.relative_to(p.root).as_posix()

    with ThreadPoolExecutor(6) as pool:
        minis = list(pool.map(mini, found))
    old = sorted(folder.glob("*.jpg"), key=lambda f: f.stat().st_mtime, reverse=True)[200:]
    for f in old:
        f.unlink(missing_ok=True)
    return {"imagenes": [{**card(x), "mini": m} for x, m in zip(found, minis) if m], "total": d.get("result_count", 0), "pagina": page, "paginas": min(12, d.get("page_count") or 1)}


def add(p, image):
    """Baja el original, lo importa y apunta de quién es."""
    if not re.fullmatch(UUID, str(image)):
        raise VSError("Ese id no es de una imagen de la búsqueda.")
    x = ask(f"{API}{image}/")
    if not usable(x) or x["id"] != image:
        raise VSError("Esa imagen no se puede usar: su licencia no permite cambios o uso comercial.")
    c = card(x)
    data = get(str(x.get("url")), MAX, 60)
    ext = ".jpg" if data[:3] == b"\xff\xd8\xff" else ".png" if data[:8] == b"\x89PNG\r\n\x1a\n" else ".webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else None
    if not ext:
        raise VSError("El original no es JPG, PNG ni WebP. Elige otra.")
    with tempfile.TemporaryDirectory(prefix="vs777-img-") as tmp:
        f = Path(tmp) / (slug(c["titulo"], "imagen")[:60] + ext)
        f.write_bytes(data)
        mid, m = p.import_media(f)
    m.update({k: c[k] for k in ("cita", "licencia", "origen", "hay_que_citar")})
    p.save()
    return {"medio": mid, "archivo": Path(m["ruta"]).name, "ancho": m["ancho"], "alto": m["alto"], **{k: c[k] for k in ("titulo", "autor", "cita", "licencia", "origen", "hay_que_citar")}}


def credits(p, plan):
    """Citas obligatorias de los medios que usa un plan."""
    m = plan.get("motion", {})
    used = [c.get("medio") for c in m.get("capas", [])] + [b.get("medio") for b in [m.get("fondo"), *(e.get("fondo") for e in m.get("escenas", []))] if b]
    return [p.data["medios"][mid]["cita"] for mid in dict.fromkeys(used) if mid and p.data["medios"].get(mid, {}).get("hay_que_citar")]
