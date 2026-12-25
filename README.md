# Video Studio 777

Edita y crea vídeos en tu equipo, con tu propia IA. Es una skill para Claude Code, un servidor MCP y una aplicación nativa que comparten el mismo proyecto: lo que cambia la IA lo ves al momento en la línea de tiempo, y al revés.

Web oficial: **[jrsystem7777.com](https://jrsystem7777.com)** · Creado por **¡! Yzzzzz** (SYSTEM 777)

![El editor: código en vivo, registro de agentes, curva de movimiento y cada palabra en la línea de tiempo](fotos/editor.png)

## Qué hace

- **Editor** con línea de tiempo, capas, pegatinas, textos, transiciones, efectos, fondos y sonidos.
- **Curvas y código en vivo:** mueve los tiradores o escribe el plan, y míralo cambiar.
- **Vídeos animados** desde cero, con escenas 2D, 3D y de estilo revista, y con música y sonidos propios.
- **Palabra a palabra:** el texto entra cuando se dice, y la línea de tiempo enseña cada palabra.
- **Cortes propuestos** a partir de una grabación con voz; tú eliges.
- **Formatos** vertical, horizontal, cuadrado y 4:5, a 30 o 60 fps.
- **Voces** en español y subtítulos palabra a palabra, generados en tu equipo.
- **IA con tu propia suscripción:** inicias sesión tú y ves con un cursor lo que toca cada agente.
- **Estilos:** elige uno incluido o crea el tuyo a partir de un creador que te guste.
- **Tus originales no se tocan** y la edición se puede deshacer.

![Cortes propuestos a partir de una grabación](fotos/cortes.png)

![Pantalla de inicio con las plantillas](fotos/inicio.png)

El proceso es local. Solo se usa internet para descargar lo que tú aceptes y para hablar con la IA que elijas.

## Descargar

Todo está en **[Releases](https://github.com/Yzzz777/video-studio-777/releases/latest)**.

| Sistema | Archivo |
|---|---|
| Windows 10 y 11 (64 bits) | `Instalador777.exe` |
| Debian, Ubuntu, Mint | `video-studio-777_VERSION_amd64.deb` |
| Fedora, openSUSE | `video-studio-777-VERSION-1.x86_64.rpm` |
| Otros Linux | `VideoStudio777-VERSION-x86_64.AppImage` |
| Solo la extensión de Claude Desktop (Windows) | `VideoStudio777.mcpb` |

Hace falta Chrome, Edge o Chromium para dibujar las animaciones. Está pensado para funcionar con 4 GB de memoria; con poca memoria, exportar es lento.

## Instalar en Windows

1. Abre `Instalador777.exe`.
2. Elige la carpeta y lo opcional: voces, subtítulos y acceso directo. Antes de descargar nada te enseña la lista.
3. Al terminar se abre la aplicación. La skill y la conexión MCP con Claude quedan puestas.

El instalador **todavía no está firmado**, así que Windows puede avisar de «editor desconocido». Descárgalo solo de aquí o de la web oficial y compara su huella con `SHA256SUMS-windows`:

```powershell
Get-FileHash .\Instalador777.exe
```

## Instalar en Linux

```bash
sudo apt install ./video-studio-777_*_amd64.deb      # Debian, Ubuntu, Mint
sudo dnf install ./video-studio-777-*.x86_64.rpm     # Fedora
chmod +x VideoStudio777-*.AppImage && ./VideoStudio777-*.AppImage   # otros
```

Ábrela desde el menú o con `video-studio-777`. Tus proyectos se guardan en `~/.local/share/video-studio-777/proyectos`.

## Conectar con Claude Code (skill y MCP)

En Windows lo hace el instalador: sirve tanto el Claude Code de terminal como el que trae la aplicación **Claude para Windows**. Después, cierra Claude del todo y vuelve a abrirlo.

### Si no aparece conectado

El MCP funciona dentro de tu equipo, así que **no tiene una dirección web (URL)** que pegar en «Añadir conector personalizado». Usa una de estas formas:

- **La más fácil:** abre Video Studio 777, pulsa «Copiar conexión MCP», pégalo en Claude Code y pídele que la añada.
- **En la aplicación de Claude:** descarga `VideoStudio777.mcpb` de [Releases](https://github.com/Yzzz777/video-studio-777/releases/latest) y ábrelo con Claude.
- **Desde la terminal**, si instalaste en la carpeta por defecto:

```powershell
claude mcp add --scope user video-studio-777 -- "$env:USERPROFILE\Video Studio 777\motor\python\python.exe" "$env:USERPROFILE\Video Studio 777\skill\video-studio-777\scripts\mcp_server.py"
```

Para usar el chat dentro de Video Studio 777 hace falta Claude Code. Si solo tienes la aplicación de Claude, entra una vez en su pestaña **Code** para que lo descargue y pulsa «Volver a buscar»: lo busca en todos los discos.

### En Linux

```bash
video-studio-777 --conectar
```

Con la AppImage, usa `./VideoStudio777-*.AppImage --conectar`. Después abre una sesión nueva y pide, por ejemplo: «hazme un vídeo vertical de 30 segundos presentando mi proyecto».

Otras IA con MCP pueden usar la misma conexión por entrada y salida estándar. En Linux, la orden es `video-studio-777 --mcp`. El servidor solo ofrece una lista cerrada de acciones de edición: no ejecuta órdenes libres.

## Desinstalar

- **Windows:** desde «Aplicaciones instaladas».
- **Linux:** `video-studio-777 --desconectar` y luego `sudo apt remove video-studio-777` o `sudo dnf remove video-studio-777`.

Tus proyectos se conservan.

## Qué hay en este repositorio

| Carpeta | Contenido |
|---|---|
| `skill/video-studio-777` | La skill completa: instrucciones, motor en Python, animaciones y servidor MCP |
| `skill/video-studio-777/assets/app` | Aplicación nativa, en Rust |
| `skill/video-studio-777/assets/instalador` | Instalador de Windows, en Go |
| `skill/video-studio-777/assets/linux` | Lanzador y creación de paquetes de Linux |
| `tests` | Pruebas |

## Privacidad y firma

La aplicación no tiene cuentas, anuncios ni estadísticas de uso, y no envía tus proyectos a ningún sitio por su cuenta.

- [Política de privacidad](PRIVACY.md) (en inglés)
- [Code signing policy](CODE_SIGNING.md): los archivos todavía no llevan certificado de Windows; desde la 0.6.0 llevan un sello de GitHub que prueba que salieron de este código

## Licencia

El código de Video Studio 777 tiene [licencia MIT](LICENSE). Las piezas de otros conservan la suya:

FFmpeg (GPL), Python (PSF), Piper (GPL-3.0), whisper.cpp (MIT), egui (MIT o Apache-2.0) y Material Icons (Apache-2.0). Cada voz tiene su propia licencia y se muestra antes de descargarla.
