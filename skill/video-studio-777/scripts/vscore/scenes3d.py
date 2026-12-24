"""Escenas con aspecto 3D. Mismo formato que motion.SCENES y motion.EFFECTS; el dibujo está en assets/motion/tresd.js."""
T = lambda n: ("texto", n)  # noqa: E731

STAGES = ("opcion", "ciudad", "isla", "torre", "parkour", "noche", "arena")

SCENES3D = {
    "texto3d": {"texto": (T(14), 1), "estilo": (("opcion", "oro", "neon", "piedra", "hielo"), 0),
                "movimiento": (("opcion", "gira", "cae", "vuela"), 0), "sub": (T(50), 0)},
    # cada cara es un texto; con «icono: texto» lleva también el icono (escudo, voz, lupa…)
    "cubo": {"texto": (T(40), 1), "items": (("lista", 2, 6, 24), 1)},
    "bloques": {"texto": (T(40), 1), "accion": (("opcion", "corre", "salta", "baila", "saluda", "celebra", "cae"), 1),
                "escenario": (STAGES, 1), "personajes": (("lista", 1, 4, 14), 1), "colores": (("lista", 1, 4, 10), 0), "sub": (T(50), 0)},
    "mundo": {"texto": (T(24), 1), "escenario": (STAGES, 1), "sub": (T(50), 0)},
    # items del primero al último; «nombre|dato» añade un dato debajo
    "ranking3d": {"texto": (T(40), 1), "items": (("lista", 2, 5, 30), 1)},
    "carta": {"nombre": (T(20), 1), "sub": (T(50), 0), "rareza": (("opcion", "comun", "raro", "epico", "legendario"), 1),
              "objeto": (("opcion", "gema", "corona", "espada", "cofre", "personaje"), 0), "precio": (T(12), 0)},
}

# (nombre, desde, hasta): negativo cuenta desde el final y 0 en 'hasta' llega al final
EFFECTS3D = {
    "texto3d": [("letras con volumen", 0, 0), ("entrada 3D", 0, 1.2), ("destello que cruza", 1.4, 2.2)],
    "cubo": [("cubo que gira", 0.3, 0), ("golpe al caer", 0.3, 0.8)],
    "bloques": [("personajes de bloques", 0, 0), ("cámara en movimiento", 0, 0), ("título con volumen", 0.05, 0.8)],
    "mundo": [("vuelo de cámara", 0, 0), ("letras con volumen", 0.2, 0)],
    "ranking3d": [("columnas que suben", 0.3, 2), ("confeti", 2, 0)],
    "carta": [("giro de carta", 0, 1.3), ("destello que cruza", 1.5, 2.3), ("partículas", 0.8, 0)],
}
