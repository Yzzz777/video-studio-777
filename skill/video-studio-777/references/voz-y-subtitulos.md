# Voces, subtítulos y estilos

## Voces
`vs777.py resources list` enseña las voces, su licencia y si están instaladas. `resources install ID` descarga de la
fuente oficial y comprueba tamaño y SHA-256; pide permiso antes, diciendo qué es y cuánto ocupa. Hace falta también
`motor-voz` (Piper). Todo funciona sin internet una vez instalado.

| id | Voz | Licencia |
|---|---|---|
| `davefx` | España | CC0 |
| `sharvard` | España, hablante `hombre` o `mujer` | CC BY 3.0: citar |
| `ald` | México | Unlicense |
| `daniela` | Argentina, la más pesada | CC BY-SA 4.0: citar |

Si la licencia pide cita, recuérdaselo a la persona al entregar el vídeo; el texto exacto está en `cita`. No se
clonan voces de nadie.

En un plan `motion`: `"voz": {"id": "davefx", "velocidad": 1.05, "volumen": 1.0}` y en cada escena `"locucion"`.
- `[mostrado|dicho]` enseña una cosa y pronuncia otra: `[3.0|tres punto cero]`.
- `fit` alarga las escenas donde no quepa la voz y guarda otra versión. Sin eso, el render se detiene y dice cuáles.
- La música baja sola mientras se habla.
- Los tiempos de cada palabra se estiman a partir de sus fonemas; el desfase habitual es pequeño, pero no son exactos.

## Subtítulos
`"subtitulos": {"estilo": "karaoke|caja|limpio", "palabras": 3, "tam": 66, "posicion": "abajo|centro|arriba"}`

- En planes `motion` salen de la locución. La escena `cierre` no los lleva: taparían el enlace y la firma.
- En vídeos grabados hay que transcribir antes: `transcribe PROYECTO m1` (recurso `subtitulos`, Whisper base, local).
  Revisa el texto con la persona: los nombres propios suelen fallar. Se corrige en `analisis/m1.palabras.json`.
- Al exportar se crean también `.srt` y `.vtt`.

## Estilos
Un perfil guarda inspiración, instrucciones, voz, subtítulos, colores, ritmo y firma. `profiles list|show|use|save`.
Lee el activo (`profiles show`) antes de escribir un vídeo y sigue sus instrucciones. `plan ARCHIVO --profile activo`
completa lo que el plan no diga.

Si la persona dice «inspírate en tal creador», anota en `inspiracion` rasgos concretos (ritmo, tipografía, recursos,
color), no copies sus frases, marca, voz ni composiciones, y guarda el perfil.
