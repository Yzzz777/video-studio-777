"""Proyecto en disco: medios, planes versionados y aprobaciones."""
import datetime
import hashlib
import json
import os
import re
import shutil
from pathlib import Path

from . import VSError, media

FOLDERS = ("analisis", "planes", "pruebas", "salidas", "cache", "vivo")


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def write_json(path, data):
    """Escritura atómica: un corte de luz no deja el archivo a medias."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise VSError(f"No existe: {path}")
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise VSError(f"JSON no válido en {path}: {e}")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fingerprint(data):
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest()


def free_name(folder, stem, *exts):
    """Primer nombre libre: añade un número si ya existe cualquiera de los archivos que se van a crear."""
    n = 1
    while True:
        name = f"{stem}{'' if n == 1 else f'_{n}'}"
        if not any((folder / (name + e)).exists() for e in exts):
            return name
        n += 1


def slug(text, other):
    return re.sub(r"[^\w.-]+", "_", text).strip("._") or other


class Project:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.file = self.root / "proyecto.json"
        if not self.file.is_file():
            raise VSError(f"{self.root} no es un proyecto. Créalo con: init")
        self.data = read_json(self.file)

    @classmethod
    def create(cls, root, name=None):
        root = Path(root).resolve()
        if (root / "proyecto.json").exists():
            raise VSError(f"Ya existe un proyecto en {root}")
        for f in FOLDERS:
            (root / f).mkdir(parents=True, exist_ok=True)
        write_json(root / "proyecto.json", {
            "formato": 1, "nombre": name or root.name, "creado": now(),
            "medios": {}, "pruebas": {}, "aprobaciones": {}})
        return cls(root)

    def save(self):
        write_json(self.file, self.data)

    def import_media(self, path):
        """Los vídeos se usan donde están; las fotos y los sonidos se copian a medios/."""
        path = Path(path).resolve()
        if not path.is_file():
            raise VSError(f"No existe el archivo: {path}")
        what = media.kind(path)
        if what != "video" and path.stat().st_size > media.KINDS[what][1] * 1e6:
            raise VSError(f"{path.name} pesa demasiado: {media.KINDS[what][1]} MB como mucho para {media.A_KIND[what]}.")
        digest = sha256(path)
        for mid, m in self.data["medios"].items():
            if m["sha256"] == digest:
                self.make_mini(mid)
                return mid, m
        own = None
        if what != "video":
            folder = self.root / "medios"
            folder.mkdir(exist_ok=True)
            own = folder / (free_name(folder, slug(path.stem, "medio"), path.suffix.lower()) + path.suffix.lower())
            shutil.copyfile(path, own)
        try:
            if own and sha256(own) != digest:
                raise VSError(f"{path.name} ha cambiado mientras se copiaba. Repite.")
            info = media.probe(own or path, what)
        except BaseException:
            if own:
                own.unlink(missing_ok=True)
            raise
        st = (own or path).stat()
        mid = f"m{len(self.data['medios']) + 1}"
        self.data["medios"][mid] = {
            "ruta": str(own or path), "clase": what, "sha256": digest, "bytes": st.st_size,
            "mtime": st.st_mtime_ns, "importado": now(), **info}
        self.save()
        self.make_mini(mid)
        return mid, self.data["medios"][mid]

    def make_mini(self, mid):
        m, dst = self.data["medios"][mid], self.root / "medios" / "mini" / f"{mid}.jpg"
        if media.kind_of(m) != "audio" and not dst.is_file():
            try:
                media.thumb(self.place(m), media.kind_of(m), m["duracion"], dst)
            except (VSError, OSError):  # sin miniatura el medio se puede usar igual
                pass

    def mini(self, mid):
        f = f"medios/mini/{mid}.jpg"
        return f if (self.root / f).is_file() else ""

    def place(self, m):
        """Dónde está el archivo. Las copias propias se siguen encontrando si se mueve la carpeta del proyecto."""
        p = Path(m["ruta"])
        own = self.root / "medios" / p.name
        return own if media.kind_of(m) != "video" and not p.is_file() and own.is_file() else p

    def media(self, mid):
        if mid not in self.data["medios"]:
            raise VSError(f"El medio {mid} no está importado. Hay: {', '.join(self.data['medios']) or 'ninguno'}")
        return self.data["medios"][mid]

    def check_original(self, mid, full=False):
        """Rápido por tamaño y fecha; si la fecha cambió, o se pide, compara el contenido."""
        m = self.media(mid)
        p = self.place(m)
        if not p.is_file():
            raise VSError(f"Falta el original de {mid}: {p}")
        st = p.stat()
        same = st.st_size == m["bytes"] and st.st_mtime_ns == m["mtime"]
        if (full or not same) and sha256(p) != m["sha256"]:
            raise VSError(f"El original de {mid} ha cambiado desde que se importó: {p}")
        return p

    # --- planes ---
    def plan_names(self):
        return sorted((p.stem for p in (self.root / "planes").glob("v*.json")
                       if re.fullmatch(r"v\d+", p.stem)), key=lambda s: int(s[1:]))

    def add_plan(self, plan):
        names = self.plan_names()
        name = f"v{(int(names[-1][1:]) if names else 0) + 1:03d}"
        write_json(self.root / "planes" / f"{name}.json", plan)
        return name

    def load_plan(self, name=None):
        names = self.plan_names()
        if not names:
            raise VSError("El proyecto no tiene ningún plan todavía.")
        name = name or names[-1]
        if name not in names:
            raise VSError(f"No existe el plan {name}. Hay: {', '.join(names)}")
        return name, read_json(self.root / "planes" / f"{name}.json")

    def approve(self, name, note="", direct=False):
        """direct: la persona pulsa Exportar en la aplicación sin haber hecho antes una prueba."""
        name, plan = self.load_plan(name)
        fp = fingerprint(plan)
        test = self.data["pruebas"].get(name)
        if not direct and (not test or test["huella"] != fp or not (self.root / test["archivo"]).is_file()):
            raise VSError(f"El plan {name} no tiene una prueba vigente. Ejecuta antes: preview")
        self.data["aprobaciones"][name] = {"huella": fp, "fecha": now(), "nota": note}
        self.save()
        return name

    def is_approved(self, name, plan):
        a = self.data["aprobaciones"].get(name)
        return bool(a) and a["huella"] == fingerprint(plan)

    def new_output(self, folder, stem, ext):
        """Nunca sobrescribe: añade un número si el nombre ya existe."""
        return self.root / folder / (free_name(self.root / folder, slug(stem, "video"), ext) + ext)
