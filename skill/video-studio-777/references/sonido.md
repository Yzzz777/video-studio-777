# Sonido: efectos, música y arreglos de audio

Todo se genera en el equipo: no hay muestras de nadie ni nada que citar. Se ponen como capas de audio en `motion.capas`.

```json
{"id": "c5", "tipo": "audio", "sonido": "soplo", "ini": 2.9, "fin": 3.7, "volumen": 0.8}
{"id": "c6", "tipo": "audio", "sonido": "lluvia", "ini": 0, "fin": 24, "volumen": 0.25, "entra": 1, "sale": 2}
{"id": "c7", "tipo": "audio", "medio": "m3", "ini": 4, "fin": 12, "efectos_audio": ["eco"], "velocidad": 1.0, "entra": 0.5, "sale": 1}
```

`sonido` o `medio`, uno de los dos. `fin` menos `ini` es lo que dura en la línea de tiempo. Los de ambiente se repiten sin corte
hasta `fin`; los demás suenan una vez.

## Qué sonido para cada momento
| Momento | Sonido |
|---|---|
| Cambio de plano | `soplo`; si es de tema, `soplo_grave`; si es muy rápido, `corte` o `latigo` |
| Preparar algo grande | `subida` (corta en 2.8 s) o `barrido` (corta en 0.95 s), y justo después el golpe |
| Cae una palabra o un dato | `golpe`, `bombo`; una vez por vídeo, `golpe_epico` |
| Desastre o broma pesada | `explosion`, `caida` y silencio |
| Aparece un icono o un texto | `pop`, `clic` |
| Se escribe, llega un mensaje | `tecla`, `mensaje`, `aviso` |
| Sale bien, sale mal, dinero | `exito`, `error`, `moneda` |
| Misterio, cuenta atrás | `latido`, `reloj`, `sirena_suave` |
| Fallo, corte de señal | `glitch`, `estatica` |
| Humor | `muelle`, `salto`, `silbato`; para presentar, `redoble`, `tambores`, `ta_da` |
| Lugar | `lluvia`, `viento`, `ciudad_noche`, `mar`, `fuego` |

- Haz coincidir el momento fuerte con la imagen: `soplo` empieza 0.3 s antes del corte; `subida`, 2.8 s antes; `latigo`, 0.16 s
  antes; `redoble` remata en 1.74 s. Los golpes empiezan en el mismo instante.
- Uno por golpe importante. En 30 s, entre 4 y 8 en total; nunca dos a la vez salvo un ambiente debajo.
- Las escenas animadas ya llevan sus sonidos (golpe en cada corte, teclas en `terminal`, notas en `chat`): no los repitas.
- No uses siempre el mismo: dos o tres distintos y repetidos con sentido dan unidad; diez distintos, desorden.

## Volúmenes
Todos salen parecidos de fuerza. Con voz: 0.4 a 0.6; sin voz: 0.7 a 1. Interfaz: 0.4 a 0.7. Ambiente: 0.15 a 0.3 con voz y hasta
0.5 sin ella. La música baja sola mientras suena una capa: un ambiente largo y fuerte la deja tapada todo el rato.

## Arreglos (`efectos_audio`, hasta 3)
En capas de audio y de vídeo, y en la voz (`"voz": {"id": "davefx", "efectos_audio": ["radio_vieja"]}`).

| Para | Usa |
|---|---|
| Una grabación con ruido | `susurro_limpio`, y nada más si no hace falta |
| Voz sin cuerpo o apagada | `graves`, `brillante` |
| Un recuerdo, una llamada, un locutor | `eco` o `sala`, `telefono`, `radio_vieja` |
| Un personaje | `robot`, `voz_grave`, `voz_aguda` |
| Un lugar | `bajo_agua`, `estadio`, `sala` |
| Una canción | `envolvente` (con auriculares), `lento`, `rapido` |

- `velocidad` (0.5 a 2) no cambia el tono; `lento` y `rapido` sí. Los tres son solo para capas de audio: en un vídeo se perdería la
  sincronía, y la voz tiene su propia `voz.velocidad`.
- `entra` y `sale`: fundidos de 0 a 10 s. Para una canción, 0.5 y 1.5.
- Las colas de `eco`, `sala` y `estadio` suenan hasta `fin`: deja 0.5 a 1 s de más en la capa.
- Un efecto que cambia la voz entera cansa: resérvalo para una frase o un personaje.

## Música (`motion.musica.estilo`)
```json
"musica": {"estilo": "noche", "arranca": 2, "volumen": 1}
```
Si no pones `bpm`, cada estilo usa el suyo. Haz que las escenas duren un número entero de tiempos (60 / bpm segundos).

| Estilo | Para | bpm | Un tiempo |
|---|---|---|---|
| `ritmo` | casi todo; el de siempre | 120 | 0.5 s |
| `epica` | tráileres, retos, grandes anuncios | 100 | 0.6 s |
| `noche` | oscuro, misterio, ciudad de noche (Gotham) | 90 | 0.67 s |
| `calma` | explicaciones, naturaleza, mensajes personales | 80 | 0.75 s |
| `lofi` | tutoriales, estudio, vídeos tranquilos | 80 | 0.75 s |
| `trap` | deporte, moda, actitud | 140 | 0.43 s |
| `retro` | coches, neones, años ochenta | 110 | 0.55 s |
| `ocho_bits` | videojuegos, Roblox, retos | 150 | 0.4 s |
| `electronica` | tecnología, lanzamientos | 125 | 0.48 s |
| `suspense` | misterios, cuentas atrás, revelaciones | 80 | 0.75 s |

- Todas empiezan suaves, entran con fuerza en la escena `arranca`, descansan en `frase`, `aro` y `cita`, crecen en la segunda mitad y
  rematan con la última escena. No imitan canciones de nadie.
- Con mucha voz: `lofi`, `calma` o `noche`. Con cortes cada 1-2 s: `electronica`, `trap` u `ocho_bits`.
- Si la persona trae su canción, ponla como capa y deja `musica.volumen` a 0.
