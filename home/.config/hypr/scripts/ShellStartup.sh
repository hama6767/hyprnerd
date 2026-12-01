#!/usr/bin/env bash
# GPL-3.0-or-later. Own only the Hyprnerd bar, leaving overview shells alone.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
config="${XDG_CONFIG_HOME:-$HOME/.config}/quickshell/hyprnerd"
runtime="$XDG_RUNTIME_DIR/hyprnerd"
mkdir -p "$runtime"
exec 8>"$runtime/shell-start.lock"
flock -w 10 8
unset QT_PLUGIN_PATH QT_QPA_PLATFORMTHEME
export QT_STYLE_OVERRIDE=Fusion QS_NO_RELOAD_POPUP=1
if [[ -z ${HYPRLAND_INSTANCE_SIGNATURE:-} ]]; then
  for socket in "$XDG_RUNTIME_DIR"/hypr/*/.socket.sock; do
    [[ -S $socket ]] || continue
    HYPRLAND_INSTANCE_SIGNATURE="$(basename "$(dirname "$socket")")"; export HYPRLAND_INSTANCE_SIGNATURE; break
  done
fi
if [[ -z ${WAYLAND_DISPLAY:-} || ! -S $XDG_RUNTIME_DIR/$WAYLAND_DISPLAY ]]; then
  for socket in "$XDG_RUNTIME_DIR"/wayland-*; do
    [[ -S $socket && $(basename "$socket") =~ ^wayland-[0-9]+$ ]] || continue
    export WAYLAND_DISPLAY="$(basename "$socket")"; break
  done
fi
case ${1:-start} in
  --stop|stop) qs kill -p "$config" 2>/dev/null || true; exit 0 ;;
  --toggle|toggle) qs ipc -p "$config" call shell toggle; exit 0 ;;
  --restart|restart) qs kill -p "$config" 2>/dev/null || true ;;
esac
if ! qs ipc -p "$config" call shell ping >/dev/null 2>&1; then
  qs -d -n -p "$config" --no-color >>"$runtime/shell.log" 2>&1 8>&-
fi
healthy=0
for _ in $(seq 1 40); do
  if qs ipc -p "$config" call shell status 2>/dev/null | python3 -c 'import json,sys; s=json.load(sys.stdin);sys.exit(not(s["online"] and s["screens"]))' 2>/dev/null; then
    healthy=1; break
  fi
  sleep .15
done
if [[ $healthy != 1 ]]; then
  notify-send 'Hyprnerd' 'Quickshellを起動できません。既存のバーを維持しました。' 2>/dev/null || true
  exit 1
fi
# Stop the old renderer only after the new bar has loaded and received state.
if pgrep -u "$(id -u)" -x 'waybar|\.waybar-wrapped' >/dev/null; then
  systemctl --user stop waybar.service 2>/dev/null || true
  pkill -u "$(id -u)" -TERM -x 'waybar|\.waybar-wrapped' 2>/dev/null || true
fi
