# Escenas 3D

Se dibujan en el mismo lienzo que las demás, sin tarjeta gráfica ni librerías. Van en `motion.escenas` y admiten
`dur`, `destello`, `transicion` y `locucion` como cualquier otra. Traen su propio decorado: tapan el fondo del vídeo (en
`carta` se ve, salvo que sea claro).

| Tipo | Campos (opcionales con ?) | Para qué |
|---|---|---|
| `texto3d` | texto (14), estilo? (`oro`, `neon`, `piedra`, `hielo`), movimiento? (`gira`, `cae`, `vuela`), sub? | Una o dos palabras con volumen: título, giro, remate |
| `cubo` | texto (40), items[2-6] (24) | Una idea por cara; el cubo salta a la siguiente |
| `bloques` | texto (40), accion, escenario, personajes[1-4] (14), colores[1-4]?, sub? | Personajes haciendo algo: gancho, historia, chiste |
| `mundo` | texto (24), escenario, sub? | Vuelo hasta un cartel gigante: presentar un sitio o un juego |
| `ranking3d` | texto (40), items[2-5] (30) | Podio con dos o tres; con cuatro o cinco, listones. Entran del último al primero |
| `carta` | nombre (20), rareza, sub?, objeto?, precio? (12) | Un objeto, premio o personaje |

- **accion:** `corre`, `salta`, `baila` (sigue los ppm de la música), `saluda`, `celebra` (con confeti), `cae` (y se queda sentado).
- **escenario:** `ciudad`, `isla`, `torre` (atardecer), `parkour`, `noche`, `arena`.
- **rareza:** `comun`, `raro`, `epico`, `legendario`. **objeto:** `gema`, `corona`, `espada`, `cofre`, `personaje`; si falta, lo elige la rareza.
- **colores:** uno por personaje: rojo, azul, verde, amarillo, morado, naranja, rosa, turquesa, negro, blanco o `#RRGGBB`.
  Uno mal escrito no da error: se usa el color del tema.
- **cubo:** `"escudo: Seguro"` pone el icono y el texto. Iconos: los de [motion.md](motion.md).
- **ranking3d:** el primero de la lista es el número 1. `"Nombre|dato"` añade un dato. El tamaño indica el puesto, no la cifra.

## Criterio
- De 3 a 5 s. `mundo`, 4 o más: el vuelo ocupa los primeros 2.6 s. `cubo`, 1 s por cara más otro para entrar.
- `texto3d` luce con 2 a 8 letras por línea; con 14 seguidas salen pequeñas. Un espacio permite partir en dos líneas.
- `mundo` se lee mejor con una o dos palabras. Con subtítulos, todo sube solo para dejarles sitio.
- Dos escenas 3D seguidas, sí; con la misma acción y el mismo escenario, no.
- Los personajes son de diseño propio. Para vídeos de Roblox, lee antes [roblox.md](roblox.md).

## Coste medido (Celeron N4120, 1080x1920, por fotograma)
Lo que cada escena añade sobre `lienzo` (dibujo y JPEG, mediana de seis fotogramas, en dos tandas con otros programas abiertos
que cargaban el equipo a ratos): `carta` unos 10 ms, `cubo` 0 a 115, `ranking3d` 60 a 100, `texto3d` 0 a 120, `mundo` 145 a 265,
`bloques` 205 a 270. `mundo` y `bloques` pasan del objetivo de 150 ms; falta medirlas con el equipo libre.
