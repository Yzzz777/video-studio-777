# Instalar y configurar Video Studio 777

Para cuando la persona diga «instala esta skill», «configúrala para mi PC» o «abre la aplicación» y no esté puesta.
Todo lo hace `Instalador777.exe`. No instales Python, FFmpeg ni voces por tu cuenta ni escribas tú en `.claude`.

Está en la raíz de la carpeta «Video Studio 777» y, dentro de la skill, en `app/`. Funciona en Windows 10 y 11 de 64
bits, sin ser administrador. No está firmado: Windows puede avisar de «editor desconocido». Que decida la persona; no
desactives esa protección.

- **La persona lo hace sola:** doble clic en `Instalador777.exe`. Es una ventana con pasos, como cualquier instalador.
- **Lo haces tú por ella:** sigue estos pasos.

## Pasos para una IA
1. **Mira.** `Instalador777.exe --json`. No cambia nada y termina con código 3, que aquí es lo normal.
2. **Pregunta siempre** el disco y la carpeta, y si quiere acceso directo en el Escritorio. En `pregunta` están los discos
   con su espacio, el recomendado y por qué (`por_que`); propón `carpeta_por_defecto`. Pasa también los avisos: si elige
   un USB, una carpeta de red o un disco casi lleno, dilo, pero decide la persona.
3. **Pregunta de una sola vez lo opcional**: voces, subtítulos, para qué lo usará (`--uso`), estilo (`--estilo`) y si ha
   editado antes (`--nivel`). Las opciones salen en `pregunta`; no las copies de aquí. Si no contesta, sigue sin ellas. Las
   respuestas se quedan en su equipo. Cuenta con sinceridad `que_esperar`, sin añadir cifras tuyas.
4. **Enseña las descargas** de la línea `descargas`: nombre, tamaño, dominio, licencia y total.
5. **Espera su sí.** `--si` es el permiso de la persona, no el tuyo.
6. **Instala.** `Instalador777.exe --json --si --destino "CARPETA"` y lo que haya elegido: `--sin-acceso`,
   `--voces davefx,ald`, `--sin-voces`, `--subtitulos`, `--uso`, `--estilo`, `--nivel`. Puede tardar varios minutos: lánzalo en segundo plano. Si se
   corta, repite la orden y sigue por donde iba.
7. **Da las gracias.** Lee la última línea, di dónde ha quedado y copia el texto de `gracias`. Al terminar se abre la
   aplicación, salvo con `--no-abrir`. La skill y el MCP se ven en una sesión nueva de la IA.

Desde PowerShell termina siempre la orden con `| Out-String`: es un programa de ventana y, si no, PowerShell no espera a
que acabe ni recoge lo que escribe. En bash no hace falta. Otras opciones: `--sin-ia`, `--sin-inicio`, `--comprobar`, `--ayuda`.

## Cómo leer la salida
Con `--json`, cada línea es un objeto con `tipo`:

| tipo | Qué trae |
|---|---|
| `diagnostico` | `que_esperar` y `equipo`: Windows, memoria, perfil (4, 8, 16 o 32 GB), disco, navegador, `visual_c`, IA encontradas |
| `descargas` | `lista`, `total_bytes` y `se_copia` (lo que ya está en el equipo) |
| `paso`, `hecho`, `aviso` | `texto` |
| `progreso` | `bytes`, `total`, `porcentaje` de las descargas |
| `resultado` | siempre la última: `ok`, `codigo`, `carpeta`, `aplicacion`, `cambios`, `avisos`, `mcp`, `gracias`; con `--comprobar`, `falta`; si falla, `error` y `que_hacer` |

Códigos: 0 bien, 1 fallo (haz lo que diga `que_hacer`), 2 opción no válida, 3 falta el sí de la persona.

- `visual_c` en falso: las voces y los subtítulos necesitan Microsoft Visual C++ x64. Dale el enlace oficial del aviso.
- `opencode`: se conecta a mano. Enseña `archivo` y `anadir`, y edítalo solo si te lo pide.
- `mcp`: con `claude` y `claude-escritorio` en `puesto` o `ya estaba`, la conexión está lista. Se busca Claude Code en el PATH, en las
  carpetas habituales, dentro de la aplicación de Claude para Windows en las extensiones de los editores y, por último, en todos los
  discos (solo vale si lleva la firma de Anthropic; hasta 25 segundos). Si no aparece, la
  conexión se apunta en `.claude.json`. Hay que cerrar Claude del todo y volver a abrirlo para verla.
- Aviso de «otra skill con ese nombre»: no la borres; pregunta qué quiere hacer.

## Por MCP
`Instalador777.exe --mcp` habla MCP. En un equipo sin nada ofrece `estado`, `instalar` y `abrir_app`: llama a `instalar`
sin `confirmado`, enseña la lista, haz las preguntas de arriba, espera el sí y repite con `carpeta`, `acceso_directo`, lo que
haya contestado y `confirmado: true`. Si responde `en_marcha`, sigue con `estado`. Al terminar da las gracias; las
herramientas del estudio aparecen en la misma conexión.

## Abrir, actualizar y desinstalar
- **Abrir:** `VideoStudio777.exe` en la `carpeta` del resultado, o `vs777.py app PROYECTO`. La sesión de la IA la inicia
  la persona dentro de la aplicación. No pidas contraseñas ni claves.
- **Actualizar:** ejecuta el instalador nuevo. Solo cambia lo que falte o sea distinto, y nunca vuelve a una versión anterior.
- **Desinstalar:** desde «Aplicaciones instaladas» de Windows, o con `Instalador777.exe --quitar --json`, que enseña lo que
  quitaría; con `--si` lo quita. Se van la aplicación, su motor, la skill, el MCP y los accesos, solo si los puso él. Se
  quedan los proyectos, las voces y los estilos. Borrarlos solo se puede en la ventana, y lo decide la persona.
