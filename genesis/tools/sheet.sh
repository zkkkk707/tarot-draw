#!/bin/bash
# usage: tools/sheet.sh <name> <times> [w h cols]   -> renders frames and tiles them into one contact sheet
set -e; D=/tmp/claude-0/s/686783431346/scratchpad/work/$1; rm -rf "$D"; W=${3:-640}; H=${4:-360}; C=${5:-3}
node "$(dirname "$0")/shot.mjs" "$D" $W $H "$2" ${6:-4} "$7" | grep -v "GL Driver" | grep -v "^/tmp" || true
N=$(ls "$D"/*.png | wc -l); R=$(( (N + C - 1) / C ))
ffmpeg -v error -y -pattern_type glob -i "$D/*.png" -vf "tile=${C}x${R}:padding=4" -frames:v 1 "$D.png" && echo "sheet $D.png ($N frames)"
