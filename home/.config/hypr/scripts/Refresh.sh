#!/usr/bin/env bash
# GPL-3.0-or-later. Reload only the services owned by this desktop.
set -euo pipefail
scripts="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts"
"$scripts/ShellStartup.sh" --restart
swaync-client -R -rs --skip-wait >/dev/null 2>&1 || true
"$scripts/RainbowBordersStartup.sh" >/dev/null 2>&1 || true
