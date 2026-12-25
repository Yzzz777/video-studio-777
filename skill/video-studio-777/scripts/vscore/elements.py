"""Elementos para poner encima del vídeo: formas, pegatinas, máscaras, mezclas y texto animado. El dibujo está en assets/motion/elementos.js."""
import re

from . import VSError

# id: (nombre, descripción, categoría, alto por defecto en partes del ancho)
SHAPES = {
    "rectangulo": ("Rectángulo", "Caja de esquinas suaves para resaltar o tapar", "Básicas", 0.6),
    "circulo": ("Círculo", "Círculo u óvalo", "Básicas", 1),
    "linea": ("Línea", "Raya recta para separar", "Líneas", 0.06),
    "flecha": ("Flecha", "Señala hacia la derecha; gírala con giro", "Líneas", 0.42),
    "estrella": ("Estrella", "Cinco puntas redondeadas", "Básicas", 0.96),
    "corazon": ("Corazón", "Corazón lleno o en contorno", "Básicas", 0.9),
    "bocadillo": ("Bocadillo", "Globo de diálogo con pico", "Mensajes", 0.68),
    "marco": ("Marco", "Borde que rodea una zona", "Mensajes", 1.2),
    "subrayado": ("Subrayado", "Doble trazo a mano debajo de una palabra", "Marcador", 0.1),
    "resalte": ("Resalte", "Pasada de rotulador; ponla con mezcla multiplicar o detrás", "Marcador", 0.2),
    "corchetes": ("Corchetes", "Cuatro esquinas de visor para encuadrar", "Marcador", 1),
    "onda": ("Onda", "Línea ondulada", "Líneas", 0.16),
    "tiza": ("Tiza", "Garabato en zigzag, hecho a mano; con trazo se dibuja solo", "Marcador", 0.3),
    "rafaga": ("Ráfaga", "Trazos de tiza que salen del centro, para rodear algo", "Marcador", 1),
    "estallido": ("Estallido", "Explosión de cómic para un aviso", "Mensajes", 0.86),
    "cinta": ("Cinta", "Banda con las puntas dobladas para un título", "Mensajes", 0.26),
}
LINES = {"linea", "flecha", "marco", "subrayado", "corchetes", "onda", "tiza", "rafaga"}  # se dibujan a trazo; no tienen relleno
# id: (nombre, descripción, categoría, texto por defecto o None si no lleva)
STICKERS = {
    "fuego": ("Fuego", "Llama que baila", "Reacciones", None),
    "estrella": ("Estrella", "Estrella que brilla", "Reacciones", None),
    "corazon": ("Corazón", "Corazón que late", "Reacciones", None),
    "risa": ("Risa", "Cara que se parte de risa", "Caras", None),
    "sorpresa": ("Sorpresa", "Cara con la boca abierta", "Caras", None),
    "enfado": ("Enfado", "Cara roja que tiembla", "Caras", None),
    "llorar": ("Llorar", "Cara con lágrimas", "Caras", None),
    "pulgar_arriba": ("Pulgar arriba", "Mano que aprueba", "Reacciones", None),
    "aplauso": ("Aplauso", "Dos manos que aplauden", "Reacciones", None),
    "corona": ("Corona", "Corona con piedras", "Premios", None),
    "trofeo": ("Trofeo", "Copa con destellos", "Premios", None),
    "rayo": ("Rayo", "Rayo que parpadea", "Objetos", None),
    "cohete": ("Cohete", "Despega con su llama", "Objetos", None),
    "bombilla": ("Bombilla", "Idea que se enciende", "Objetos", None),
    "lupa": ("Lupa", "Busca de lado a lado", "Objetos", None),
    "candado": ("Candado", "Candado que se cierra", "Objetos", None),
    "campana": ("Campana", "Campana que suena", "Avisos", None),
    "megafono": ("Megáfono", "Anuncio con ondas", "Avisos", None),
    "calendario": ("Calendario", "Hoja con el día que escribas", "Objetos", "24"),
    "reloj": ("Reloj", "Reloj en marcha", "Objetos", None),
    "dinero": ("Dinero", "Billete con monedas", "Objetos", None),
    "regalo": ("Regalo", "Caja que se abre un poco", "Premios", None),
    "globo": ("Globo", "Globo que flota", "Premios", None),
    "confeti": ("Confeti", "Cono de fiesta", "Premios", None),
    "check": ("Correcto", "Marca de bien", "Avisos", None),
    "equis": ("Incorrecto", "Marca de mal", "Avisos", None),
    "exclamacion": ("Exclamación", "Triángulo de aviso", "Avisos", None),
    "pregunta": ("Pregunta", "Signo de duda", "Avisos", None),
    "flecha_curva": ("Flecha curva", "Señala dando la vuelta", "Avisos", None),
    "clic": ("Clic", "Puntero que pulsa", "Avisos", None),
    "suscribete": ("Suscríbete", "Botón que se pulsa, con tu texto", "Botones", "Suscríbete"),
    "nuevo": ("Nuevo", "Sello dentado con tu texto", "Botones", "Nuevo"),
    "oferta": ("Oferta", "Etiqueta de precio con tu texto", "Botones", "Oferta"),
    "directo": ("Directo", "Cartel con punto que parpadea", "Botones", "En directo"),
    "murcielago": ("Murciélago", "Vuela batiendo las alas", "Noche", None),
    "luna": ("Luna", "Luna con estrellas", "Noche", None),
    "mando": ("Mando", "Mando de juego que vibra", "Juegos", None),
    "bloque": ("Bloque", "Cubo de colores que gira y bota", "Juegos", None),
    "teclado": ("Tecla", "Tecla que se pulsa, con tu letra", "Juegos", "W"),
    "wifi": ("Wifi", "Señal que sube", "Objetos", None),
}
MASKS = {
    "circulo": ("Círculo", "Recorta en redondo"), "rectangulo": ("Rectángulo", "Esquinas suaves"), "estrella": ("Estrella", "Recorta en estrella"),
    "corazon": ("Corazón", "Recorta en corazón"), "bocadillo": ("Bocadillo", "Globo de diálogo"), "diagonal": ("Diagonal", "Lados inclinados"),
    "tira": ("Tira de papel", "Banda ancha con los bordes rasgados"),
}
SQUARE = {"circulo", "estrella", "corazon"}  # máscaras que recortan un cuadrado del centro
BLENDS = {
    "normal": ("Normal", "Tapa lo de abajo"), "pantalla": ("Pantalla", "Aclara: el negro desaparece. Para luces y humo"),
    "multiplicar": ("Multiplicar", "Oscurece: el blanco desaparece. Para rotulador y sombras"), "superponer": ("Superponer", "Más contraste con los colores de abajo"),
    "luz": ("Luz", "Suma brillo, como un foco"), "diferencia": ("Diferencia", "Invierte los colores de abajo"),
}
TEXT_FX = {
    "ninguna": ("Ninguna", "El texto entra entero"), "maquina": ("Máquina", "Letra a letra con cursor"), "palabra": ("Palabra a palabra", "Cada palabra sube y aparece"),
    "letra": ("Letra a letra", "Las letras crecen una tras otra"), "onda": ("Onda", "Las letras suben y bajan sin parar"), "rebote": ("Rebote", "Las letras caen y rebotan"),
    "brillo": ("Brillo", "Un reflejo cruza el texto cada poco"), "contorno": ("Contorno", "Se dibuja el borde y luego se rellena"), "tachado": ("Tachado", "Una raya tacha el texto"),
}
FONTS = {"normal": ("Normal", "La letra del vídeo"), "fina": ("Fina", "Trazo delgado"), "negrita": ("Negrita", "Trazo muy grueso"), "mono": ("Mono", "Ancho fijo, de código"),
         "serif": ("Con remates", "Como la de un libro o una revista"), "cursiva": ("Cursiva", "Con remates, ligera e inclinada"), "condensada": ("Condensada", "Estrecha y alta, para titulares")}

