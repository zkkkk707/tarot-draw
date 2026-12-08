#!/bin/bash
# usage: tools/sheet.sh <name> <times> [w h cols msaa extraQuery]   -> renders frames and tiles them into out/sheets/<name>.png
set -e; ROOT="$(cd "$(dirname "$0")/.." && pwd)"; D="${SHEET_DIR:-$ROOT/out/sheets}/$1"; rm -rf "$D"; mkdir -p "$D"; W=${3:-640}; H=${4:-360}; C=${5:-3}
node "$ROOT/tools/shot.mjs" "$D" $W $H "$2" ${6:-4} "$7" | grep -v "GL Driver" | grep -v "\.png" || true
N=$(ls "$D"/*.png | wc -l); R=$(( (N + C - 1) / C ))
ffmpeg -v error -y -pattern_type glob -i "$D/*.png" -vf "tile=${C}x${R}:padding=4" -frames:v 1 "$D.png" && echo "sheet $D.png ($N frames)"
