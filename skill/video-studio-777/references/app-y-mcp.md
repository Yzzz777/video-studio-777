# Aplicación de Windows, IA y MCP

## La carpeta «Video Studio 777»
`scripts/build_app.py DESTINO` crea o actualiza la carpeta completa: compila `VideoStudio777.exe` con el Rust del
equipo y `Instalador777.exe` con Go, y copia el Python y el FFmpeg que ya haya. Con la aplicación abierta, `--solo-skill` actualiza solo la skill.

```
Video Studio 777/
  VideoStudio777.exe         aplicación nativa (Rust y egui)
  skill/video-studio-777/    esta skill, con una copia de la aplicación en app/
  motor/                     Python, FFmpeg, Piper y Whisper
  voces/  perfiles/          voces instaladas y estilos de la persona
  Instalador777.exe          prepara el equipo y conecta la skill y el MCP con las IA; con --quitar lo deshace
  VideoStudio777.mcpb        extensión para Claude Desktop
```

Usa la carpeta `proyectos` que haya a su lado o, si no hay, la de la carpeta superior.

## El borrador compartido
`borrador.json` es lo que editan a la vez la persona y la IA. Cada cambio se valida y se guarda al momento; las
versiones guardadas no se tocan hasta `draft commit`. Cada paso queda en `vivo/ia.jsonl` con el papel de quien lo
hizo (`agente`), y la aplicación mueve un cursor con ese nombre hasta la escena y el campo cambiados.

Desde Claude Code, sin MCP, usa `vs777.py draft PROYECTO start|show|commit|discard`; para editar escena a escena es
mejor el MCP.

## Archivos que sigue la aplicación
No abre puertos: lee lo que escribe el motor y lanza una lista cerrada de órdenes de `vs777.py`.

| Archivo del proyecto | Contenido |
|---|---|
| `estado.json` | etapa, progreso, momento, ritmo medido, fragmentos, resultado o error |
| `vivo/fotograma.jpg`, `vivo/foto1.jpg`… | último fotograma del render y fotogramas sueltos de `still` |
| `vivo/registro.jsonl`, `vivo/onda.json` | registro y forma de onda |
| `pausa`, `cancelar` | señales de `pause` y `cancel` |

Con menos de 6 GB de RAM la vista previa va a menor resolución y la IA se cierra al minuto de no usarla; la
conversación se retoma sola.

## Chat con IA dentro de la aplicación
Abre el programa oficial de cada IA (Claude Code, Codex, Gemini CLI u OpenCode) con la sesión que la persona tenga
iniciada en él. La aplicación no pide ni guarda contraseñas. Con Claude, la IA solo tiene las herramientas del
estudio y la de repartir trabajo entre `guionista`, `diseno`, `sonido` y `revisor` (`assets/ia/`): ni consola, ni
archivos, ni internet. Probado con Claude Code; las demás conexiones están marcadas como experimentales.

Anthropic no permite ofrecer el inicio de sesión de Claude.ai dentro de productos de terceros. Aquí cada persona
entra en su propio Claude Code, sin modificar. Para vender o distribuir la aplicación hay que revisar antes sus
condiciones comerciales: https://code.claude.com/docs/en/legal-and-compliance

## MCP
`scripts/mcp_server.py`, por entrada y salida estándar.

- Buscar fuera: buscar_imagenes, usar_imagen, mirar_canal. Ver [imagenes-y-canales.md](imagenes-y-canales.md).
- Consultar: listar_proyectos, ver_proyecto, ver_plan, ver_borrador, perfil_de_estilo, tipos_de_escena, listar_voces, progreso, diagnostico.
- Editar: nuevo_proyecto, abrir_borrador, editar_escena, nueva_escena, mover_escena, quitar_escena, nueva_capa, editar_capa, quitar_capa, ajustes_del_video, ajustar_a_la_voz, guardar_version, guardar_montaje.
- Mirar y producir: ver_fotogramas, analizar_video, hacer_prueba, exportar, controlar, abrir_app, manejar_app.

`manejar_app` deja una línea `{n, accion, proyecto, segundo, panel}` en `motor/control.jsonl`, dentro de la carpeta de la
aplicación. Si está cerrada, antes la abre.

Acepta nombres de proyecto, nunca rutas ni órdenes, y no importa archivos. No puede aprobar: solo exporta lo que la
persona haya aprobado. En la aplicación, pulsar Exportar cuenta como su visto bueno.
