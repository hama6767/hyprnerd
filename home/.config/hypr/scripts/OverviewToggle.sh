#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
exec qs ipc -p "${XDG_CONFIG_HOME:-$HOME/.config}/quickshell/hyprnerd" call shell panel workspaces
