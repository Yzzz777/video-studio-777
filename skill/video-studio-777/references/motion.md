# Motion graphics

Un plan con `motion` crea un vídeo animado desde cero, con música y efectos propios. No se mezcla con `segmentos`:
son dos tipos de plan. Necesita Chrome, Edge o Chromium.

```json
{
  "preset": "vertical1080p30",
  "motion": {
    "tema": {"fondo": "#06050E", "a": "#8B5CF6", "b": "#22D3EE", "clave": "#FFC93C"},
    "musica": {"bpm": 120, "arranca": 2, "volumen": 1},
    "recursos": {"avatar": "C:/…/foto.png", "fuente": "C:/…/letra.woff2", "fuente_mono": "C:/…/mono.woff2"},
    "escenas": [
      {"tipo": "frase", "dur": 3, "texto": "Una idea.\n**Una pantalla.**"},
      {"tipo": "cierre", "dur": 5, "destello": true, "nombre": "**Marca**"}
    ]
  }
}
```

`**palabra**` la pone en dorado; `\n` cambia de línea. `destello` abre la escena con un flash y un golpe más fuerte.
Cada escena admite además `locucion` (hasta 240 caracteres), y el plan `voz` y `subtitulos`: ver
[voz-y-subtitulos.md](voz-y-subtitulos.md).
`transicion` dice cómo entra la escena; `fondo` y `efectos` cambian lo que hay detrás y encima: ver más abajo.
`musica.arranca` es el número de la escena (desde 0) en la que entra el ritmo; `musica.volumen` va de 0 a 1.5.
Fotos, vídeos, textos sueltos y sonidos encima de las escenas (`capas`) y ajuste de `color`: ver [capas.md](capas.md).

| Tipo | Campos (opcionales con ?) | Para qué |
|---|---|---|
| `perdidas` | texto, total (3-7) | Mensajes que se apagan y caen; queda uno. Problema inicial |
| `aro` | texto, tam? | Un aro de luz se dibuja alrededor de dos o tres palabras. Giro |
| `logo` | nombre, sub? | Punto de luz, átomo y nombre letra a letra |
| `chat` | texto, canal, usuario, pregunta, bot, respuesta[1-4], codigo?, lado? | Panel de chat en perspectiva |
| `rueda` | texto, items[2-7] | Lista que gira; se enciende la fila central |
| `reloj` | centro, unidad?, texto | Esfera que se completa |
| `orbita` | texto, items[3-8] de {icono, nombre} | Iconos en órbita; todos pasan por delante en la escena |
| `numero` | hasta, desde?, antes?, texto | Contador grande |
| `bandas` | palabras[2-6] | Palabras que golpean sobre franjas en diagonal |
| `particulas` | texto (hasta 8 letras), sub? | Puntos que vuelan hasta formar la palabra |
| `terminal` | texto, comando, resultados[1-3], boton? | Comando, resultados y clic en un botón |
| `enlace` | texto, url, destino, aviso | Un escáner descubre a dónde lleva un enlace. Usa dominios `.example` |
| `voz` | texto, sala, personas[2-6], anfitrion?, ajustes[1-4]? | Sala de voz; `anfitrion` lleva el avatar |
| `frase` | texto, sub? | Frase sola con estelas |
| `lista` | texto, items[2-6] | Tarjetas que se van marcando durante la escena |
| `comparacion` | texto, antes, despues, etiquetas[2]? | Dos paneles: el de antes se apaga y el de después se enciende |
| `cita` | texto (hasta 160), autor | Frase de alguien con comillas; la música descansa |
| `cuenta` | desde (3-10), texto | Cuenta atrás y texto final; dura `desde` × 0.4 + 1 s o más |
| `grafico` | texto, datos[2-6] de {nombre, valor}, unidad? | Barras que crecen; se enciende la mayor |
| `lienzo` | ninguno | Solo el fondo, para montar capas encima |
| `cierre` | nombre, sub?, enlace?, firma?, credito? | Final con enlace y firma |

Iconos: enlace, voz, evento, escudo, idioma, lupa, aviso, corazon.

