"""Escenas editoriales. Mismo formato que motion.SCENES y motion.EFFECTS; el dibujo está en assets/motion/editorial.js."""
import re
import unicodedata

T = lambda n: ("texto", n)  # noqa: E731

LETTER = ("opcion", "serif", "condensada", "normal")
CROP = ("opcion", "arco", "circulo", "bloque", "sesgo")

SCENES_ED = {
    "titular": {"texto": (T(110), 1), "sobre": (T(50), 0), "pie": (T(50), 0), "alinea": (("opcion", "izq", "centro", "der"), 0), "letra": (LETTER, 0),
                "figura": (("opcion", "ninguna", "circulo", "bloque", "arcos", "marco", "murcielago"), 0), "medio": (("medio",), 0), "forma": (CROP, 0), "color": (("opcion", "bn", "tinta", "natural"), 0)},
    "recorte": {"texto": (T(80), 1), "medio": (("medio",), 1), "etiqueta": (T(20), 0), "pie": (T(44), 0), "forma": (CROP, 0), "letra": (LETTER, 0), "color": (("opcion", "bn", "tinta", "natural"), 0)},
    "fantasma": {"palabra": (T(14), 1), "texto": (T(100), 1), "pie": (T(50), 0), "letra": (LETTER, 0)},
    # items: «nombre|dato» pone el dato a la derecha
    "ficha": {"texto": (T(50), 1), "items": (("lista", 2, 6, 40), 1)},
    "partida": {"texto": (T(70), 1), "otro": (T(70), 1), "letra": (LETTER, 0)},
}

# (nombre, desde, hasta): negativo cuenta desde el final y 0 en 'hasta' llega al final
EFFECTS_ED = {
    "titular": [("palabra a palabra", 0.1, 0)],
    "recorte": [("figura que crece", 0, 0.62), ("foto que se descubre", 0.08, 0.72)],
    "fantasma": [("palabra gigante que pasa", 0, 0)],
    "ficha": [("renglones uno a uno", 0.35, 0)],
    "partida": [("página que se parte", 0, 0.55)],
}


def plain(w):
    """Una palabra sin tildes, signos ni mayúsculas, para comparar lo escrito con lo dicho."""
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in unicodedata.normalize("NFD", w.lower()) if unicodedata.category(c) != "Mn"))


def cues(text, words, start, end):
    """Segundo de la escena en el que se dice cada palabra de 'text'. None si no coincide casi nada con lo que se oye.

    Las palabras escritas que no se dicen se reparten entre las que sí.
    """
    shown = [plain(w) for w in text.replace("**", "").split()]
    heard = [(w[0] - start, plain(w[2])) for w in words if start - 0.05 <= w[0] < end]
    at, k = [None] * len(shown), 0
    for i, s in enumerate(shown):
        j = next((j for j in range(k, len(heard)) if s and heard[j][1] == s), None)
        if j is not None:
            at[i], k = max(0.0, heard[j][0]), j + 1
    known = [i for i, a in enumerate(at) if a is not None]
    if len(known) * 2 < sum(map(bool, shown)):
        return None
    for i, a in enumerate(at):
        if a is None:
            prev, nxt = max((x for x in known if x < i), default=None), min((x for x in known if x > i), default=None)
            if prev is None:
                at[i] = max(0.0, at[nxt] - 0.14 * (nxt - i))
            else:
                at[i] = at[prev] + 0.14 * (i - prev) if nxt is None else at[prev] + (at[nxt] - at[prev]) * (i - prev) / (nxt - prev)
    return [round(a, 3) for a in at]
