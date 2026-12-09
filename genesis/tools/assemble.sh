#!/bin/bash
# usage: [BITRATE=54M] tools/assemble.sh <segDir> <audioSource> <out.mp4> [crf=17] [fps=60] [extra video filter]
# Joins the rendered segments, encodes H.264 once, and muxes the ORIGINAL audio stream untouched (-c:a copy).
set -e; D="$(cd "$1" && pwd)"; A=$2; O=$3; CRF=${4:-17}; FPS=${5:-60}; VF=${6:-null}
for f in $(ls "$D" | grep -E '^seg_[0-9]+\.mkv$' | sort); do echo "file '$D/$f'"; done > "$D/list.txt"
IN=(-f concat -safe 0 -r $FPS -i "$D/list.txt")
V=(-vf "$VF,scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p" -c:v libx264 -preset slow -profile:v high -bf 2 -g 60
   -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -r $FPS)
if [ -n "$BITRATE" ]; then   # two-pass at a fixed bitrate (e.g. BITRATE=54M) when the file has to fit a size limit
  ffmpeg -v error -y "${IN[@]}" -map 0:v:0 "${V[@]}" -b:v $BITRATE -pass 1 -passlogfile "$D/2pass" -an -f null /dev/null
  ffmpeg -v error -y "${IN[@]}" -i "$A" -map 0:v:0 -map 1:a:0 "${V[@]}" -b:v $BITRATE -pass 2 -passlogfile "$D/2pass" -c:a copy -movflags +faststart "$O"
else
  ffmpeg -v error -y "${IN[@]}" -i "$A" -map 0:v:0 -map 1:a:0 "${V[@]}" -crf $CRF -c:a copy -movflags +faststart "$O"
fi
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames,duration,bit_rate -of compact "$O"; ls -la "$O"
