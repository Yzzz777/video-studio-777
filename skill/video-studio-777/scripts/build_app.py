#!/usr/bin/env python3
"""Crea la carpeta completa «Video Studio 777»: aplicación .exe, skill, motor propio y conexión MCP. No descarga nada."""
import argparse
import compileall
import hashlib
import json
import os
import py_compile
import shutil
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
from logo import bat_png, ico, png  # noqa: E402
from vscore import VERSION, hw  # noqa: E402

OUT_LIB = {"test", "site-packages", "idlelib", "tkinter", "turtledemo", "ensurepip", "__pycache__", "lib2to3", "turtle.py", "pydoc_data"}


def compile_app(out, work):
    """Compila la aplicación con el Rust del equipo y le pone el icono y la versión."""
    cargo = shutil.which("cargo") or sys.exit("Hace falta Rust (rustup.rs) para compilar la aplicación.")
    src = SKILL / "assets" / "app"
    (src / "icono.png").write_bytes(png(256))
    (src / "murcielago.png").write_bytes(bat_png())
    r = subprocess.run([cargo, "build", "--release", "--locked", "-j", "2"], cwd=src, env={**os.environ, "CARGO_TARGET_DIR": str(work)})
    if r.returncode:
        sys.exit("No se pudo compilar.")
    try:
        shutil.copyfile(work / "release" / "VideoStudio777.exe", out)
    except PermissionError:
        sys.exit("Cierra Video Studio 777 y repite.")
    icon(out)


def compile_installer(out, work):
    """El instalador está en Go: un .exe suelto que prepara cualquier PC."""
    src = SKILL / "assets" / "instalador"
    here = work.parent / ".herramientas" / "go" / "bin" / "go.exe"
    go = str(here) if here.is_file() else shutil.which("go")
    if not go:
        sys.exit("Hace falta Go (go.dev) para compilar el instalador.")
    tmp = work / "go"
    (tmp / "tmp").mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "GOTOOLCHAIN": "local", "GOFLAGS": "-mod=mod", "GOCACHE": str(tmp / "cache"), "GOPATH": str(tmp / "path"), "GOTMPDIR": str(tmp / "tmp")}
    if subprocess.run([sys.executable, str(src / "recursos.py")]).returncode:  # icono, versión y manifiesto
        sys.exit("No se pudieron crear los recursos del instalador.")
    if subprocess.run([go, "build", "-p", "1", "-trimpath", "-ldflags", "-s -w -H windowsgui", "-o", str(out), "."], cwd=src, env=env).returncode:
        sys.exit("No se pudo compilar el instalador.")


def icon(exe):
    """Mete el icono y la ficha de versión en el .exe con las funciones de Windows: no hace falta un compilador de recursos."""
    import ctypes
    sys.path.insert(0, str(SKILL / "assets" / "instalador"))
    from recursos import ficha
    k = ctypes.windll.kernel32
    k.BeginUpdateResourceW.restype = ctypes.c_void_p
    for f in (k.UpdateResourceW, k.EndUpdateResourceW):
        f.restype = ctypes.c_int
    k.UpdateResourceW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint16, ctypes.c_char_p, ctypes.c_uint32]
    k.EndUpdateResourceW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    data = ico()
    n = struct.unpack_from("<H", data, 4)[0]
    h = k.BeginUpdateResourceW(str(exe), False)
    group = data[:6]
    ok = bool(h)
    for i in range(n):
        head, size, at = data[6 + 16 * i:18 + 16 * i], *struct.unpack_from("<II", data, 14 + 16 * i)
        group += head[:8] + struct.pack("<IH", size, i + 1)
        ok &= bool(k.UpdateResourceW(h, 3, i + 1, 0, data[at:at + size], size))
    ok &= bool(k.UpdateResourceW(h, 14, 1, 0, group, len(group)))
    card = ficha("VideoStudio777", "Video Studio 777")
    ok &= bool(k.UpdateResourceW(h, 16, 1, 0x0C0A, card, len(card)))
    if not (k.EndUpdateResourceW(h, not ok) and ok):
        print("Aviso: no se pudo poner el icono.", file=sys.stderr)


