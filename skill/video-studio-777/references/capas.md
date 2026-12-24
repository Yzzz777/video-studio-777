# Capas: fotos, vídeos, textos y sonidos encima de las escenas

Solo en vídeos animados. `motion.capas` es una lista (hasta 40) que se dibuja sobre la escena y debajo de los
subtítulos; la última queda delante. Primero se importa el archivo con `import`: las fotos (PNG, JPG, WebP, 40 MB) y los
sonidos (MP3, WAV, M4A, OGG, FLAC, 200 MB) se copian a `medios/`; los vídeos se usan donde están.

```json
{"id": "c1", "tipo": "imagen", "medio": "m2", "ini": 2, "fin": 5, "y": 0.45, "ancho": 0.8,
 "forma": "redondeada", "sombra": true, "entrada": "zoom", "claves": [{"t": 0, "y": 0.45}, {"t": 2.5, "y": 0.35}]}
```

| Campo | Valores | Por defecto |
|---|---|---|
| `id` | `c1`, `c2`… sin repetir; en el borrador se pone solo | obligatorio |
| `tipo` | `imagen`, `video`, `texto`, `audio` | obligatorio |
| `medio` | `m1`… de la misma clase; no va en `texto` | obligatorio |
| `ini`, `fin` | segundos del vídeo completo; 0.1 s o más, y 60 como mucho en `video` | obligatorio |
| `x`, `y` | centro de la capa, en parte de la pantalla (-0.5 a 1.5); `y` crece hacia abajo | 0.5 |
| `ancho` | parte del ancho de la pantalla (0.03 a 3); el alto sale solo. No afecta a los textos | 0.6 |
| `giro`, `opacidad` | grados (-360 a 360); 0 a 1 | 0, 1 |
| `cubre` | llena la pantalla recortando; ignora `x`, `y`, `ancho` y `forma` | false |
| `movimiento` | se acerca despacio, un 8 % en total | false |
| `forma`, `sombra` | `libre`, `redondeada`, `circulo` (recorta un cuadrado) | `libre`, false |
| `entrada`, `salida` | `ninguna`, `aparece`, `sube`, `zoom`, `rebota`, `gira`, `lateral` | `aparece` |
| `claves` | hasta 20 `{t, x, y, ancho, giro, opacidad}`; `t` en segundos desde `ini` | [] |
| texto: `texto`, `tam`, `color`, `fondo` | 120 caracteres con `**dorado**` y `\n`; 24 a 240; `#RRGGBB`; caja opcional | —, 90, `#FFFFFF`, sin caja |
| video, audio: `desde`, `volumen` | segundo del original; 0 a 1.5 | 0, 1 |
| video: `velocidad`, `alreves` | 0.25 a 4, con el sonido a juego y el mismo tono; `true` lo pasa hacia atrás, en silencio | 1, false |

Entre claves el cambio es suave; un campo que no sale en ninguna clave usa su valor base. Si el vídeo original se acaba
antes que la capa, se queda su último fotograma. Si `fin` pasa del final, la capa se recorta sin dar error. Un sonido
cortado a mitad se apaga en 0.3 s, salvo con `salida: "ninguna"`. La música baja sola mientras suena una capa.

## Criterio
- Para que la foto sea la protagonista usa la escena `lienzo` (solo el fondo) o `cubre` con `movimiento`.
- Los títulos de las escenas suelen estar en y 0.2-0.3 y los subtítulos en 0.83: no los tapes. Zona segura: 0.08 a 0.92.
- Los textos no cambian de línea solos: usa `\n`. Con `tam` 90 caben unas 18 letras por línea.
- Una foto apaisada con `ancho` 0.8-0.9; una vertical, 0.5-0.6. Una o dos capas a la vez, no más.
- Con una canción de la persona, pon `musica.volumen` a 0. Usa solo música y fotos que pueda publicar.
- Mira siempre el resultado con `still` o `ver_fotogramas`, también a mitad de una animación con claves.

## Color
`motion.color`, y `color` en los planes de segmentos: `{brillo, contraste, saturacion, temperatura}` de -1 a 1; 0 no cambia
nada y -1 en saturación es blanco y negro. Se aplica a todo el cuadro menos a los subtítulos. Empieza por 0.1 a 0.3.

## Coste medido (Celeron N4120, 1080x1920, por fotograma)
Una foto con sombra y esquinas redondeadas añade unos 10 ms; con `movimiento` o `cubre`, unos 20; un vídeo, entre 5 y 15 más
la extracción previa de sus fotogramas. El ajuste de color añade unos 110 ms, y la temperatura otros 45.

## Órdenes
`still --no-layers` dibuja solo las escenas. En el borrador, por MCP: `nueva_capa`, `editar_capa` y `quitar_capa`.
Una foto o un sonido no puede ser un segmento de un montaje: para eso están las capas.
