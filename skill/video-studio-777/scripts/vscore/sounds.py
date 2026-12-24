"""Sonido: biblioteca de efectos sintetizados aquí mismo, efectos para cualquier audio y la onda para dibujarlo."""
import cmath
import math
import os
import random
import subprocess
import sys
import tempfile
import threading
import wave
from array import array
from functools import lru_cache
from itertools import accumulate, repeat
from operator import add, mul
from pathlib import Path

from . import VSError, hw, media
from .project import fingerprint

VERSION_SOUNDS, VERSION_FX = 3, 1  # súbelos al cambiar cómo suena algo: se vuelve a generar
FS, TOP = 48000, 10 ** (-3 / 20)  # pico máximo: -3 dBFS
CATEGORIES = {"transiciones": "Transiciones", "golpes": "Golpes", "interfaz": "Interfaz", "tension": "Tensión", "divertidos": "Divertidos", "ambiente": "Ambiente"}


_rate, _LOCK = FS, threading.Lock()  # los sonidos sin agudas se calculan a media frecuencia: la mitad de tiempo


# --- piezas: todo son listas de números; map y accumulate van mucho más rápido que un bucle ---
def _noise(r, n):
    """Ruido blanco con la misma energía por hercio a cualquier frecuencia de cálculo."""
    a = array("h", r.randbytes(2 * n))
    if sys.byteorder == "big":
        a.byteswap()
    return list(map(mul, a, repeat(math.sqrt(_rate / FS) / 32768)))


def _gain(x, g):
    return list(map(mul, x, g if isinstance(g, list) else repeat(g)))


def _decay(n, t60):
    """Caída natural: pierde 60 dB en t60 segundos."""
    return list(accumulate(repeat(math.exp(-6.9078 / (t60 * _rate)), n - 1), mul, initial=1.0))


_CURVE = [0.5 - 0.5 * math.cos(math.pi * i / 4096) for i in range(4097)]


@lru_cache(4)  # las notas de un acorde comparten envolvente
def _shape(n, *points):
    """Envolvente por puntos (segundo, valor), con curvas suaves entre ellos. No modificar lo que devuelve."""
    out = []
    for (t0, a), (t1, b) in zip(points, points[1:]):
        k = min(n, round(t1 * _rate)) - len(out)
        if k > 0:
            c, w = b - a, 4096 / k
            out += [a + c * _CURVE[int(i * w)] for i in range(k)]
    return out + [points[-1][1]] * (n - len(out))


def _glide(n, *points):
    """Frecuencia que va de punto en punto (segundo, Hz) con cambio exponencial."""
    out = []
    for (t0, a), (t1, b) in zip(points, points[1:]):
        k = min(n, round(t1 * _rate)) - len(out)
        if k > 0:
            out += accumulate(repeat((b / a) ** (1 / k), k - 1), mul, initial=float(a))
    return out + [points[-1][1]] * (n - len(out))


def _sine(f, n, phase=0.0, t60=0.0):
    """Seno de frecuencia fija o variable; con t60 además se apaga solo."""
    w = 2 * math.pi / _rate
    if isinstance(f, list):
        return list(map(math.sin, accumulate(map(mul, f, repeat(w)), initial=phase)))[:n]
    turn = cmath.rect(math.exp(-6.9078 / (t60 * _rate)) if t60 else 1.0, w * f)  # un número complejo que gira: una sola pasada
    return [v.imag for v in accumulate(repeat(turn, n - 1), mul, initial=cmath.rect(1.0, phase))]


def _tone(partials, f, n, phase=0.0):
    """Onda periódica a partir de sus armónicos (sin aliasing): se calcula un ciclo y se recorre."""
    m = 2048
    table = [sum(a * math.sin(2 * math.pi * h * i / m) for h, a in partials) for i in range(m)]
    k = m / _rate
    if isinstance(f, list):
        return [table[int(p) & 2047] for p in accumulate(map(mul, f, repeat(k)), initial=phase * m)][:n]
    return [table[int(phase * m + k * f * i) & 2047] for i in range(n)]


def _saw(top):
    return [(h, 0.6 / h) for h in range(1, top + 1)]


def _low(x, f):
    a, s = 1 - math.exp(-2 * math.pi * f / _rate), 0.0
    return [s := s + a * (v - s) for v in x]


def _high(x, f):
    return [v - s for v, s in zip(x, _low(x, f))]


def _filter(x, f, q=1.0, kind="band"):
    """Filtro de estado variable, paso banda (ganancia 1 en el centro) o paso bajo ('low'); f puede moverse."""
    d, w, top, step = 1 / q, math.pi / _rate, _rate * 0.42, 32
    fs = [math.tan(w * min(v, top)) for v in (f[::step] if isinstance(f, list) else [f])]
    s1 = s2 = 0.0
    band, out = kind == "band", []
    put = out.append
    for j, g in enumerate(fs):
        a1 = 1 / (1 + g * (g + d))
        a2 = g * a1
        a3 = g * a2
        for v in x[j * step:j * step + step] if len(fs) > 1 else x:
            v -= s2
            v1 = a1 * s1 + a2 * v
            v2 = s2 + a2 * s1 + a3 * v
            s1, s2 = 2 * v1 - s1, 2 * v2 - s2
            put(v1 if band else v2)
    return list(map(mul, out, repeat(d))) if band else out


def _double(x):
    """El doble de muestras, con interpolación cúbica; la última enlaza con la primera."""
    out = [0.0] * (2 * len(x))
    out[::2] = x
    out[1::2] = [0.5625 * (b + c) - 0.0625 * (a + d) for a, b, c, d in zip(x[-1:] + x, x, x[1:] + x[:1], x[2:] + x[:2])]
    return out


def _drive(x, k):
    """Saturación suave: engorda sin recortar."""
    t = math.tanh(k)
    return [math.tanh(k * v) / t for v in x]