def runtime(dst):
    """Copia el Python y el FFmpeg de este equipo, para que la carpeta funcione sola."""
    py, base = dst / "python", Path(sys.base_prefix)
    if not (py / "python.exe").exists():
        py.mkdir(parents=True)
        for f in [*base.glob("*.dll"), base / "python.exe", base / "LICENSE.txt", *(f for f in (base / "DLLs").iterdir() if f.suffix in (".pyd", ".dll") and not f.name.startswith(("_test", "_tkinter", "tcl", "tk", "_ctypes_test")))]:
            shutil.copy2(f, py / f.name)
        name = f"python{sys.version_info[0]}{sys.version_info[1]}"
        with zipfile.PyZipFile(py / f"{name}.zip", "w", zipfile.ZIP_DEFLATED) as z:  # ya compilado: arranca antes
            for f in sorted((base / "Lib").iterdir()):
                if f.name not in OUT_LIB and (f.suffix == ".py" or (f / "__init__.py").is_file()):
                    z.writepy(f, filterfunc=lambda x: not {"test", "tests"} & set(Path(x).parts[len(base.parts):]))
        (py / f"{name}._pth").write_text(f"{name}.zip\n.\n", encoding="utf-8")
    ff = dst / "ffmpeg"
    for t in ("ffmpeg", "ffprobe"):
        if not (ff / f"{t}.exe").exists():
            ff.mkdir(parents=True, exist_ok=True)
            src = Path(hw.tool(t)).resolve()
            shutil.copy2(src, ff / f"{t}.exe")
            for lic in src.parent.parent.glob("LICENSE*"):
                shutil.copy2(lic, ff / lic.name)


def bundle(out, app):
    """Extensión para Claude Desktop: lleva el instalador, que la primera vez pone todo y después hace de puente con el motor."""
    m = json.loads((SKILL / "assets" / "instalador" / "mcpb.json").read_text(encoding="utf-8"))
    m["version"] = VERSION
    dst = app / "skill" / "video-studio-777"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(m, ensure_ascii=False, indent=2))
        z.writestr("icono.png", png(256))
        for exe in ("Instalador777.exe", "VideoStudio777.exe"):
            z.write(app / exe, exe)
        for f in dst.rglob("*"):
            if f.is_file() and f.parent.name != "__pycache__" and f.suffix != ".exe":
                z.write(f, Path("skill/video-studio-777") / f.relative_to(dst))


def assemble(app):
    """Skill completa con los dos programas dentro, extensión y paquete de la skill."""
    dst = app / "skill" / "video-studio-777"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(SKILL, dst, ignore=shutil.ignore_patterns("__pycache__", "carpeta.txt", "Instalador777.exe"))
    (dst / "app").mkdir()
    for exe in ("VideoStudio777.exe", "Instalador777.exe"):  # quien instale la skill recibe también la aplicación
        shutil.copy2(app / exe, dst / "app" / exe)
    compileall.compile_dir(dst / "scripts", quiet=1, invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH)
    bundle(app / "VideoStudio777.mcpb", app)
    with zipfile.ZipFile(app / "video-studio-777.skill", "w", zipfile.ZIP_DEFLATED) as z:
        pack(z, dst)
    return dst


def pack(z, dst, skip=()):
    for f in dst.rglob("*"):
        if f.is_file() and f.parent.name != "__pycache__" and f.name not in skip:
            z.write(f, Path("video-studio-777") / f.relative_to(dst))


