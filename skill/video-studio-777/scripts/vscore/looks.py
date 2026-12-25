"""Fondos, efectos y transiciones: qué hay, cómo se llama y cómo se comprueba. El dibujo está en assets/motion/fondos.js y efectos.js."""
from . import VSError, media

BACKGROUNDS = {
    "aurora": ("Aurora", "Luces suaves con los colores del tema y polvo de estrellas. El de siempre"),
    "estrellas": ("Viaje espacial", "Estrellas que pasan a toda velocidad hacia la cámara"),
    "rejilla": ("Rejilla retro", "Suelo de neón en perspectiva que avanza hacia un sol de los ochenta"),
    "ciudad": ("Ciudad de noche", "Rascacielos con ventanas encendidas, luna y murciélagos"),
    "lluvia": ("Lluvia", "Noche azul con lluvia, charcos y algún relámpago lejano"),
    "ondas": ("Ondas", "Olas de color que se mueven despacio en la parte baja"),
    "particulas": ("Motas de luz", "Puntos desenfocados que flotan a distintas distancias"),
    "rayos": ("Rayos de luz", "Haces suaves que giran detrás del texto"),
    "degradado": ("Degradado vivo", "Los colores del tema se mezclan lentamente"),
    "papel": ("Papel", "Claro y con textura; el texto pasa a oscuro"),
    "crema": ("Papel crema", "El color claro del tema, con la mota fina del papel de imprenta"),
    "carbon": ("Papel carbón", "El color oscuro del tema, con la misma mota"),
    "acento": ("Papel de acento", "Todo del color de acento. Para una sola escena que tenga que gritar"),
    "liso": ("Liso", "Solo el color de fondo del tema"),
    "foto": ("Tu foto", "Una foto importada, desenfocada y oscurecida, con movimiento lento"),
}
FX = {
    "glitch": ("Glitch", "Cortes digitales a ráfagas cortas"),
    "trama": ("Trama de imprenta", "Blanco y negro hecho de puntos, como una foto de periódico"),
    "vhs": ("Cinta VHS", "Líneas, temblor y colores de vídeo antiguo"),
    "lluvia": ("Lluvia delante", "Gotas finas por delante de la escena"),
    "chispas": ("Chispas", "Ascuas que suben desde abajo"),
    "humo": ("Humo", "Niebla que se mueve por la parte baja"),
    "temblor": ("Temblor", "La cámara vibra, más fuerte en los golpes"),
    "pulso": ("Pulso", "La imagen late con el ritmo de la música"),
    "destellos": ("Destellos", "Brillos en estrella que aparecen y se apagan"),
    "confeti": ("Confeti", "Papelitos de colores que estallan y caen"),
    "cine": ("Cine", "Franjas negras arriba y abajo"),
    "aberracion": ("Color partido", "El rojo y el azul se separan en cada golpe"),
    "foco": ("Foco", "Una luz sigue el centro y oscurece los bordes"),
}
TRANSITIONS = {
    "zoom": ("Zoom", "Se acerca, se desenfoca y entra la siguiente con un golpe"),
    "barrido": ("Barrido", "Una escena empuja a la otra de lado"),
    "apertura": ("Apertura", "La nueva se abre en círculo"),
    "glitch": ("Glitch", "Las dos escenas se mezclan a tiras con error digital"),
    "cortina": ("Cortina", "La escena se parte en dos y se abre como un telón"),
    "giro": ("Giro", "Un latigazo que gira la cámara"),
    "persiana": ("Persiana", "La nueva aparece por lamas"),
    "disolver": ("Disolver", "Fundido suave de una a otra"),
    "rasgado": ("Papel rasgado", "La escena se rompe como una hoja y deja ver la siguiente"),
    "corte": ("Corte", "Cambia de golpe, sin adornos. El que mejor sigue a la voz"),
    "empuje": ("Empuje", "La nueva sube y empuja a la anterior, con un arrastre corto"),
    "fogonazo": ("Fogonazo", "Un destello blanco tapa el corte"),
}
# Tema y fondo que se ponen juntos. id: (nombre, descripción, tema, fondo)
PALETTES = {
    "gotham": ("Gotham", "Papel negro, letra hueso y el amarillo del murciélago", {"fondo": "#0E1015", "a": "#EFE9DA", "b": "#5C6B8A", "clave": "#F5C518"}, "carbon"),
    "editorial": ("Rojo, crema y negro", "Papel crema, tinta negra y un solo rojo", {"fondo": "#F3EBDD", "a": "#161412", "b": "#8C1C22", "clave": "#D62839"}, "crema"),
    "tinta": ("Negro, crema y rojo", "La misma, de noche: papel negro y letra crema", {"fondo": "#141210", "a": "#F3EBDD", "b": "#A8A196", "clave": "#E5383B"}, "carbon"),
    "cobalto": ("Azul, hueso y negro", "Papel hueso, tinta negra y un azul fuerte", {"fondo": "#EFEDE6", "a": "#12151C", "b": "#5B6472", "clave": "#1F4FD8"}, "crema"),
    "ocre": ("Ocre, vainilla y café", "Cálida y tranquila, con tinta café", {"fondo": "#F5EEDC", "a": "#1D1812", "b": "#7C6A52", "clave": "#B8560A"}, "crema"),
}
BEFORE = {"zoom": 0.28, "barrido": 0.28, "giro": 0.22, "fogonazo": 0.12}  # segundos que la transición empieza antes del corte
BEAT = {"pulso", "aberracion", "temblor"}  # siguen el ritmo de la música


def listing(d):
    return [{"id": k, "nombre": a, "descripcion": b} for k, (a, b) in d.items()]


def check_background(b, project, where="fondo"):
    if not isinstance(b, dict) or set(b) - {"tipo", "intensidad", "medio"}:
        raise VSError(f"{where}: usa tipo, intensidad y, solo para foto, medio")
    kind, x = b.get("tipo"), b.get("intensidad", 0.6)
    if not isinstance(kind, str) or kind not in BACKGROUNDS:
        raise VSError(f"{where}.tipo: usa {', '.join(BACKGROUNDS)}")
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 <= x <= 1:
        raise VSError(f"{where}.intensidad: número entre 0 y 1")
    out = {"tipo": kind, "intensidad": round(float(x), 3)}
    if kind != "foto":
        if b.get("medio") is not None:
            raise VSError(f"{where}.medio: solo se usa con el fondo foto")
        return out
    if not isinstance(b.get("medio"), str):
        raise VSError(f"{where}.medio: falta la foto, por ejemplo m2")
    if project is None:
        raise VSError(f"{where}.medio: hace falta un proyecto con fotos importadas")
    m = project.media(b["medio"])
    if media.kind_of(m) != "imagen":
        raise VSError(f"{where}.medio: {b['medio']} es {media.A_KIND[media.kind_of(m)]}; el fondo necesita una foto")
    return {**out, "medio": b["medio"]}


def check_fx(v, where="efectos"):
    if not isinstance(v, list) or len(v) > 3 or not all(isinstance(x, str) and x in FX for x in v) or len(set(v)) != len(v):
        raise VSError(f"{where}: lista de 3 como mucho, sin repetir, con: {', '.join(FX)}")
    return v


def photos(m, project):
    """Fotos usadas como fondo o dentro de una escena: {medio: (archivo, sha256)}."""
    used = {b["medio"] for b in [m.get("fondo"), *(e.get("fondo") for e in m["escenas"])] if b and b["tipo"] == "foto"}
    used |= {e["medio"] for e in m["escenas"] if e.get("medio")}
    return {mid: (project.check_original(mid), project.media(mid)["sha256"]) for mid in sorted(used)}