class _Desk:
    """Mesa de mezclas estéreo con un envío a una sala."""

    def __init__(self, seconds, loop=False):
        self.n, self.loop = round(seconds * _rate), loop
        self.l, self.r, self.room = [0.0] * self.n, [0.0] * self.n, [0.0] * self.n

    def _add(self, dst, x, at, g):
        if not g:
            return
        if self.loop and at + len(x) > self.n:  # en un ambiente lo que se sale por el final sigue por el principio
            at %= self.n
            k = self.n - at
            self._add(dst, x[:k], at, g)
            return self._add(dst, x[k:], 0, g) if len(x) > k else None
        x = x[:max(0, self.n - at)]
        dst[at:at + len(x)] = map(add, dst[at:at + len(x)], map(mul, x, repeat(g)))

    def put(self, x, t=0.0, g=1.0, pan=0.0, room=0.0):
        at, a = round(t * _rate), (pan + 1) * math.pi / 4
        self._add(self.l, x, at, g * math.cos(a) * 1.4142)
        self._add(self.r, x, at, g * math.sin(a) * 1.4142)
        self._add(self.room, x, at, g * room)

    def wide(self, a, b, t=0.0, g=1.0, room=0.0):
        """Dos versiones distintas, una por oído: suena ancho."""
        at = round(t * _rate)
        self._add(self.l, a, at, g)
        self._add(self.r, b, at, g)
        self._add(self.room, a, at, g * room)

    def space(self, seconds, dark=4500):
        """Sala a media frecuencia: peines con las agudas amortiguadas y dos difusores por oído."""
        src = _high(_low(self.room, dark), 160)
        src = list(map(add, src[::2], src[1::2]))
        n = len(src)
        for dst, more in ((self.l, 0), (self.r, 15)):
            wet = [0.0] * n
            for d in (0.0309, 0.0361, 0.0419, 0.0469):
                d = round(d * _rate / 2) + more
                g = 10 ** (-6 * d / _rate / seconds)
                a1, a2, y = 0.72 * g, 0.28 * g, [0.0] * (d + 1)
                for k in range(0, n, d):
                    old = y[-d - 1:]
                    y += [v + a1 * a + a2 * b for v, a, b in zip(src[k:k + d], old[1:], old)]
                wet = list(map(add, wet, y[1:n + 1]))  # ya llega con el retraso d
            for d in (round(0.005 * _rate / 2) + more, round(0.0017 * _rate / 2) + more):
                y, pre = [0.0] * d, [0.0] * d + wet
                for k in range(0, n, d):
                    y += [b - 0.6 * v + 0.6 * a for v, a, b in zip(wet[k:k + d], y[-d:], pre[k:k + d])]
                wet = y[d:d + n]
            dst[:2 * n] = map(add, dst, map(mul, _double(wet), repeat(0.18)))

    def finish(self, want=0.19):
        """Quita la continua, iguala el volumen percibido, limita con suavidad a -3 dBFS y suaviza los bordes."""
        if _rate < FS:
            self.l, self.r = _double(self.l), _double(self.r)
        n = len(self.l)
        a = b = 0.0  # el oído nota menos los graves: se mide sin ellos y con las agudas realzadas
        ka, kb = (1 - math.exp(-4 * math.pi * f / FS) for f in (110, 1500))
        ear, step = [], FS // 80
        put = ear.append
        for u, v in zip(self.l[:FS * 4:2], self.r[::2]):
            v = (u + v) / 2
            a += ka * (v - a)
            b += kb * (v - b)
            v = 1.5 * v - a - 0.5 * b
            put(v * v)
        power = [sum(ear[i:i + step]) for i in range(0, len(ear), step)]
        loud = max(math.sqrt(sum(power[i:i + 6]) / (6 * step)) for i in range(max(1, len(power) - 5)))
        mean = [sum(x) / n for x in (self.l, self.r)]
        peak = max(max(max(x) - m, m - min(x)) for x, m in zip((self.l, self.r), mean))
        # tan denso que ya suena fuerte: el pico se queda como mucho 3 dB por debajo; con picos sueltos se saturan un poco
        g = max(min(want / max(loud, 1e-6), 2.2 * TOP / peak), TOP * 0.7 / peak)
        k = TOP * 0.55
        m = TOP - k
        sat = m * math.tanh((g * peak - k) / m)
        top = 32767 * (TOP / max(TOP, k + sat) if g * peak > k else 1)
        rise, fall = [0.5 - 0.5 * math.cos(math.pi * i / 96) for i in range(96)], [0.5 + 0.5 * math.cos(math.pi * (i + 1) / 960) for i in range(960)]
        out = array("h", bytes(4 * n))
        for i, (x, dc) in enumerate(zip((self.l, self.r), mean)):
            x = [(v - dc) * g for v in x] if g * peak <= TOP else [v if -k < (v := (u - dc) * g) < k else math.copysign(k + m * math.tanh((abs(v) - k) / m), v) for u in x]
            if not self.loop:
                x[:96] = map(mul, x[:96], rise)
                x[-960:] = map(mul, x[-960:], fall)
            out[i::2] = array("h", map(round, map(mul, x, repeat(top))))
        if sys.byteorder == "big":
            out.byteswap()
        return out.tobytes()


def _sec(t):
    return round(t * _rate)


def _blip(f, seconds, t60, partials=((1, 1.0),), attack=0.002):
    """Nota de campana o madera: cada parcial se apaga antes cuanto más agudo es."""
    n = _sec(seconds)
    out = [0.0] * n
    for h, a in partials:
        out = list(map(add, out, map(mul, _sine(f * h, n, 0.0, t60 / h ** 0.6), repeat(a))))
    k = _sec(attack)
    out[:k] = [v * i / k for i, v in enumerate(out[:k])]
    return out


def _burst(r, seconds, t60, f=None, q=1.0, kind="band"):
    """Golpe de ruido: la parte de aire o de roce de casi cualquier sonido."""
    n = _sec(seconds)
    x = _gain(_noise(r, n), _decay(n, t60))
    return _filter(x, f, q, kind) if f else x


def _drum(f0, f1, seconds, t60, fall=0.05, click=0.0):
    """Parche: el tono cae deprisa hasta su nota."""
    n = _sec(seconds)
    k = math.exp(-1 / (fall * _rate))
    f = [f1 + v for v in accumulate(repeat(k, n - 1), mul, initial=float(f0 - f1))]
    x = _gain(_sine(f, n, click), _decay(n, t60))
    x[:48] = [v * i / 48 for i, v in enumerate(x[:48])]
    return x


BELL, WOOD, GLASS = ((1, 1), (2.0, 0.35), (3.01, 0.22), (5.4, 0.08)), ((1, 1), (2.7, 0.3), (5.1, 0.1)), ((1, 1), (2.76, 0.5), (5.4, 0.25), (8.9, 0.1))


# --- transiciones ---
def _soplo(d, r, t, low=350, mid=4200, end=900, body=0.0, q=0.8):
    n = d.n
    top = t * 0.42
    f = _glide(n, (0, low), (top, mid), (t, end))
    env = _shape(n, (0, 0), (top * 0.55, 0.25), (top, 1), (t * 0.62, 0.45), (t * 0.97, 0))
    a, b = (_gain(_filter(_noise(r, n), [v * k for v in f], q), env) for k in (0.94, 1.06))
    side = _shape(n, (0, 1), (t * 0.9, 0))
    d.wide([v * (0.3 + 0.7 * s) for v, s in zip(a, side)], [v * (1 - 0.7 * s) for v, s in zip(b, side)], room=0.35)
    if body:
        d.put(_gain(_sine(_glide(n, (0, 45), (top, 95), (t, 40)), n), env), g=body)
    d.space(0.7 if t < 1 else 1.1)


def _soplo_corto(d, r):
    _soplo(d, r, 0.8)


def _soplo_grave(d, r):
    _soplo(d, r, 1.2, 90, 720, 130, 0.5, 0.7)


def _barrido(d, r):
    n, up = _sec(0.95), 0.93
    env = [(i / n) ** 2.2 for i in range(n)]
    f = _glide(n, (0, 260), (up, 9500))
    a, b = (_gain(_filter(_noise(r, n), [v * k for v in f], 1.3), env) for k in (0.93, 1.07))
    d.wide(a, b, room=0.5)
    d.put(_gain(_filter(_tone(_saw(12), _glide(n, (0, 110), (up, 880)), n), f, 0.8, "low"), env), g=0.22, room=0.4)
    d.put(_burst(r, 0.3, 0.16, 5200, 0.6), 0.95, 0.5, room=0.6)
    d.space(0.8, 7000)


def _corte(d, r):
    d.put(_burst(r, 0.05, 0.03, 6500, 0.7), 0.004, 0.9, -0.3, 0.3)
    n = _sec(0.13)
    d.put(_gain(_filter(_noise(r, n), _glide(n, (0, 7500), (0.13, 900)), 1.1), _shape(n, (0, 0), (0.02, 1), (0.13, 0))), 0.01, 1.1, 0.25, 0.3)
    d.put(_drum(210, 62, 0.22, 0.2, 0.018), 0.012, 0.75, room=0.1)
    d.space(0.35)


def _latigo(d, r):
    n = _sec(0.16)
    d.put(_gain(_filter(_noise(r, n), _glide(n, (0, 500), (0.15, 7000)), 1.6), [(i / n) ** 3 for i in range(n)]), 0, 0.8, -0.4, 0.2)
    d.put(_drive(_burst(r, 0.09, 0.05, 2600, 0.5), 2.5), 0.158, 1.1, 0.1, 0.8)
    d.put(_burst(r, 0.03, 0.012, 7000, 0.6), 0.157, 1.0, 0.1, 0.4)
    d.put(_burst(r, 0.12, 0.08, 1700, 0.8), 0.25, 0.22, 0.5, 0.5)
    d.space(0.55, 6000)


