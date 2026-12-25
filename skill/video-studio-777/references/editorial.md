# Estilo editorial, curvas y cortes desde la voz

Para vídeos con aire de revista: papel, tinta y **un solo acento**, frases cortas y cortes que caen en la palabra.

## Colores
Una paleta pone el tema y el fondo a la vez (`ajustes_del_video` con `paleta`, o `motion.tema` y `motion.fondo`):
`gotham` (negro, hueso y amarillo; la de la casa), `editorial` (rojo, crema y negro), `tinta` (la misma de noche), `cobalto`, `ocre`.

Fondos: `crema` (el claro del tema), `carbon` (el oscuro) y `acento`. Altérnalos entre escenas con `fondo`; deja `acento` para una sola, la que tenga que gritar.

## Escenas
Se colocan solas en cualquier formato. `**` marca la palabra del acento; con acento claro sobre papel claro sale como rotulador, para que se lea.

| Tipo | Campos | Para qué |
|---|---|---|
| `titular` | `texto`, y si quieres `sobre`, `pie`, `alinea` (izq, centro, der), `letra` (serif, condensada, normal), `figura` (ninguna, circulo, bloque, arcos, marco, murcielago), `medio`, `forma`, `color` | La frase que manda |
| `recorte` | `texto`, `medio`; opcionales `etiqueta`, `pie`, `forma` (arco, circulo, bloque, sesgo), `letra`, `color` (bn, tinta, natural) | Foto en blanco y negro sobre una figura |
| `fantasma` | `palabra` (hasta 14), `texto`, `pie`, `letra` | Una cifra o palabra gigante detrás |
| `ficha` | `texto`, `items` («nombre\|dato») | Datos en renglones |
| `partida` | `texto`, `otro`, `letra` | Dos ideas opuestas |

- Duración: de 1 a 3 s por escena. Frases de 3 a 9 palabras; si no cabe, son dos escenas.
- **Con voz, cada palabra aparece cuando se dice.** Vale para `locucion` y para una capa de audio o vídeo ya transcrita. Escribe en `texto` las mismas palabras que se oyen.
- Transiciones que mejor van: `corte` casi siempre, `empuje` cada tres o cuatro, `rasgado` una vez, para un giro.
- Efecto `trama`: convierte la escena en foto de periódico. Queda bien con una capa de vídeo que cubra.

## Curvas y desenfoque
En una capa:

```json
{"entrada": "medida", "entra_con": {"dur": 0.5, "desenfoque": 14, "sube": 60, "lado": 0, "escala": 0.9, "curva": "expo"},
 "claves": [{"t": 0, "x": 0.2, "curva": [0.16, 1, 0.3, 1]}, {"t": 1, "x": 0.8, "desenfoque": 0}]}
```

- `curva` son los dos tiradores `[x1, y1, x2, y2]` (x de 0 a 1, y de −1 a 2) o un nombre: suave, expo, lineal, frena, arranca, ambas, rebasa, coge_impulso. En una clave, manda hasta la siguiente.
- `sale_con` hace lo mismo al salir y sigue en el mismo sentido.
- `desenfoque` de 0 a 60 vale fijo o en `claves`.
- En fotos, `troquel` de 0 a 40 pone el borde blanco de una pegatina siguiendo la silueta. Letras nuevas para textos: `serif`, `cursiva`, `condensada`.
- Formas a mano: `tiza` (garabato) y `rafaga` (trazos que rodean algo). Con `trazo: true` se dibujan solas.

## De una grabación a cortes
1. `cutlist PROYECTO m1 --target 45` (o `proponer_cortes`). Devuelve cada frase con su papel (gancho, dato, contraste, paso, llamada, idea, sobra), el motivo y si conviene usarla. No toca ningún plan.
2. Enséñasela a la persona. Mejora tú lo que haga falta: el orden de importancia lo ponen unas reglas sencillas, no entienden el tema.
3. `cutlist-apply PROYECTO m1 --use 1 3 4 8` crea una versión nueva. `--mode editorial`: tarjetas con su voz original. `--mode montaje`: corta el vídeo y pone subtítulos.

Los cortes caen entre palabras, con un respiro de 60 a 100 ms, y cada escena dura fotogramas enteros: la voz no se desplaza.

## Exportar
`export … --fps 60` (el doble de fotogramas: tarda cerca del doble), `--quality ligera|final|alta` o `--mbps 12`.
Varias aprobadas seguidas: `batch PROYECTO --plan v003 v004`.
