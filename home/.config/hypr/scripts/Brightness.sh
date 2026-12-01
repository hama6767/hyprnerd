#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
get() { brightnessctl -m | cut -d, -f4 | tr -d '%'; }
case ${1:---get} in
 --inc) current=$(get); next=$(( current + 5 )); (( next > 100 )) && next=100; brightnessctl -q set "${next}%" ;;
 --dec) current=$(get); next=$(( current - 5 )); (( next < 5 )) && next=5; brightnessctl -q set "${next}%" ;;
 *) get; exit ;;
esac
qs ipc -p "${XDG_CONFIG_HOME:-$HOME/.config}/quickshell/hyprnerd" call shell osd '󰃠' "$(get)" '明るさ' >/dev/null 2>&1 || true
