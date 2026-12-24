#!/usr/bin/env python3
"""Dibuja el logotipo propio: un 7 con un murciélago detrás. Genera los iconos y las piezas de la aplicación."""
import struct
import zlib


def curve(a, c, b, n=10):
    return [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * c[0] + t * t * b[0], (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * c[1] + t * t * b[1]) for t in (i / n for i in range(1, n + 1))]


def bat():
    """Silueta original, simétrica, en el cuadro de -1 a 1."""
    r = [(0, -.17), (.045, -.19), (.1, -.36), (.135, -.13), *curve((.135, -.13), (.24, -.05), (.33, -.14)), *curve((.33, -.14), (.42, -.4), (.66, -.44)),
         *curve((.66, -.44), (.9, -.42), (1, -.2)), *curve((1, -.2), (.84, -.2), (.8, .04)), *curve((.8, .04), (.66, -.09), (.56, .12)), *curve((.56, .12), (.42, -.01), (.34, .2)),
         *curve((.34, .2), (.2, .07), (.13, .27)), *curve((.13, .27), (.05, .24), (0, .46))]
    return r + [(-x, y) for x, y in reversed(r[1:-1])]


SEVEN = [(-.34, -.47), (.38, -.47), (.38, -.27), (.06, .5), (-.2, .5), (.09, -.24), (-.34, -.24)]


def cover(poly, w, h, ss=4):
    """Relleno por líneas con bordes suaves: cobertura de 0 a 1 por píxel."""
    out = [[0.0] * w for _ in range(h)]
    n = len(poly)
    for sy in range(h * ss):
        y = (sy + .5) / ss
        xs = sorted(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]) for a, b in ((poly[i], poly[(i + 1) % n]) for i in range(n)) if (a[1] <= y) != (b[1] <= y))
        row = out[sy // ss]
        for x0, x1 in zip(xs[::2], xs[1::2]):
            for x in range(max(0, int(x0)), min(w, int(x1) + 1)):
                row[x] += max(0.0, min(x1, x + 1) - max(x0, x)) / ss
    return out


def place(poly, cx, cy, k):
    return [(cx + x * k, cy + y * k) for x, y in poly]


def pixels(s):
    """Icono: fondo de noche, murciélago azul acero y 7 amarillo con un filo oscuro para que se lea también en pequeño."""
    r, a, b = s * .22, .5, s - .5
    small = s < 40
    wing = cover(place(bat(), s / 2, s * (.42 if small else .385), s * (.5 if small else .49)), s, s)
    seven = cover(place(SEVEN, s * .5, s * (.53 if small else .585), s * (.74 if small else .6)), s, s)
    edge = cover(place(SEVEN, s * .5, s * (.53 if small else .585), s * (.74 if small else .6) + s * .055), s, s)
    halo = [[max(0.0, 1 - (((x - s / 2) ** 2 + (y - s * .47) ** 2) ** .5) / (s * .52)) for x in range(s)] for y in range(s)]
    rows = []
    for y in range(s):
        row = bytearray()
        for x in range(s):
            dx, dy = max(a + r - x, x - (b - r), 0), max(a + r - y, y - (b - r), 0)
            alpha = max(0.0, min(1.0, r - (dx * dx + dy * dy) ** .5 + .5))
            g = halo[y][x] ** 1.6
            c = [9 + 34 * g + 5 * y / s, 10 + 33 * g + 5 * y / s, 15 + 44 * g + 8 * y / s]
            for k, col in ((wing[y][x], (98, 110, 148)), (min(1.0, edge[y][x]), (9, 10, 15)), (seven[y][x], (255, 197, 36))):
                c = [p + (q - p) * min(1.0, k) for p, q in zip(c, col)]
            row += bytes((*(int(max(0, min(255, v))) for v in c), int(alpha * 255)))
        rows.append(bytes(row))
    return rows


def encode(rows, w):
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))  # noqa: E731
    raw = b"".join(b"\0" + r for r in rows)
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, len(rows), 8, 6, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw, 9)) + part(b"IEND", b"")


def png(size):
    return encode(pixels(size), size)


def bat_png(w=480):
    """El murciélago solo, en blanco sobre transparente, para el fondo de la aplicación."""
    h = w // 2
    c = cover(place(bat(), w / 2, h * .49, w * .49), w, h)
    return encode([b"".join(b"\xff\xff\xff" + bytes([int(min(1.0, v) * 255)]) for v in row) for row in c], w)


def ico(sizes=(16, 32, 48, 128)):
    head, body = struct.pack("<HHH", 0, 1, len(sizes)), b""
    for s in sizes:
        rows = [b"".join(bytes((r[i + 2], r[i + 1], r[i], r[i + 3])) for i in range(0, len(r), 4)) for r in reversed(pixels(s))]
        pic = struct.pack("<IiiHHIIiiII", 40, s, s * 2, 1, 32, 0, 0, 0, 0, 0, 0) + b"".join(rows) + bytes((s + 31) // 32 * 4 * s)
        head += struct.pack("<BBBBHHII", s, s, 0, 0, 1, 32, len(pic), 6 + 16 * len(sizes) + len(body))
        body += pic
    return head + body


if __name__ == "__main__":
    import sys
    from pathlib import Path
    out = Path(sys.argv[1])
    (out / "icono.png").write_bytes(png(256))
    (out / "murcielago.png").write_bytes(bat_png())