# --- golpes ---
def _golpe(d, r):
    d.put(_drive(_drum(170, 52, 0.7, 0.55, 0.035, 0.4), 2.2), 0.001, 0.9, room=0.15)
    d.put(_burst(r, 0.2, 0.12, 1400, 0.5, "low"), 0, 0.7, room=0.5)
    d.put(_burst(r, 0.03, 0.015, 4200, 0.7), 0, 0.5, room=0.3)
    d.space(0.7)


def _golpe_epico(d, r):
    d.put(_drive(_drum(130, 36, 2.4, 2.2, 0.09, 0.4), 2.6), 0.002, 0.85, room=0.1)
    for f, p in ((92, -0.4), (138, 0.4), (61, 0)):  # tres parches grandes a la vez
        d.put(_drum(f * 1.7, f, 1.1, 0.8, 0.03, 0.3), 0.002, 0.45, p, 0.6)
    d.put(_burst(r, 0.5, 0.35, 900, 0.5, "low"), 0, 0.9, room=0.9)
    d.wide(_burst(r, 0.12, 0.07, 3200, 0.5), _burst(r, 0.12, 0.07, 2700, 0.5), 0, 0.55, 0.8)
    d.space(2.6, 3200)


def _bombo(d, r):
    d.put(_drive(_drum(185, 48, 0.46, 0.4, 0.022, 0.5), 1.8), 0.001)
    d.put(_burst(r, 0.02, 0.01, 3500, 0.7), 0, 0.45)
    d.put(_burst(r, 0.08, 0.05, 500, 0.6, "low"), 0, 0.4, room=0.2)


def _explosion(d, r):
    n = d.n
    f = _glide(n, (0, 6500), (0.25, 1300), (1.2, 300), (2.8, 110))
    rough = [0.55 + 0.45 * v for v in _shape(n, *[(i * 0.11, r.random()) for i in range(28)])]
    env = list(map(mul, _shape(n, (0, 0), (0.006, 1), (0.3, 0.6), (1.2, 0.22), (2.85, 0)), rough))
    a, b = (_drive(_gain(_filter(_noise(r, n), f, 0.6, "low"), env), 3) for _ in range(2))
    d.wide(a, b, g=0.8, room=0.4)
    d.put(_drive(_drum(95, 30, 2.2, 1.9, 0.12, 0.5), 2.2), 0.004, 0.8)
    for _ in range(26):  # cascotes
        d.put(_burst(r, 0.03, 0.02, r.uniform(1500, 5200), 2), 0.35 + 1.7 * r.random() ** 1.6, r.uniform(0.1, 0.4), r.uniform(-0.8, 0.8), 0.5)
    d.space(1.9, 2600)


def _caida(d, r):
    n = d.n
    x = _sine(_glide(n, (0, 240), (0.25, 95), (1.7, 27)), n, 0.3)
    d.put(_drive(_gain(x, _shape(n, (0, 0), (0.012, 1), (0.7, 0.85), (1.75, 0))), 2.8), room=0.12)
    d.put(_gain(_filter(_noise(r, n), _glide(n, (0, 4000), (0.8, 160)), 0.9), _shape(n, (0, 0), (0.02, 0.5), (0.8, 0))), g=0.6, room=0.5)
    d.space(1.0)


# --- interfaz ---
def _clic(d, r):
    d.put(_burst(r, 0.012, 0.006, 3800, 1.2), 0.001, 1)
    d.put(_blip(2100, 0.05, 0.022, WOOD, 0.0006), 0.001, 0.5)
    d.put(_burst(r, 0.01, 0.005, 5200, 1.2), 0.034, 0.45)


def _tecla(d, r):
    d.put(_burst(r, 0.02, 0.012, 2600, 0.9), 0.001, 0.9, -0.1, 0.1)
    d.put(_blip(330, 0.07, 0.04, WOOD, 0.0008), 0.002, 0.7, -0.1)
    d.put(_burst(r, 0.016, 0.009, 4300, 1.1), 0.062, 0.4, 0.1, 0.1)
    d.space(0.12)


def _pop(d, r):
    n = _sec(0.12)
    x = _gain(_sine(_glide(n, (0, 260), (0.045, 980), (0.12, 1150)), n), _shape(n, (0, 0), (0.004, 1), (0.03, 0.7), (0.1, 0)))
    d.put(x, 0.001, room=0.12)
    d.put(_burst(r, 0.008, 0.005, 1800, 1), 0, 0.4)
    d.space(0.15)


def _aviso(d, r):
    for t, f, p in ((0, 880, -0.15), (0.16, 1174.66, 0.15)):
        d.put(_blip(f, 0.7, 0.6, BELL), t, 0.7, p, 0.35)
    d.space(0.8, 8000)


def _mensaje(d, r):
    for t, f in ((0, 659.26), (0.075, 987.77)):
        d.put(_blip(f, 0.4, 0.26, WOOD), t, 0.8, room=0.3)
        d.put(_blip(f * 2, 0.3, 0.16, GLASS), t, 0.16, 0.2, 0.4)
    d.space(0.5, 7000)


def _error(d, r):
    for t, f in ((0, 233.08), (0.17, 174.61)):
        n = _sec(0.16 if not t else 0.3)
        env = _shape(n, (0, 0), (0.006, 1), (n / _rate * 0.55, 0.75), (n / _rate, 0))
        for det, p in ((0.994, -0.4), (1.006, 0.4)):
            d.put(_filter(_gain(_tone([(h, 0.7 / h) for h in range(1, 16, 2)], f * det, n), env), 1500, 0.7, "low"), t, 0.6, p, 0.15)
    d.space(0.3)


def _exito(d, r):
    for i, f in enumerate((523.25, 659.26, 783.99, 1046.5)):
        d.put(_blip(f, 0.5 + 0.12 * i, 0.42 + 0.14 * i, BELL), i * 0.085, 0.6, -0.3 + 0.2 * i, 0.4)
        d.put(_blip(f * 2, 0.22, 0.2, GLASS[:3]), i * 0.085, 0.12, 0.3 - 0.2 * i, 0.4)
    d.space(0.9, 8000)


def _moneda(d, r):
    for t, f, s in ((0, 987.77, 0.1), (0.085, 1318.5, 0.7)):
        n = _sec(s)
        d.put(_gain(_tone([(1, 0.8), (3, 0.26), (5, 0.12), (7, 0.05)], f, n), _shape(n, (0, 0), (0.002, 1), (0.03, 0.7), (s, 0))), t, 0.8, room=0.25)
        d.put(_blip(f * 2.76, min(s, 0.4), 0.3, GLASS), t, 0.2, 0.2, 0.4)
    d.space(0.5, 9000)


# --- tensión ---
def _subida(d, r):
    n = _sec(2.8)
    env = [(i / n) ** 1.8 * min(1, (n - i) / 480) for i in range(n)]
    f = _glide(n, (0, 220), (2.8, 8000))
    beat = _sine(_glide(n, (0, 3), (2.8, 17)), n)
    trem = [v * (0.72 + 0.28 * b) for v, b in zip(env, beat)]
    a, b = (_gain(_filter(_noise(r, n), [v * k for v in f], 1.1), trem) for k in (0.92, 1.08))
    d.wide(a, b, room=0.35)
    two = map(add, *(_tone(_saw(14), _glide(n, (0, 110 * k), (2.8, 440 * k)), n) for k in (0.994, 1.006)))
    d.put(_gain(_filter(list(two), f, 0.9, "low"), env), g=0.4, room=0.3)
    d.space(0.9, 7000)


