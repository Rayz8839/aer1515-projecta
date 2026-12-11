#!/usr/bin/env bash
# Prototype: all sections at 50% as PNG frames (STEP=1 default), encoded to 30/STEP fps MP4 per section, then joined.
# Run blender/make_lite.py and python3 stock_prep.py first: C:\AER1515_Video\blend\proto_lite.blend (1K 8-bit textures; 0.5 s/frame instead of 12 s).
cd "$(dirname "$0")"
R=/mnt/c/AER1515_Video/renders   # local disk only, never OneDrive
ALL=(S1_Motivation S2_Method S3_Eval S4_Gaps S5_Depth S6_Detect S7_Best S8_Refine S9_Conclusion S10_End)
[ $# -gt 0 ] && ALL=("$@")
# JOBS sections render in parallel (one Blender each); the GPU is otherwise idle half the time
printf '%s\n' "${ALL[@]}" | STEP=${STEP:-1} xargs -P "${JOBS:-2}" -I{} bash render_sections.sh 'C:\AER1515_Video\blend\proto_lite.blend' 50 {}
: > /tmp/concat.txt
for s in S1_Motivation S2_Method S3_Eval S4_Gaps S5_Depth S6_Detect S7_Best S8_Refine S9_Conclusion S10_End; do
  d="$R/sections/$s"; n=$(ls "$d"/*.png 2>/dev/null | wc -l)
  if [ "$n" -gt 0 ]; then
    ffmpeg -y -framerate $((30/${STEP:-1})) -pattern_type glob -i "$d/*.png" -c:v libx264 -crf 20 -pix_fmt yuv420p -r 30 "$R/sections/$s.mp4" > "/tmp/enc_$s.log" 2>&1
    python3 overlay_stock.py "$R/sections/$s.mp4" "$s"   # real stock shots (S1), hard cuts at their slots
    echo "file '$R/sections/$s.mp4'" >> /tmp/concat.txt; echo "$s: $n frames encoded"
  else echo "$s: NO FRAMES"; fi
done
ffmpeg -y -f concat -safe 0 -i /tmp/concat.txt -c copy "$R/prototype_${VER:-v1}.mp4" > /tmp/concat.log 2>&1 && echo "PROTOTYPE: $R/prototype_${VER:-v1}.mp4"
