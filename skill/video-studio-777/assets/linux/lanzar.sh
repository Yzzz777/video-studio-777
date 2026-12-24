#!/bin/sh
# Video Studio 777 · ! Yzzzzz — prepara la carpeta de esta persona y abre la aplicación.
APP="$(dirname "$(readlink -f "$0")")"
export VS777_CASA="${XDG_DATA_HOME:-$HOME/.local/share}/video-studio-777"
mkdir -p "$VS777_CASA/motor" "$VS777_CASA/proyectos"
if [ -n "$APPIMAGE" ]; then # la AppImage se monta en una carpeta que desaparece al cerrar: se deja una copia fija por versión
  P="$VS777_CASA/programa"
  if [ "$(cat "$P/version.txt" 2>/dev/null)" != "$(cat "$APP/version.txt")" ]; then
    N="$P.nuevo.$$"; mkdir -p "$N" && cp -a "$APP/." "$N/" || { echo "No hay sitio para preparar Video Studio 777."; exit 1; }
    rm -rf "$P"; mv "$N" "$P"
  fi
  APP="$P"; unset APPIMAGE APPDIR
fi
if [ -d "$APP/lib" ] && ! ldconfig -p 2>/dev/null | grep -q libxkbcommon-x11.so.0; then export LD_LIBRARY_PATH="$APP/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"; fi
export VS777_APP="$APP/lanzar.sh"
ln -sfn "$APP/lanzar.sh" "$VS777_CASA/VideoStudio777"
for p in python ffmpeg; do ln -sfn "$APP/motor/$p" "$VS777_CASA/motor/$p"; done
ln -sfn "$APP/skill" "$VS777_CASA/skill"
case "$1" in
  --conectar) # pone la skill y el MCP en Claude Code
    D="$HOME/.claude/skills/video-studio-777"
    if [ -e "$D" ] && [ ! -f "$D/carpeta.txt" ]; then echo "Ya hay otra skill con ese nombre en $D. No la he tocado."; exit 1; fi
    rm -rf "$D"; mkdir -p "$(dirname "$D")"; cp -r "$APP/skill/video-studio-777" "$D"; printf '%s' "$VS777_CASA" > "$D/carpeta.txt"
    echo "Skill instalada en $D"
    if command -v claude >/dev/null; then claude mcp remove --scope user video-studio-777 >/dev/null 2>&1; claude mcp add --scope user video-studio-777 -- "$APP/lanzar.sh" --mcp && echo "Conexión MCP lista. Abre una sesión nueva de Claude Code."
    else echo "Claude Code no está instalado; cuando lo esté, repite: video-studio-777 --conectar"; fi ;;
  --desconectar)
    D="$HOME/.claude/skills/video-studio-777"; [ -f "$D/carpeta.txt" ] && rm -rf "$D" && echo "Skill quitada."
    command -v claude >/dev/null && claude mcp remove --scope user video-studio-777
    echo "Tus proyectos siguen en $VS777_CASA" ;;
  --mcp) exec "$APP/motor/python/bin/python3" "$APP/skill/video-studio-777/scripts/mcp_server.py" ;;
  --motor) shift; exec "$APP/motor/python/bin/python3" "$APP/skill/video-studio-777/scripts/vs777.py" "$@" ;;
  *) exec "$APP/VideoStudio777" "$@" ;;
esac
