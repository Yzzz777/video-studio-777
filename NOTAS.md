**Nuevo en la 0.5.3: busca Claude en todos los discos**

- Si Claude no está en sus carpetas normales, se recorren los discos del equipo hasta encontrarlo. En la aplicación puede tardar hasta dos minutos y solo se hace si hace falta.
- Solo se usa un `claude.exe` con la firma digital de Anthropic, no cualquier archivo con ese nombre.

**Corregido desde la 0.5.2: «No está en este equipo» aunque tengas Claude**

- **Qué pasaba:** el instalador y la aplicación solo buscaban el Claude Code de terminal. Si tenías la aplicación Claude para Windows, que lo lleva dentro, salía «No he encontrado ninguna IA» y no se ponían ni la skill ni la conexión MCP.
- **Ahora** se busca en la aplicación de Claude, en la terminal, en las extensiones de los editores y en los instaladores habituales (npm, WinGet, Scoop, Bun, pnpm, Volta).
- **Si no se encuentra, la conexión queda puesta igualmente:** en Claude Code y en los conectores de la aplicación de Claude, sin tocar el resto de tus ajustes.
- Nuevos botones «Copiar conexión MCP» y «Volver a buscar».
- El MCP funciona en tu equipo y no tiene dirección web (URL). Cómo añadirlo a mano: [instrucciones](https://github.com/Yzzz777/video-studio-777#si-no-aparece-conectado).

**Si te pasaba:** abre el instalador nuevo encima de lo que tienes, cierra Claude del todo y vuelve a abrirlo.

Para actualizar, abre el instalador nuevo. Tus proyectos, voces y estilos se conservan.

| Sistema | Archivo |
|---|---|
| Windows 10 y 11 | `Instalador777.exe` |
| Debian, Ubuntu, Mint | `.deb` |
| Fedora, openSUSE | `.rpm` |
| Otros Linux | `.AppImage` |
| Claude Desktop en Windows | `VideoStudio777.mcpb` |

Hace falta Chrome, Edge o Chromium. Cómo instalarla y conectarla con Claude Code: [instrucciones](https://github.com/Yzzz777/video-studio-777#readme). Web oficial: [jrsystem7777.com](https://jrsystem7777.com).

**Avisos**
- El instalador de Windows todavía no está firmado: puede salir «editor desconocido». Comprueba su huella con `SHA256SUMS-windows`.
- La versión de Linux es nueva. Se ha probado en una máquina virtual; el sonido y las tarjetas gráficas reales todavía no.