def _latido(d, r):
    for t, g in ((0.02, 1), (0.27, 0.72), (1.02, 1), (1.27, 0.72)):
        d.put(_drive(_drum(88, 44 if g == 1 else 54, 0.3, 0.22, 0.03), 2.4), t, g, room=0.12)
        d.put(_burst(r, 0.07, 0.05, 160, 0.8, "low"), t, g * 0.9)
    d.space(0.45, 900)


def _reloj(d, r):
    for i in range(4):
        t, f = i * 0.5 + 0.004, 1.0 if i % 2 else 0.8
        d.put(_burst(r, 0.02, 0.009, 3600 * f, 2.2), t, 1, 0.12, 0.3)
        d.put(_blip(1750 * f, 0.09, 0.05, WOOD, 0.0008), t, 0.55, 0.12, 0.35)
        d.put(_burst(r, 0.012, 0.006, 2400 * f, 2), t + 0.028, 0.35, 0.12, 0.2)
    d.space(0.4, 6000)


def _sirena_suave(d, r):
    n = d.n
    f = [610 + 170 * v for v in _sine(0.68, n, -1.57)]
    env = _shape(n, (0, 0), (0.7, 1), (2.1, 0.9), (2.95, 0))
    for k, p in ((0.997, -0.35), (1.003, 0.35)):
        d.put(_gain(_filter(_tone([(1, 0.8), (2, 0.3), (3, 0.16), (4, 0.06)], [v * k for v in f], n), 1100, 0.7, "low"), env), g=0.5, pan=p, room=0.8)
    d.space(2.0, 2400)


