#!/usr/bin/env python3
"""Crea recursos_windows_amd64.syso: icono, ficha de versión y manifiesto del instalador. Go lo mete solo al compilar.

El manifiesto pide los controles modernos de Windows, letra nítida en cualquier pantalla y permisos normales, sin administrador.
"""
import re
import struct
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SCRIPTS = AQUI.parents[1] / "scripts"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))
from logo import ico  # noqa: E402

VERSION = re.search(r'^VERSION\s*=\s*"([\d.]+)"', (SCRIPTS / "vscore" / "__init__.py").read_text(encoding="utf-8"), re.M)[1]
MANIFIESTO = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
<assemblyIdentity type="win32" name="Yzzzzz.VideoStudio777.Instalador" version="1.0.0.0" processorArchitecture="amd64"/>
<dependency><dependentAssembly><assemblyIdentity type="win32" name="Microsoft.Windows.Common-Controls" version="6.0.0.0" processorArchitecture="amd64" publicKeyToken="6595b64144ccf1df" language="*"/></dependentAssembly></dependency>
<trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges><requestedExecutionLevel level="asInvoker" uiAccess="false"/></requestedPrivileges></security></trustInfo>
<compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1"><application><supportedOS Id="{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}"/></application></compatibility>
<application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings>
<dpiAware xmlns="http://schemas.microsoft.com/SMI/2005/WindowsSettings">true/pm</dpiAware>
<dpiAwareness xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">PerMonitorV2, PerMonitor</dpiAwareness>
<longPathAware xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">true</longPathAware>
</windowsSettings></application>
</assembly>"""


def bloque(clave, valor=b"", texto=False, hijos=()):
    """Un trozo de la ficha de versión: cabecera, clave, valor e hijos, todo alineado a 4 bytes."""
    junta = lambda b: b + bytes(-len(b) % 4)  # noqa: E731
    b = junta(struct.pack("<HHH", 0, len(valor) // 2 if texto else len(valor), int(texto)) + (clave + "\0").encode("utf-16le")) + valor
    for h in hijos:
        b = junta(b) + h
    return struct.pack("<H", len(b)) + b[2:]


def ficha(programa="Instalador777", que="Instalador de Video Studio 777"):
    n = [int(x) for x in (VERSION + ".0.0.0").split(".")[:4]]
    fija = struct.pack("<13I", 0xFEEF04BD, 0x10000, n[0] << 16 | n[1], n[2] << 16 | n[3], n[0] << 16 | n[1], n[2] << 16 | n[3], 0x3F, 0, 0x40004, 1, 0, 0, 0)
    datos = {"CompanyName": "! Yzzzzz", "FileDescription": que, "FileVersion": VERSION, "InternalName": programa,
             "OriginalFilename": programa + ".exe", "ProductName": "Video Studio 777", "ProductVersion": VERSION}
    tabla = bloque("0C0A04B0", texto=True, hijos=[bloque(k, (v + "\0").encode("utf-16le"), True) for k, v in datos.items()])
    return bloque("VS_VERSION_INFO", fija, hijos=[bloque("StringFileInfo", texto=True, hijos=[tabla]), bloque("VarFileInfo", texto=True, hijos=[bloque("Translation", struct.pack("<HH", 0x0C0A, 0x04B0))])])


def main():
    d, res = ico(), {}  # tipo -> [(id, datos)]
    n = struct.unpack_from("<H", d, 4)[0]
    grupo = d[:6]
    for i in range(n):
        tam, pos = struct.unpack_from("<II", d, 14 + 16 * i)
        grupo += d[6 + 16 * i:14 + 16 * i] + struct.pack("<IH", tam, i + 1)
        res.setdefault(3, []).append((i + 1, d[pos:pos + tam]))
    res[14], res[16], res[24] = [(1, grupo)], [(1, ficha())], [(1, MANIFIESTO.encode())]
    tipos, hojas = sorted(res), sum(map(len, res.values()))
    # Árbol de recursos: tipo, número e idioma; luego una ficha por dato y, al final, los datos.
    nivel2 = 16 + 8 * len(tipos)
    nivel3 = nivel2 + sum(16 + 8 * len(res[t]) for t in tipos)
    fichas = nivel3 + hojas * 24
    datos = fichas + hojas * 16
    carpeta = lambda k: struct.pack("<IIHHHH", 0, 0, 0, 0, 0, k)  # noqa: E731
    a, b, c, f, cuerpo, recoloca, k = carpeta(len(tipos)), b"", b"", b"", b"", [], 0
    for t in tipos:
        a += struct.pack("<II", t, 0x80000000 | nivel2 + len(b))
        b += carpeta(len(res[t]))
        for num, x in res[t]:
            b += struct.pack("<II", num, 0x80000000 | nivel3 + 24 * k)
            c += carpeta(1) + struct.pack("<II", 0, fichas + 16 * k)
            recoloca.append(fichas + 16 * k)
            f += struct.pack("<IIII", datos + len(cuerpo), len(x), 0, 0)
            cuerpo += x + bytes(-len(x) % 8)
            k += 1
    raw = a + b + c + f + cuerpo
    rel = b"".join(struct.pack("<IIH", r, 0, 3) for r in recoloca)
    fin = 60 + len(raw) + len(rel)
    obj = struct.pack("<HHIIIHH", 0x8664, 1, 0, fin, 1, 0, 0) + struct.pack("<8sIIIIIIHHI", b".rsrc", 0, 0, len(raw), 60, 60 + len(raw), 0, len(recoloca), 0, 0x40000040)
    obj += raw + rel + struct.pack("<8sIhHBB", b".rsrc", 0, 1, 0, 3, 0) + struct.pack("<I", 4)
    (AQUI / "recursos_windows_amd64.syso").write_bytes(obj)
    print("recursos_windows_amd64.syso", len(obj), "bytes, versión", VERSION)


if __name__ == "__main__":
    main()
