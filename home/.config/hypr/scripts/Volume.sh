#!/usr/bin/env bash
# PipeWire changes are displayed by Quickshell's unified OSD.
set -euo pipefail
sink=@DEFAULT_AUDIO_SINK@
source=@DEFAULT_AUDIO_SOURCE@
case ${1:---get} in
  --inc) wpctl set-volume -l 1 "$sink" 5%+ ;;
  --dec) wpctl set-volume "$sink" 5%- ;;
  --inc-precise) wpctl set-volume -l 1 "$sink" 1%+ ;;
  --dec-precise) wpctl set-volume "$sink" 1%- ;;
  --toggle) wpctl set-mute "$sink" toggle ;;
  --toggle-mic) wpctl set-mute "$source" toggle ;;
  --mic-inc) wpctl set-volume -l 1 "$source" 5%+ ;;
  --mic-dec) wpctl set-volume "$source" 5%- ;;
  --get-icon) printf '󰕾\n' ;;
  --get-mic-icon) printf '󰍬\n' ;;
  *) wpctl get-volume "$sink" | awk '{printf "%d\n", $2*100}' ;;
esac