def publish(out):
    """Archivos para descargar: el instalador lleva detrás la skill y la aplicación, así que basta con él."""
    out.mkdir(parents=True, exist_ok=True)
    app, work = out / "armar" / "Video Studio 777", out / "armar" / "compilado"
    app.mkdir(parents=True, exist_ok=True)
    compile_app(app / "VideoStudio777.exe", work)
    compile_installer(app / "Instalador777.exe", work)
    dst = assemble(app)
    one = out / "Instalador777.exe"
    shutil.copy2(app / one.name, one)
    with zipfile.ZipFile(one, "a", zipfile.ZIP_DEFLATED) as z:
        pack(z, dst, {one.name})
    for f in ("VideoStudio777.mcpb", "video-studio-777.skill"):
        shutil.copy2(app / f, out / f)
    names = ("Instalador777.exe", "VideoStudio777.mcpb", "video-studio-777.skill")
    (out / "SHA256SUMS-windows").write_text("".join(f"{hashlib.sha256((out / f).read_bytes()).hexdigest()}  {f}\n" for f in names), encoding="utf-8")
    print(json.dumps({"ok": True, "version": VERSION, "archivos": {f: (out / f).stat().st_size for f in names}}))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("destino", type=Path, help="carpeta donde crear «Video Studio 777»")
    ap.add_argument("--solo-skill", action="store_true", help="actualiza la skill sin tocar el programa, aunque esté abierto")
    ap.add_argument("--publicar", action="store_true", help="crea en DESTINO los archivos para descargar, sin motor")
    a = ap.parse_args()
    if a.publicar:
        return publish(a.destino.resolve())
    app = a.destino.resolve() / "Video Studio 777"
    app.mkdir(parents=True, exist_ok=True)
    if not a.solo_skill:
        compile_app(app / "VideoStudio777.exe", a.destino.resolve() / ".compilado")
        compile_installer(app / "Instalador777.exe", a.destino.resolve() / ".compilado")
    runtime(app / "motor")
    assemble(app)
    if not (app.parent / "proyectos").is_dir():
        (app / "proyectos").mkdir(exist_ok=True)
    for old in ("Instalar en Claude.cmd", "Quitar de Claude.cmd"):  # los sustituye el instalador
        (app / old).unlink(missing_ok=True)
    (app / "LEEME.txt").write_text(README, encoding="utf-8-sig")
    mb = sum(f.stat().st_size for f in app.rglob("*") if f.is_file()) / 1e6
    print(json.dumps({"ok": True, "carpeta": str(app), "version": VERSION, "mb": round(mb)}, ensure_ascii=False))


README = f"""VIDEO STUDIO 777  ·  versión {VERSION}  ·  ! Yzzzzz

Abre VideoStudio777.exe. No hay que instalar nada: la carpeta trae su propio motor.
Necesita Windows 10 u 11 de 64 bits y Edge o Chrome para dibujar las animaciones.

QUÉ HAY AQUÍ
  VideoStudio777.exe       La aplicación.
  Instalador777.exe        La conecta con tu IA y descarga lo que falte.
  skill\\                    La skill completa para Claude Code.
  motor\\                    Python, FFmpeg, Piper y Whisper, con sus licencias.
  voces\\                    Las voces instaladas.
  perfiles\\                 Tus estilos: inspiración, instrucciones, voz y subtítulos.
  VideoStudio777.mcpb      Extensión para Claude Desktop (MCP).
  video-studio-777.skill   La skill, la aplicación y el instalador en un solo archivo.

USARLA CON IA
  Dentro de la aplicación: entra con tu IA al abrirla y pide el vídeo en el chat.
  Desde Claude Code, Codex o Gemini: ejecuta Instalador777.exe una vez.
  Desde Claude Desktop: abre VideoStudio777.mcpb.

EN OTRO PC
  Dale video-studio-777.skill a tu IA y dile: «instala y configura esto para mi PC y ábrelo».

DESINSTALAR
  Ejecuta «Instalador777.exe --quitar» y borra esta carpeta. Antes guarda tus proyectos si están dentro.
"""

if __name__ == "__main__":
    main()
