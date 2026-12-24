"""Voces y motores opcionales: cada archivo tiene su dirección oficial, su tamaño y su huella SHA-256 apuntados."""
import hashlib
import json
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from . import HOME, VSError
from .project import write_json

CATALOG = Path(__file__).resolve().parents[2] / "assets" / "recursos.json"


def catalog():
    c = json.loads(CATALOG.read_text(encoding="utf-8"))
    for v in c.values():  # los motores llevan una lista de archivos por sistema; las voces son iguales en todos
        linux = v.pop("linux", None)
        if linux and sys.platform.startswith("linux"):
            v["archivos"] = linux
    return c


def home():
    if not HOME:
        raise VSError("Falta la carpeta de la aplicación. Créala con scripts/build_app.py.")
    return HOME


def mark(rid):
    return home() / "motor" / "instalado" / f"{rid}.json"


def installed(rid):
    return bool(HOME) and mark(rid).is_file()


def listing():
    return [{"id": k, "titulo": v["titulo"], "tipo": v["tipo"], "licencia": v["licencia"], "cita": v.get("cita", ""), "origen": v["archivos"][0]["url"].split("/")[2].replace("files.pythonhosted.org", "pypi.org"), "hablantes": list(v.get("hablantes", {})),
             "mb": round(sum(a["bytes"] for a in v["archivos"]) / 1e6), "instalado": installed(k)} for k, v in catalog().items()]


def fetch(item, dst, tell):
    """Descarga a un archivo temporal y solo lo acepta si coinciden tamaño y huella."""
    if not item["url"].startswith("https://"):
        raise VSError("Solo se descarga por HTTPS.")
    h, got = hashlib.sha256(), 0
    req = urllib.request.Request(item["url"], headers={"User-Agent": "video-studio-777"})
    with urllib.request.urlopen(req, timeout=60) as r, open(dst, "wb") as f:
        while data := r.read(1 << 18):
            got += len(data)
            if got > item["bytes"]:
                raise VSError(f"{item['nombre']}: es más grande de lo esperado. Descarga rechazada.")
            h.update(data)
            f.write(data)
            tell(len(data))
    if got != item["bytes"] or h.hexdigest() != item["sha256"]:
        raise VSError(f"{item['nombre']}: no coincide con la huella esperada. Descarga rechazada.")


def unzip(src, dst):
    root = dst.resolve()
    if src.name.endswith(".tar.gz"):
        with tarfile.open(src) as t:
            t.extractall(root, filter="data")  # rechaza rutas y enlaces que se salgan
        return
    with zipfile.ZipFile(src) as z:
        for n in z.namelist():
            if not (root / n).resolve().is_relative_to(root):
                raise VSError("El paquete contiene rutas no permitidas.")
        z.extractall(root)


def install(rid):
    c = catalog().get(rid)
    if not c:
        raise VSError(f"No existe el recurso {rid!r}. Hay: {', '.join(catalog())}")
    if installed(rid):
        return {"recurso": rid, "instalado": True, "ya_estaba": True}
    total, done, state = sum(a["bytes"] for a in c["archivos"]), 0, home() / "motor" / "instalado"
    if shutil.disk_usage(home()).free < total * 3:
        raise VSError("No hay espacio suficiente en el disco.")
    state.mkdir(parents=True, exist_ok=True)

    def tell(n):
        nonlocal done
        done += n
        if done == total or done // (1 << 20) != (done - n) // (1 << 20):
            try:
                write_json(state / "progreso.txt", {"recurso": rid, "titulo": c["titulo"], "progreso": round(done / total, 3)})
            except OSError:
                pass
    tmp = Path(tempfile.mkdtemp(prefix="vs777-rec-", dir=home() / "motor"))
    try:
        ready = tmp / "listo"
        ready.mkdir()
        for a in c["archivos"]:
            fetch(a, tmp / a["nombre"], tell)
            if a["nombre"].endswith((".whl", ".zip", ".tar.gz")):
                unzip(tmp / a["nombre"], ready)
            else:
                os.replace(tmp / a["nombre"], ready / a["nombre"])
        dst = home() / c["destino"]
        dst.mkdir(parents=True, exist_ok=True)
        for f in ready.iterdir():
            if (dst / f.name).is_dir():
                shutil.rmtree(dst / f.name)
            os.replace(f, dst / f.name)
        write_json(mark(rid), {"recurso": rid, "archivos": [a["nombre"] for a in c["archivos"]], "licencia": c["licencia"]})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        (state / "progreso.txt").unlink(missing_ok=True)
    return {"recurso": rid, "instalado": True, "mb": round(total / 1e6)}


def remove(rid):
    c = catalog().get(rid)
    if not c or not installed(rid):
        raise VSError("Ese recurso no está instalado.")
    if c["tipo"] == "voz":
        for a in c["archivos"]:
            (home() / c["destino"] / a["nombre"]).unlink(missing_ok=True)
    else:
        shutil.rmtree(home() / c["destino"], ignore_errors=True)
    mark(rid).unlink()
    return {"recurso": rid, "instalado": False}
