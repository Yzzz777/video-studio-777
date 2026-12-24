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
claude_code() { # el de la terminal o el que traen dentro la aplicación de Claude y los editores
  command -v claude && return
  for f in "$HOME/.local/bin/claude" "$HOME/.claude/local/claude" "$HOME/.npm-global/bin/claude" "$HOME/.bun/bin/claude" "$HOME/.volta/bin/claude" /usr/local/bin/claude \
    "$HOME"/.config/Claude/claude-code/*/claude "$HOME"/.config/Claude/claude-code/*/*/claude "$HOME"/.vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude; do
    if [ -f "$f" ] && [ -x "$f" ]; then echo "$f"; return; fi
  done
}
ajustes() { # pone o quita solo nuestra conexión en un archivo de ajustes de Claude, sin tocar lo demás
  "$APP/motor/python/bin/python3" - "$1" "$2" "$APP/lanzar.sh" <<'FIN'
import json, os, sys
que, f, orden = sys.argv[1:]
try:
    d = json.loads(open(f, encoding="utf-8-sig").read() or "{}") if os.path.exists(f) else {}
    m = d.get("mcpServers") or {}
    m.get, d.items
except (ValueError, AttributeError, OSError):
    sys.exit(f"No he tocado {f}: no entiendo su contenido.")
n, x = "video-studio-777", {"command": orden, "args": ["--mcp"]}
if que == "pon":
    m[n] = x
elif (m.get(n) or {}).get("command") == orden:
    del m[n]
else:
    sys.exit(0)
if m:
    d["mcpServers"] = m
else:
    d.pop("mcpServers", None)
t = f + ".vs777"
with os.fdopen(os.open(t, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as g:
    json.dump(d, g, ensure_ascii=False, indent=2)
os.replace(t, f)
FIN
}
case "$1" in
  --conectar) # pone la skill y el MCP en Claude Code
    D="$HOME/.claude/skills/video-studio-777"
    if [ -e "$D" ] && [ ! -f "$D/carpeta.txt" ]; then echo "Ya hay otra skill con ese nombre en $D. No la he tocado."; exit 1; fi
    rm -rf "$D"; mkdir -p "$(dirname "$D")"; cp -r "$APP/skill/video-studio-777" "$D"; printf '%s' "$VS777_CASA" > "$D/carpeta.txt"
    echo "Skill instalada en $D"
    C="$(claude_code)"
    if [ -n "$C" ] && "$C" mcp remove --scope user video-studio-777 >/dev/null 2>&1; [ -n "$C" ] && "$C" mcp add --scope user video-studio-777 -- "$APP/lanzar.sh" --mcp; then echo "Conexión MCP lista. Abre una sesión nueva de Claude Code."
    else ajustes pon "$HOME/.claude.json" && echo "No encuentro el programa de Claude Code. He dejado la conexión apuntada: aparecerá cuando lo abras."; fi
    [ -d "$HOME/.config/Claude" ] && ajustes pon "$HOME/.config/Claude/claude_desktop_config.json" && echo "Conexión puesta en la aplicación de Claude. Ciérrala del todo y vuelve a abrirla."
    exit 0 ;;
  --desconectar)
    D="$HOME/.claude/skills/video-studio-777"; [ -f "$D/carpeta.txt" ] && rm -rf "$D" && echo "Skill quitada."
    C="$(claude_code)"; [ -n "$C" ] && "$C" mcp remove --scope user video-studio-777
    for f in "$HOME/.claude.json" "$HOME/.config/Claude/claude_desktop_config.json"; do [ -f "$f" ] && ajustes quita "$f"; done
    echo "Tus proyectos siguen en $VS777_CASA" ;;
  --mcp) exec "$APP/motor/python/bin/python3" "$APP/skill/video-studio-777/scripts/mcp_server.py" ;;
  --motor) shift; exec "$APP/motor/python/bin/python3" "$APP/skill/video-studio-777/scripts/vs777.py" "$@" ;;
  *) exec "$APP/VideoStudio777" "$@" ;;
esac
