#!/usr/bin/env bash
# Compatibility entry point: the dock now belongs to the main Quickshell.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
config="${XDG_CONFIG_HOME:-$HOME/.config}/quickshell/hyprnerd"
case ${1:-toggle} in
  --start|start) exec "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts/ShellStartup.sh" ;;
  --restart|restart) exec "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts/ShellStartup.sh" --restart ;;
  --stop|stop) exec python3 -B "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts/ShellState.py" --action setting '{"key":"dock.enabled","value":false}' ;;
  *) exec qs ipc -p "$config" call shell dock ;;
esac