VISUAL = ("mezcla",)
TYPES = {"forma": ("figura", "color", "borde", "relleno", "alto", "trazo", *VISUAL), "pegatina": ("pegatina", "color", "texto", "anima", *VISUAL)}
EXTRA = {"texto": ("anima_texto", "letra", *VISUAL), "imagen": ("mascara", "suave", "troquel", *VISUAL), "video": ("mascara", "suave", *VISUAL)}


def _pick(v, d, where):
    if not isinstance(v, str) or v not in d:
        raise VSError(f"{where}: usa {', '.join(d)}")
    return v


def _color(v, where):
    if not isinstance(v, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", v):
        raise VSError(f"{where}: color #RRGGBB")
    return v


def _num(v, a, b, where):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not a <= v <= b:
        raise VSError(f"{where}: número entre {a:g} y {b:g}")
    return round(float(v), 4)


def _flag(v, where):
    if not isinstance(v, bool):
        raise VSError(f"{where}: true o false")
    return v


def check(c, w="capa"):
    """Campos propios de un elemento, ya comprobados. layers.check los suma a los comunes (sitio, tiempo, entrada, claves)."""
    kind, out = c["tipo"], {}
    c = {k: v for k, v in c.items() if v is not None}
    if kind == "forma":
        if "figura" not in c:
            raise VSError(f"{w}.figura: falta. Usa {', '.join(SHAPES)}")
        f = out["figura"] = _pick(c["figura"], SHAPES, f"{w}.figura")
        out["alto"] = _num(c.get("alto", SHAPES[f][3]), 0.02, 3, f"{w}.alto")
        out["relleno"] = _flag(c.get("relleno", f not in LINES), f"{w}.relleno")
        if out["relleno"] and f in LINES:
            raise VSError(f"{w}.relleno: {f} se dibuja a trazo y no lleva relleno")
        out["trazo"] = _flag(c.get("trazo", False), f"{w}.trazo")
        if "borde" in c:
            b = c["borde"]
            if not isinstance(b, dict) or set(b) - {"color", "grosor"}:
                raise VSError(f"{w}.borde: usa color y grosor")
            out["borde"] = {"grosor": _num(b.get("grosor", 10), 1, 60, f"{w}.borde.grosor"), **({"color": _color(b["color"], f"{w}.borde.color")} if "color" in b else {})}
    elif kind == "pegatina":
        if "pegatina" not in c:
            raise VSError(f"{w}.pegatina: falta. Usa {', '.join(STICKERS)}")
        p = out["pegatina"] = _pick(c["pegatina"], STICKERS, f"{w}.pegatina")
        out["anima"] = _flag(c.get("anima", True), f"{w}.anima")
        base = STICKERS[p][3]
        if "texto" in c and base is None:
            raise VSError(f"{w}.texto: {p} no lleva texto. Sí: {', '.join(k for k, v in STICKERS.items() if v[3])}")
        if base:
            t = out["texto"] = c.get("texto", base)
            top = 3 if p in ("calendario", "teclado") else 16
            if not isinstance(t, str) or not t.strip() or "\n" in t or len(t) > top:
                raise VSError(f"{w}.texto: de 1 a {top} caracteres, en una línea")
    elif kind == "texto":
        for k, d in (("anima_texto", TEXT_FX), ("letra", FONTS)):
            if k in c:
                out[k] = _pick(c[k], d, f"{w}.{k}")
    elif kind in ("imagen", "video"):
        if "mascara" in c:
            m = out["mascara"] = _pick(c["mascara"], MASKS, f"{w}.mascara")
            out["suave"] = _num(c.get("suave", 0), 0, 1, f"{w}.suave")
            if c.get("cubre"):
                raise VSError(f"{w}.mascara: no se puede usar con cubre. Quita cubre y pon ancho 1")
            out["forma"] = "circulo" if m in SQUARE else "libre"  # el motor prepara la foto cuadrada o entera según esto
        elif "suave" in c:
            raise VSError(f"{w}.suave: solo se usa con mascara")
        if "troquel" in c:
            out["troquel"] = _num(c["troquel"], 0, 40, f"{w}.troquel")
    if kind in ("forma", "pegatina") and "color" in c:
        out["color"] = _color(c["color"], f"{w}.color")
    if kind != "audio" and "mezcla" in c:
        out["mezcla"] = _pick(c["mezcla"], BLENDS, f"{w}.mezcla")
    return out


def title(c):
    """Nombre corto de una capa para la línea de tiempo."""
    name = SHAPES.get(c.get("figura"), ("",))[0] or STICKERS.get(c.get("pegatina"), ("",))[0]
    return name or c.get("texto", "").replace("**", "") or c.get("medio") or c.get("sonido") or c["tipo"]


def listing(d, group="General"):
    return [{"id": k, "nombre": v[0], "descripcion": v[1], "categoria": v[2] if len(v) > 2 else group} for k, v in d.items()]


def info():
    """Listas para que la aplicación las enseñe."""
    return {"formas": listing(SHAPES), "pegatinas": [{**x, "texto": STICKERS[x["id"]][3]} for x in listing(STICKERS)], "mascaras": listing(MASKS, "Máscaras"),
            "mezclas": listing(BLENDS, "Mezclas"), "textos": listing(TEXT_FX, "Texto"), "letras": listing(FONTS, "Letra")}