def _glitch(d, r):
    t = 0.0
    while t < 0.5:
        s = r.choice((0.018, 0.03, 0.045, 0.06))
        n, kind, p = _sec(s), r.randrange(3), r.uniform(-0.8, 0.8)
        if kind == 0:  # tono roto en escalones
            x = _tone([(h, 0.7 / h) for h in range(1, 12, 2)], r.choice((180, 420, 940, 1870)), n)
        elif kind == 1:  # ruido con pocas muestras
            k = r.choice((6, 14, 30))
            x = [v for v in _noise(r, n // k + 1) for _ in range(k)][:n]
        else:
            x = _sine(_glide(n, (0, r.uniform(1500, 5000)), (s, r.uniform(90, 600))), n)
        for j in range(r.choice((1, 1, 2, 3))):  # tartamudeo
            d.put(_gain(x, _shape(n, (0, 0), (0.001, 1), (s - 0.002, 0.9), (s, 0))), t, r.uniform(0.5, 1), p, 0.1)
            t += s
        t += r.choice((0, 0.012, 0.03))
    d.space(0.25)


def _estatica(d, r):
    n = d.n
    for side in (d.l, d.r):
        x = _high(_filter(_noise(r, n), 4800, 0.4), 500)
        side[:] = _gain(x, _shape(n, (0, 0), (0.03, 0.8), *[(0.08 + i * 0.07, r.uniform(0.45, 1)) for i in range(19)], (1.47, 0)))
    for _ in range(40):
        d.put(_burst(r, 0.006, 0.003, r.uniform(1800, 7000), 1.2), r.uniform(0.03, 1.42), r.uniform(0.3, 1.0), r.uniform(-0.7, 0.7))
    d.put(_gain(_tone([(1, 0.5), (2, 0.4), (3, 0.2), (5, 0.1)], 100, n), _shape(n, (0, 0), (0.05, 1), (1.4, 1), (1.47, 0))), g=0.1)


# --- divertidos ---
def _salto(d, r):
    n = _sec(0.33)
    x = _tone([(1, 0.9), (2, 0.2), (3, 0.16), (5, 0.05)], _glide(n, (0, 210), (0.07, 300), (0.32, 920)), n)
    d.put(_gain(x, _shape(n, (0, 0), (0.008, 1), (0.16, 0.7), (0.33, 0))), room=0.15)
    d.space(0.25)


def _muelle(d, r):
    n = _sec(0.85)
    k = math.exp(-1 / (0.28 * _rate))
    wob = _gain(_sine([26 - 12 * i / n for i in range(n)], n), list(accumulate(repeat(k, n - 1), mul, initial=1.0)))
    f = [(300 + 150 * i / n) * (1 + 0.42 * w) for i, w in enumerate(wob)]
    x = _tone([(1, 0.8), (2, 0.35), (3, 0.3), (4, 0.12), (6, 0.08)], f, n)
    d.put(_gain(x, _shape(n, (0, 0), (0.004, 1), (0.25, 0.6), (0.84, 0))), room=0.25)
    d.put(_burst(r, 0.02, 0.01, 2200, 1.5), 0, 0.5)
    d.space(0.35, 6000)


def _silbato(d, r):
    n = _sec(0.86)
    f = [v * (1 + 0.012 * w) for v, w in zip(_glide(n, (0, 620), (0.38, 1750), (0.5, 1650), (0.86, 480)), _sine(6.5, n))]
    env = _shape(n, (0, 0), (0.03, 1), (0.6, 0.85), (0.86, 0))
    d.put(_gain(_tone([(1, 0.9), (2, 0.1), (3, 0.06)], f, n), env), g=0.7, room=0.3)
    d.put(_gain(_filter(_noise(r, n), f, 6), env), g=0.5, room=0.3)
    d.space(0.5, 6500)


def _tambores(d, r):
    low, mid, top = _drum(150, 78, 0.5, 0.42, 0.03, 0.3), _drum(230, 128, 0.36, 0.28, 0.022, 0.3), _drum(420, 240, 0.2, 0.14, 0.015, 0.3)
    skin = _burst(r, 0.05, 0.03, 1500, 0.7)
    for i, k in enumerate("L.tTm.tTL.mtLtMM"):
        if k != ".":
            x, p, g = {"L": (low, 0, 1), "M": (mid, -0.35, 1), "m": (mid, -0.35, 0.6), "T": (top, 0.4, 0.9), "t": (top, 0.4, 0.5)}[k]
            t = i * 0.11 + r.uniform(0, 0.006)
            d.put(x, t, g * 0.8, p, 0.35)
            d.put(skin, t, g * 0.4, p, 0.4)
    d.space(0.7, 5000)


def _redoble(d, r):
    skin = _gain(_drum(260, 185, 0.11, 0.09, 0.012), 0.5)
    snares = [list(map(add, _burst(r, 0.11, 0.09, 3300, 0.5), skin)) for _ in range(4)]
    n = 44
    for i in range(n):
        g = 0.22 + 0.6 * (i / n) ** 1.7
        t = i * 0.0385 + r.uniform(0, 0.004)
        d.put(snares[i % 4], t, g * r.uniform(0.85, 1.05), 0.12 if i % 2 else -0.12, 0.25)
    d.put(_drive(_drum(170, 58, 0.5, 0.45, 0.03, 0.4), 2), 1.74, 0.9, room=0.2)
    m = _sec(0.74)
    a, b = (_high(_gain(_noise(r, m), _decay(m, 0.85)), 4200) for _ in range(2))
    d.wide(a, b, 1.74, 0.5, 0.4)
    d.space(0.7, 7000)


def _ta_da(d, r):
    def brass(f, seconds, t, g, p):
        n = _sec(seconds)
        vib = [f * (1 + 0.004 * min(1, i / 20000) * v) for i, v in enumerate(_sine(5.4, n))]
        env = _shape(n, (0, 0), (0.035, 1), (0.12, 0.8), (seconds * 0.7, 0.75), (seconds, 0))
        x = _filter(_tone(_saw(18), vib, n), _shape(n, (0, 500), (0.06, 3600), (0.2, 2300), (seconds, 900)), 0.8, "low")
        d.put(_gain(x, env), t, g, p, 0.45)
    for f, p in ((261.63, -0.3), (329.63, 0.3), (392.0, 0)):
        brass(f, 0.15, 0, 0.4, p)
    for f, p in ((174.61, 0), (349.23, -0.4), (440.0, 0.4), (523.25, -0.15), (698.46, 0.2)):
        brass(f, 1.1, 0.19, 0.34, p)
    for t in (0, 0.19):
        d.put(_drum(170, 82, 0.35, 0.3, 0.03, 0.3), t, 0.5, room=0.3)
    m = _sec(0.9)
    a, b = (_high(_gain(_noise(r, m), _decay(m, 0.9)), 5000) for _ in range(2))
    d.wide(a, b, 0.19, 0.2, 0.3)
    d.space(1.1, 6000)


# --- ambiente: ruido periódico, así el final enlaza con el principio sin corte ---
WARM = 9600


def _bed(d, r, f, q, kind="band", swell=None, half=0):
    """Ruido filtrado que da la vuelta exacta: el filtro se calienta con el final antes de empezar.
    half: veces que se reduce a la mitad la frecuencia de cálculo; f y swell van a esa frecuencia."""
    out, k = [], 2 ** half
    f = [v * k for v in f] if isinstance(f, list) else f * k
    for i in range(2):
        x = _gain(_noise(r, d.n // k), 1 / math.sqrt(k))
        x = _filter(x[-WARM:] + x, f[-WARM:] + f if isinstance(f, list) else f, q, kind)[WARM:]
        x = _gain(x, swell[i]) if swell else x
        for _ in range(half):
            x = _double(x)
        out.append(x)
    return out


def _waves(n, r, lo, hi, *cycles):
    """Movimiento lento y periódico entre lo y hi; cycles son vueltas enteras en todo el sonido."""
    ph = [r.uniform(0, 6.28) for _ in cycles]
    w, size = 2 * math.pi / n * 64, sum(1 / (i + 1) for i in range(len(cycles)))
    pts = [lo + (hi - lo) * (0.5 + 0.5 * sum(math.sin(w * i * c + p) / (k + 1) for k, (c, p) in enumerate(zip(cycles, ph))) / size) for i in range(-(-n // 64) + 1)]
    return [a + (b - a) * j / 64 for a, b in zip(pts, pts[1:]) for j in range(64)][:n]


def _lluvia(d, r):
    a, b = _bed(d, r, 5200, 0.45)
    d.wide(a, b, g=0.55)
    a, b = _bed(d, r, 420, 0.5, half=2)
    d.wide(a, b, g=0.9)
    drops = [_blip(f, 0.03, 0.02, ((1, 1), (1.8, 0.3)), 0.0008) for f in (900, 1300, 1700, 2300, 3100, 4000)]
    for _ in range(420):
        d.put(r.choice(drops), r.uniform(0, 10), 0.05 + 0.5 * r.random() ** 4, r.uniform(-0.9, 0.9))


def _viento(d, r):
    n = d.n // 2
    f = _waves(n, r, 260, 900, 2, 5, 9)
    a, b = _bed(d, r, f, 2.6, swell=[_waves(n, r, 0.25, 1, 2, 3, 7) for _ in range(2)], half=1)
    d.wide(a, b, g=1.4)
    a, b = _bed(d, r, 170, 0.6, "low", [_waves(n, r, 0.4, 1, 1, 3)] * 2, 1)
    d.wide(a, b, g=1.2)
    a, _ = _bed(d, r, [v * 2.9 for v in f], 14, swell=[_waves(n, r, 0, 1, 3, 4)] * 2, half=1)
    d.put(a, g=0.5, pan=0.3)


def _ciudad_noche(d, r):
    n = d.n
    a, b = _bed(d, r, 150, 0.6, "low", [_waves(n // 2, r, 0.65, 1, 1, 3) for _ in range(2)], 1)
    d.wide(a, b, g=1.8)
    a, b = _bed(d, r, 750, 0.4)
    d.wide(a, b, g=0.28)
    for t, p in ((1.2, -1), (5.9, 1)):  # coches que pasan lejos
        m = _sec(3.6)
        x = _gain(_filter(_noise(r, m), _glide(m, (0, 420), (1.7, 900), (3.6, 350)), 0.9), _shape(m, (0, 0), (1.7, 1), (3.6, 0)))
        side = _shape(m, (0, 0.15), (3.6, 0.85))
        a, b = _gain(x, side), [v * (1 - s) for v, s in zip(x, side)]
        d.wide(*((a, b) if p > 0 else (b, a)), t, 0.9)
    m = _sec(1.7)  # una bocina a varias calles
    env = _shape(m, (0, 0), (0.08, 1), (0.5, 0.8), (0.75, 0.12), (1.7, 0))
    for f in (311.13, 392.0):
        d.put(_low(_gain(_tone(_saw(8), f, m), env), 520), 4.2, 0.16, -0.6)
    d.put(_tone([(1, 0.6), (2, 0.5), (3, 0.14), (4, 0.1)], 50, _rate // 50) * 500, g=0.05, pan=0.2)  # zumbido de la red: 500 ciclos justos


def _mar(d, r):
    n = d.n // 2
    env = [_shape(n, (0, 0.16), (at, 1), (at + 0.8, 0.62), (5, 0.16)) * 2 for at in (1.7, 1.9)]
    a, b = _bed(d, r, _shape(n, (0, 420), (1.8, 2100), (5, 420)) * 2, 0.45, swell=env)
    d.wide(a, b, g=1.7)
    a, b = _bed(d, r, 6200, 0.5, swell=[[v * v for v in e] for e in env])
    d.wide(a, b, g=0.35)
    a, b = _bed(d, r, 120, 0.6, "low", half=1)
    d.wide(a, b, g=1.2)


def _fuego(d, r):
    a, b = _bed(d, r, 260, 0.5, "low", [_waves(d.n // 2, r, 0.5, 1, 3, 11, 23) for _ in range(2)], 1)
    d.wide(a, b, g=1.5)
    a, b = _bed(d, r, 2600, 0.4, swell=[_waves(d.n, r, 0.4, 1, 5, 17) for _ in range(2)])
    d.wide(a, b, g=0.13)
    pops = [_drive(_burst(r, 0.02, r.uniform(0.006, 0.02), f, 1.2), 2) for f in (1300, 1900, 2600, 3500, 4800, 6400) for _ in range(2)]
    t = 0.0
    while (t := t + r.expovariate(26)) < 10:  # chasquidos a ráfagas
        d.put(r.choice(pops), t, 0.06 + 1.2 * r.random() ** 3.2, r.uniform(-0.7, 0.7))


# id: (nombre, categoría, duración, descripción, función)
_ALL = {
    "soplo": ("Soplo", "transiciones", 0.8, "Aire que cruza de un oído al otro. Para casi cualquier cambio de plano", _soplo_corto),
    "soplo_grave": ("Soplo grave", "transiciones", 1.2, "Aire pesado y lento. Para cambios de tema o planos grandes", _soplo_grave),
    "barrido": ("Barrido", "transiciones", 1.35, "Sube y se corta de golpe. El corte va en el segundo 0.95", _barrido),
    "corte": ("Corte", "transiciones", 0.35, "Tajo seco y corto. Para cortes rápidos y cambios de texto", _corte),
    "latigo": ("Latigazo", "transiciones", 0.65, "Silba y restalla en el segundo 0.16. Para giros rápidos de cámara", _latigo),
    "golpe": ("Golpe", "golpes", 0.9, "Impacto corto con cuerpo. Para una palabra o un dato que cae", _golpe),
    "golpe_epico": ("Golpe épico", "golpes", 3.0, "Impacto de tráiler con mucha cola. Uno o dos por vídeo", _golpe_epico),
    "bombo": ("Bombo", "golpes", 0.5, "Un solo golpe de bombo, limpio", _bombo),
    "explosion": ("Explosión", "golpes", 3.0, "Estallido con retumbo y cascotes", _explosion),
    "caida": ("Caída de graves", "golpes", 1.8, "Un grave que se hunde. Para quedarse en silencio después", _caida),
    "clic": ("Clic", "interfaz", 0.08, "Clic de ratón", _clic),
    "tecla": ("Tecla", "interfaz", 0.15, "Una pulsación de teclado", _tecla),
    "pop": ("Pop", "interfaz", 0.18, "Burbuja. Para algo que aparece", _pop),
    "aviso": ("Aviso", "interfaz", 1.0, "Dos campanas que suben. Para una notificación", _aviso),
    "mensaje": ("Mensaje", "interfaz", 0.6, "Dos notas rápidas. Para un mensaje que llega", _mensaje),
    "error": ("Error", "interfaz", 0.55, "Dos zumbidos que bajan. Para algo que sale mal", _error),
    "exito": ("Éxito", "interfaz", 1.2, "Cuatro campanas que suben. Para algo conseguido", _exito),
    "moneda": ("Moneda", "interfaz", 0.9, "Dos notas de videojuego. Para dinero, puntos o premios", _moneda),
    "subida": ("Subida", "tension", 3.0, "Crece y corta en el segundo 2.8. Para preparar un golpe", _subida),
    "latido": ("Latido", "tension", 1.8, "Dos latidos de corazón", _latido),
    "reloj": ("Reloj", "tension", 2.0, "Cuatro tictacs, uno cada medio segundo", _reloj),
    "sirena_suave": ("Sirena lejana", "tension", 3.0, "Dos vueltas de sirena a lo lejos", _sirena_suave),
    "glitch": ("Glitch", "tension", 0.7, "Fallo digital a trozos. Para errores y cortes de señal", _glitch),
    "estatica": ("Estática", "tension", 1.5, "Televisión sin señal", _estatica),
    "salto": ("Salto", "divertidos", 0.4, "Salto de videojuego", _salto),
    "muelle": ("Muelle", "divertidos", 0.95, "Boing. Para rebotes y meteduras de pata", _muelle),
    "silbato": ("Silbato", "divertidos", 1.0, "Silbato de émbolo que sube y baja", _silbato),
    "tambores": ("Tambores", "divertidos", 2.2, "Un compás de tambores con ritmo", _tambores),
    "redoble": ("Redoble", "divertidos", 2.5, "Redoble que crece y remata en el segundo 1.74", _redoble),
    "ta_da": ("Tachán", "divertidos", 1.7, "Metales de presentación. Para enseñar el resultado", _ta_da),
    "lluvia": ("Lluvia", "ambiente", 10.0, "Lluvia constante con gotas cerca. Se repite sin corte", _lluvia),
    "viento": ("Viento", "ambiente", 10.0, "Viento que silba y cambia. Se repite sin corte", _viento),
    "ciudad_noche": ("Ciudad de noche", "ambiente", 10.0, "Rumor de ciudad, coches lejos y una bocina. Se repite sin corte", _ciudad_noche),
    "mar": ("Mar", "ambiente", 10.0, "Dos olas que rompen. Se repite sin corte", _mar),
    "fuego": ("Fuego", "ambiente", 10.0, "Hoguera con chasquidos. Se repite sin corte", _fuego),
}
_DARK = {"soplo_grave", "subida", "golpe_epico", "explosion", "caida", "latido", "sirena_suave", "error", "ta_da", "viento", "ciudad_noche", "mar", "fuego"}
SOUNDS = [{"id": k, "nombre": n, "categoria": c, "duracion": d, "descripcion": t} for k, (n, c, d, t, _) in _ALL.items()]


def sound(sid):
    """Ficha de un sonido; error claro si no existe."""
    if not isinstance(sid, str) or sid not in _ALL:
        raise VSError(f"sonido: no existe «{sid}». Usa uno de: {', '.join(_ALL)}")
    return next(s for s in SOUNDS if s["id"] == sid)


def key(sid):
    """Huella de un sonido: cambia si cambia cómo se genera."""
    sound(sid)
    return fingerprint(["sonido", VERSION_SOUNDS, sid])[:12]


def render(sid, folder):
    """WAV de 48 kHz, estéreo y 16 bits. Se genera una vez y se reutiliza."""
    info, folder = sound(sid), Path(folder)
    dst = folder / f"sonido-{sid}-{key(sid)}.wav"
    if dst.is_file():
        os.utime(dst)
        return dst
    folder.mkdir(parents=True, exist_ok=True)
    global _rate
    with _LOCK:
        _rate = FS // 2 if sid in _DARK else FS
        desk = _Desk(info["duracion"], info["categoria"] == "ambiente")
        _ALL[sid][4](desk, random.Random(f"777-{sid}"))
        data = desk.finish()
        _shape.cache_clear()
    fd, tmp = tempfile.mkstemp(".part", dst.stem, folder)  # si dos procesos lo piden a la vez, cada uno escribe el suyo
    try:
        with os.fdopen(fd, "wb") as f, wave.open(f, "wb") as w:
            w.setparams((2, 2, FS, 0, "NONE", ""))
            w.writeframes(data)
        try:
            os.replace(tmp, dst)
        except PermissionError:  # en Windows falla si otro lo está leyendo: el suyo es idéntico
            if not dst.is_file():
                raise
    finally:
        Path(tmp).unlink(missing_ok=True)
    return dst


# --- efectos para cualquier audio ---
_CROSS = ((0, 1, 1, 1, 1, 1), (1, 0, 1, -1, -1, 1), (1, 1, 0, 1, -1, -1), (1, -1, 1, 0, 1, -1), (1, -1, -1, 1, 0, 1), (1, 1, -1, -1, 1, 0))
_MONO = "pan=stereo|FL=0.5*FL+0.5*FR|FR=0.5*FL+0.5*FR"


def _room(wet, seconds, size=1.0, dark=5000, dry=1.0):
    """Reverberación en una sola cadena: el sonido seco viaja en dos canales de un 7.1 y los ecos en los otros seis,
    que se retrasan y se mezclan entre sí tres veces (más de 200 rebotes por oído)."""
    wets, out = ("FC", "LFE", "BL", "BR", "SL", "SR"), []
    out.append("pan=7.1|FL=FL|FR=FR|" + "|".join(f"{c}={'FL' if i % 2 == 0 else 'FR'}" for i, c in enumerate(wets)))
    out.append(f"highpass=f=220:c={'+'.join(wets)},lowpass=f={dark}:c={'+'.join(wets)}")
    for step in ((3, 11, 23, 37, 53, 71), (1, 17, 41, 61, 89, 113), (5, 31, 73, 109, 157, 211)):
        ms = [t * size for t in step]
        gain = [10 ** (-3 * t / 1000 / seconds) / 5 ** 0.5 for t in ms]
        out.append("adelay=0|0|" + "|".join(f"{round(t * 48)}S" for t in ms))
        out.append("pan=7.1|FL=FL|FR=FR|" + "|".join(f"{c}=" + "".join(f"{'+' if s > 0 else '-'}{g:.4f}*{o}" for o, s, g in zip(wets, row, gain) if s).lstrip("+") for c, row in zip(wets, _CROSS)))
    k = wet / 3 ** 0.5
    out.append(f"pan=stereo|FL={dry}*FL+{k:.4f}*FC+{k:.4f}*BL+{k:.4f}*SL|FR={dry}*FR+{k:.4f}*LFE+{k:.4f}*BR+{k:.4f}*SR")
    return ",".join(out)


def _wobble(f, depth):
    """Ondulación del tono. vibrato empieza con 5 ms de memoria sin limpiar (un chasquido): se quitan."""
    return f"vibrato=f={f}:d={depth},atrim=start_sample=248,asetpts=PTS-STARTPTS"


# id: (nombre, descripción, tono, ritmo, filtros). Tono y ritmo se resuelven juntos al principio de la cadena.
_FX = {
    "eco": ("Eco", "Se repite tres veces, cada vez más bajo", 1, 1, "aecho=1:0.86:280|560|840:0.45|0.22|0.1"),
    "sala": ("Sala", "Como en una habitación grande", 1, 1, _room(0.75, 1.1)),
    "graves": ("Más graves", "Con más cuerpo y pegada", 1, 1, "bass=g=9:f=105:w=0.6,equalizer=f=300:t=q:w=1:g=-2"),
    "brillante": ("Brillante", "Más claro y presente", 1, 1, "highpass=f=90,equalizer=f=3200:t=q:w=0.9:g=3,treble=g=8:f=6000:w=0.6,volume=0.85"),
    "telefono": ("Teléfono", "Llamada con poca calidad", 1, 1, f"{_MONO},highpass=f=420,highpass=f=420,lowpass=f=3000,lowpass=f=3200,acompressor=threshold=-24dB:ratio=6:attack=3:release=60:makeup=3,asoftclip=type=tanh:threshold=0.6"),
    "radio_vieja": ("Radio vieja", "Radio de los años cuarenta, con siseo y chasquidos", 1, 1,
                    f"{_MONO},highpass=f=480,lowpass=f=2400,lowpass=f=2800,{_wobble(0.9, 0.06)},volume=2.4,asoftclip=type=atan:threshold=0.5,"
                    "aeval='val(ch)+0.012*(random(0)-0.5)+0.18*(random(1)-0.5)*gt(random(2),0.9997)':c=same"),
    "robot": ("Robot", "Voz metálica de un solo tono", 1, 1, "afftfilt=real='hypot(re,im)':imag='0':win_size=1024:overlap=0.75,volume=3.6"),
    "voz_grave": ("Voz grave", "Baja el tono sin cambiar la velocidad", 0.78, 1, "bass=g=2:f=140"),
    "voz_aguda": ("Voz aguda", "Sube el tono sin cambiar la velocidad", 1.4, 1, ""),
    "bajo_agua": ("Bajo el agua", "Apagado y ondulante", 1, 1, f"{_wobble(1.7, 0.35)},lowpass=f=520,lowpass=f=620,apulsator=hz=0.35:amount=0.35,volume=2.1"),
    "envolvente": ("Envolvente", "Gira despacio de un oído al otro; se nota con auriculares", 1, 1, f"{_room(0.3, 0.7)},apulsator=mode=sine:hz=0.125:amount=0.9,volume=1.45"),
    "lento": ("Lento", "Más lento y más grave, con ambiente. Dura un 19 % más", 0.84, 0.84, _room(0.5, 1.6)),
    "rapido": ("Rápido", "Más rápido y más agudo. Dura un 18 % menos", 1.22, 1.22, ""),
    "estadio": ("Estadio", "Megafonía en un sitio enorme", 1, 1, f"highpass=f=180,equalizer=f=1800:t=q:w=0.8:g=3,{_room(1.0, 2.8, 2.4, 3400, 0.7)}"),
    "susurro_limpio": ("Limpiar ruido", "Quita el ruido de fondo y acerca la voz baja", 1, 1, "highpass=f=85,afftdn=nr=20:nf=-40:tn=1,acompressor=threshold=-28dB:ratio=2.5:attack=8:release=160:makeup=2.9"),
}
EFFECTS = [{"id": k, "nombre": v[0], "descripcion": v[1]} for k, v in _FX.items()]
_LIMITS = {"velocidad": (0.5, 2, 1.0), "entra": (0, 10, 0.0), "sale": (0, 10, 0.0)}


def check(d, where="audio"):
    """Valida {efectos_audio, velocidad, entra, sale} y lo devuelve completo; un campo que falta o a null usa su valor por defecto."""
    if not isinstance(d, dict):
        raise VSError(f"{where}: tiene que ser un objeto")
    if set(d) - {"efectos_audio", *_LIMITS}:
        raise VSError(f"{where}: campo no implementado: {', '.join(sorted(map(str, set(d) - {'efectos_audio', *_LIMITS})))}. Admite: efectos_audio, {', '.join(_LIMITS)}")
    fx = d.get("efectos_audio")
    fx = [] if fx is None else fx
    if not isinstance(fx, list) or len(fx) > 3:
        raise VSError(f"{where}.efectos_audio: lista de 3 efectos como mucho")
    for e in fx:
        if not isinstance(e, str) or e not in _FX:
            raise VSError(f"{where}.efectos_audio: no existe «{e}». Usa: {', '.join(_FX)}")
    if len(set(fx)) != len(fx):
        raise VSError(f"{where}.efectos_audio: hay un efecto repetido")
    out = {"efectos_audio": list(fx)}
    for k, (a, b, base) in _LIMITS.items():
        v = d.get(k)
        v = base if v is None else v
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not a <= v <= b:
            raise VSError(f"{where}.{k}: número entre {a:g} y {b:g}")
        out[k] = round(float(v), 4)
    return out


def pace(efectos=(), velocidad=1.0):
    """Segundos del original que se gastan por cada segundo que suena (lento, rapido y velocidad cambian la duración)."""
    return math.prod([velocidad, *(_FX[e][3] for e in efectos)])


def filters(efectos=(), velocidad=1.0, entra=0.0, sale=0.0, duracion=None):
    """Cadena de filtros de FFmpeg para una entrada estéreo a 48 kHz. Con 'duracion' (segundos ya en la línea de tiempo) corta
    ahí las colas de eco y sala y funde los bordes; sin ella, las colas suenan enteras. Devuelve 'anull' si no hay nada que hacer."""
    d = check({"efectos_audio": list(efectos), "velocidad": velocidad, "entra": entra, "sale": sale})
    fx = sorted(d["efectos_audio"], key=lambda e: e != "susurro_limpio")  # el ruido se quita antes que nada
    out, tone, speed = [], math.prod(_FX[e][2] for e in fx), pace(fx, d["velocidad"])
    if fx or speed != 1:
        out.append("aformat=sample_fmts=fltp")
    if "susurro_limpio" in fx:
        out.append(_FX[fx.pop(0)][4])
    if tone != 1:
        out.append(f"asetrate={round(FS * tone)},aresample={FS}")
    stretch = speed / tone
    while stretch < 0.5:
        out.append("atempo=0.5")
        stretch /= 0.5
    if abs(stretch - 1) > 1e-4:
        out.append(f"atempo={stretch:.6f}")
    out += [_FX[e][4] for e in fx if _FX[e][4]]
    if d["efectos_audio"]:
        out.append("alimiter=limit=0.95:attack=3:release=60:level=0:latency=1")
    if duracion is not None:  # siempre con un borde mínimo, para que no haya chasquidos
        a, b = (min(max(0.01, d[k]), duracion / 2) for k in ("entra", "sale"))
        out.append(f"atrim=end={duracion:.4f},afade=t=in:d={a:.4f},afade=t=out:st={duracion - b:.4f}:d={b:.4f}")
    elif d["entra"]:
        out.append(f"afade=t=in:d={d['entra']:.4f}")
    if duracion is None and d["sale"]:  # sin saber cuánto dura: se da la vuelta, se funde y se vuelve a girar
        out.append(f"areverse,afade=t=in:d={d['sale']:.4f},areverse")
    return ",".join(out) or "anull"


# --- enganche con el resto: capas, voz y mezcla ---
_TAIL = {"eco": 0.9, "sala": 0.5, "estadio": 1.1, "envolvente": 0.4, "lento": 0.5}  # lo que siguen sonando al acabarse el original
VOICE_FX = [k for k, v in _FX.items() if v[3] == 1]  # la voz no admite los que cambian la duración: se desharían los tiempos


def layer(c, path, mark, rest, room):
    """Lo que la mezcla necesita de una capa con sonido. mark: huella del original; rest: segundos que le quedan; room: hueco en la
    línea de tiempo. Sin efectos devuelve lo mismo que siempre, así la caché ya hecha sirve."""
    fx = {k: c[k] for k in ("efectos_audio", *_LIMITS) if c.get(k) not in (None, []) and c[k] != _LIMITS.get(k, (0, 0, None))[2]}
    loop = c.get("sonido") in _ALL and _ALL[c["sonido"]][1] == "ambiente"
    speed = pace(fx.get("efectos_audio", ()), fx.get("velocidad", 1.0))
    long = room if loop else min(room, rest / speed + max((_TAIL.get(e, 0) for e in fx.get("efectos_audio", ())), default=0))
    out = {"ruta": str(path), "sha256": mark, "ini": c["ini"], "desde": c.get("desde", 0.0), "volumen": c["volumen"], "dur": round(long, 4),
           "apaga": c.get("salida") != "ninguna" and (loop or room < rest / speed - 0.01)}
    return out | ({"audio": fx, "ritmo": round(speed, 6), "v": VERSION_FX} if fx else {}) | ({"repite": round(rest + c.get("desde", 0.0), 4)} if loop else {})


def piece(s):
    """(argumentos de entrada, filtros) de FFmpeg para un sonido hecho con 'layer', antes de colocarlo en su sitio con adelay."""
    fx, read = s.get("audio", {}), s["dur"] * s.get("ritmo", 1)
    off = min(0.3, s["dur"] / 3) if s["apaga"] else min(0.01, s["dur"] / 3)
    args = [*media.SAFE_INPUT, *(["-stream_loop", "-1"] if s.get("repite") else []), "-ss", f"{s['desde'] % s.get('repite', 1e9):.4f}", "-t", f"{read:.4f}", "-i", s["ruta"]]
    chain = f"aresample=48000:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=end={read:.4f},"
    if fx:
        chain += filters(fx.get("efectos_audio", ()), fx.get("velocidad", 1.0), fx.get("entra", 0.0), max(off, fx.get("sale", 0.0)), s["dur"])
    else:
        chain += f"afade=t=in:d=0.01,afade=t=out:st={s['dur'] - off:.4f}:d={off:.4f}"
    return args, f"{chain},volume={s['volumen']:.3f}"


def window(s, a, b):
    """El trozo de ese sonido que cae en [a, b), con los tiempos contados desde a; None si no suena ahí."""
    end = min(s["ini"] + s["dur"], b)
    if s["ini"] >= b or end <= a + 0.03:
        return None
    skip = max(0, a - s["ini"])
    out = {**s, "ini": max(0, s["ini"] - a), "desde": s["desde"] + skip * s.get("ritmo", 1), "dur": round(end - max(a, s["ini"]), 4), "apaga": s["apaga"] and end < b}
    if "audio" in s:  # los fundidos solo valen si caen dentro
        gone = (["entra"] if skip else []) + (["sale"] if s["ini"] + s["dur"] > b else [])
        out["audio"] = {k: v for k, v in s["audio"].items() if k not in gone}
    return out


def check_voice(efectos):
    """Efectos para la voz: los mismos, menos los que cambian la duración."""
    out = check({"efectos_audio": efectos}, "voz")["efectos_audio"]
    if set(out) - set(VOICE_FX):
        raise VSError(f"voz.efectos_audio: la voz no admite lento ni rapido (usa voz.velocidad). Elige de: {', '.join(VOICE_FX)}")
    return out


def treat(src, efectos, folder):
    """Copia de un WAV con efectos ya puestos. Se hace una vez."""
    if not efectos:
        return src
    src = Path(src)
    dst = Path(folder) / f"voz-{fingerprint([VERSION_FX, src.name, list(efectos)])[:20]}.wav"
    if not dst.is_file():
        tmp = dst.with_name(f"{dst.stem}.{os.getpid()}.part.wav")
        try:
            media.run([hw.tool("ffmpeg"), "-v", "error", "-nostdin", "-y", *media.SAFE_INPUT, "-i", str(src), "-af",
                       f"aresample={FS},aformat=channel_layouts=stereo,{filters(efectos)}", "-c:a", "pcm_s16le", str(tmp)], timeout=90)
            os.replace(tmp, dst)
        finally:
            tmp.unlink(missing_ok=True)
    os.utime(dst)
    return dst


# Los mismos de assets/motion/estilos_musica.js, para validar y enseñar la lista: (nombre, descripción, tiempos por minuto que le van bien)
_MUSIC = {
    "ritmo": ("Ritmo", "El de siempre: pop electrónico con bombo a cada tiempo. Vale para casi todo", 120),
    "epica": ("Épica", "Cuerdas insistentes, tambores grandes y metales. Tráileres, retos y grandes anuncios", 100),
    "noche": ("Noche", "Oscura, con bajo que late y notas sueltas con eco. Ciudad de noche, misterio y ambiente Gotham", 90),
    "calma": ("Calma", "Acordes cálidos y notas suaves, casi sin percusión. Explicaciones, naturaleza y mensajes personales", 80),
    "lofi": ("Lo-fi", "Piano eléctrico, ritmo con balanceo y chasquidos de vinilo. Tutoriales, estudio y vídeos tranquilos", 80),
    "trap": ("Trap", "Graves largos que se deslizan, platillos rápidos y campanas. Deportes, moda y vídeos con actitud", 140),
    "retro": ("Retro", "Sintetizadores de los ochenta, bajo que galopa y caja con sala cortada. Coches, neones y nostalgia", 110),
    "ocho_bits": ("8 bits", "Consola antigua: ondas cuadradas y arpegios. Videojuegos, Roblox y retos", 150),
    "electronica": ("Electrónica", "De pista de baile: bombo constante, bajo a contratiempo y acordes que respiran. Tecnología y lanzamientos", 125),
    "suspense": ("Suspense", "Zumbido grave, tictac y cuerdas que tiemblan, sin melodía. Misterios, cuentas atrás y revelaciones", 80),
}
MUSIC = [{"id": k, "nombre": n, "descripcion": t, "bpm": b} for k, (n, t, b) in _MUSIC.items()]


def tempo(style):
    """Tiempos por minuto que le van bien a un estilo."""
    return _MUSIC[style][2]


def check_style(v, where="motion.musica.estilo"):
    if not isinstance(v, str) or v not in _MUSIC:
        raise VSError(f"{where}: usa {', '.join(_MUSIC)}")
    return v


# --- onda ---
def peaks(path, n=400):
    """n picos de 0 a 1 para dibujar la onda. Lee por trozos: la memoria no crece con la duración."""
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 5000:
        raise VSError("onda: pide entre 1 y 5000 puntos")
    step = 480  # sin cambiar la frecuencia: convertirla cuesta más que mirar todas las muestras, y se perderían los agudos
    with tempfile.TemporaryFile() as err:
        p = subprocess.Popen([hw.tool("ffmpeg"), "-v", "error", "-nostdin", *media.SAFE_INPUT, "-i", str(path), "-map", "0:a:0", "-vn", "-sn", "-dn",
                              "-ac", "1", "-f", "s16le", "-"], stdout=subprocess.PIPE, stderr=err, **hw.POPEN_FLAGS)
        fine = []
        try:
            while data := p.stdout.read(step * 2 * 200):  # menos solo al final
                x = array("h", data[:len(data) & ~1])
                if sys.byteorder == "big":
                    x.byteswap()
                fine += [max(max(b), -min(b)) for b in (x[i:i + step] for i in range(0, len(x), step))]
            code = p.wait(timeout=30)
        finally:
            p.kill()
            p.stdout.close()
        err.seek(0)
        log = err.read().decode("utf-8", "replace").strip()
    if code or not fine:
        raise VSError("No se puede leer el sonido: " + (log[-300:] or "el archivo no tiene audio"))
    m = len(fine)
    return [round(min(1.0, max(fine[i * m // n:max(i * m // n + 1, (i + 1) * m // n)]) / 32767), 4) for i in range(n)]