## Formatos
`preset`: `vertical1080p30` y `vertical720p30` (9:16), `1080p30` y `720p30` (16:9), `cuadrado1080p30` (1:1) y `retrato1080p30` (4:5).
Cada escena se recoloca sola: en horizontal el título va a la izquierda y el panel a la derecha; en cuadrado y 4:5 va todo más junto. Las
capas usan fracciones del lienzo: al cambiar de formato revisa su `ancho` y su `y`. Se cambia con `ajustes_del_video` (`formato`) o con
`draft PROYECTO format --preset 1080p30`. Los textos largos agradecen el horizontal; en cuadrado, mejor listas de 4 y no de 6.

## Color
`motion.color`: `brillo`, `contraste`, `saturacion` y `temperatura` (-1 a 1); `sombras`, `medios` y `luces`, cada uno
`{"color": "#1040A0", "fuerza": 0.4}`, tiñen solo esa zona; `vineta`, `grano` y `nitidez` (0 a 1). Azul en sombras y naranja en luces, a 0.3,
da aspecto de cine. `scopes PROYECTO --plan X --at T` devuelve el histograma y el porcentaje recortado.

## Fondos, efectos y transiciones
`motion.fondo` vale para todo el vídeo y `fondo` en una escena manda sobre él: `{"tipo": "ciudad", "intensidad": 0.6}`. La
lista con su descripción sale en `info` y en `tipos_de_escena`.

- **Fondos:** `aurora` (por defecto), `estrellas`, `rejilla`, `ciudad`, `lluvia`, `ondas`, `particulas`, `rayos`, `degradado`,
  `papel` (claro: los textos pasan solos a oscuro), `liso` y `foto`, que además lleva `medio` con una foto importada.
- **Efectos** (`efectos`, hasta 3 por escena): `glitch`, `vhs`, `lluvia`, `chispas`, `humo`, `temblor`, `pulso` y `aberracion`
  (siguen el ritmo de la música), `destellos`, `confeti`, `cine`, `foco`. Afectan también a las capas, nunca a los subtítulos.
- **Transiciones:** `zoom` (por defecto), `barrido`, `apertura`, `glitch`, `cortina`, `giro`, `persiana`, `disolver`, `fogonazo`.

Dos o tres fondos por vídeo como mucho y efectos solo en los momentos fuertes. No repitas transición dos veces seguidas.
`aberracion`, `glitch` y `temblor` cansan si duran: mejor en escenas de 2 o 3 s.

## Verlo al momento
`quick PROYECTO --plan borrador --start 8 --duration 4` deja en `vivo/rapida-<huella>.mp4` ese trozo con sonido, a 288x512 y
15 fotogramas por segundo. No sirve para aprobar: para eso está `preview`. Si la música completa no está hecha compone solo ese trozo,
y si la voz tarda más de 14 s sale sin ella (`"voz": false`) y suena en la siguiente. `quick --warm` va grabando en segundo plano las voces que falten, para que luego no haya que esperarlas.
Medido en un Celeron N4120 libre, 4 s: unos 5 s sin voz nueva, unos 15 si hay que grabarla (Piper tarda 7 solo en arrancar) y menos de 2 repetido.

## Criterio
- Una idea por pantalla, de dos a seis palabras. Escenas de 2 a 5 s que duren un número entero de tiempos
  (a 120 ppm, múltiplos de 0.5 s): así los cortes caen con la música.
- `terminal` y `enlace` necesitan 4 s o más para que se vea el final de su animación.
- No repitas el mismo tipo dos veces seguidas; la variedad es lo que mantiene la atención.
- Empieza por un problema o un dato, no por el nombre del producto.
- Cada cifra y función que aparezca tiene que salir de una fuente del proyecto. Anota la fuente en `notas`.
- De una referencia se toma el ritmo y el tipo de recurso, no sus frases, logotipo ni composiciones exactas.

## Rendimiento medido (Celeron N4120, 4 GB)
- A 1080x1920: 60 s de vídeo en 14 min 53 s con la aplicación abierta (2.2 fotogramas por segundo, 262 MB libres
  como mínimo).
- Al cambiar una escena solo se redibujan los trozos de 4 s que la contienen, si la duración total no cambia de sitio
  a las demás.
