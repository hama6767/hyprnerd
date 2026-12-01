#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
config="${XDG_CONFIG_HOME:-$HOME/.config}"
if qs ipc -p "$config/quickshell/hyprnerd" call shell panel apps >/dev/null 2>&1; then exit 0; fi
"$config/hypr/scripts/ShellStartup.sh" start
exec qs ipc -p "$config/quickshell/hyprnerd" call shell panel apps
