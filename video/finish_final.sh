#!/usr/bin/env bash
# Final assembly from the rendered PNGs (renders/final/<S>/): light temporal denoise (Cycles 8 spp shimmer) + grade + vignette
# (timing/grade_filter.txt), stock overlays (half-frame pairs supported), per-section review files with VO, then the film.
#   bash video/finish_final.sh [scene ...]        (no args: all sections, then the film)
cd "$(dirname "$0")"
F=/mnt/c/AER1515_Video/renders/final; REV=/mnt/c/AER1515_Video/review
G="hqdn3d=0:0:6:6,$(cat timing/grade_filter.txt)"
ALL=(S1_Motivation S2_Method S3_Eval S4_Gaps S5_Depth S6_Detect S7_Best S8_Refine S9_Conclusion S10_End)
FLASH="S4_Gaps S10_End"   # sections whose Cycles frames have one-frame background flashes: per-pixel 3-frame temporal median
SEL=("${@:-${ALL[@]}}")
enc() {
  local s=$1 n want
  n=$(ls "$F/$s"/*.png 2>/dev/null | wc -l); want=$(python3 -c "import json;print(json.load(open('timing/$s.json'))['length'])")
  [ "$n" -ne "$want" ] && { echo "$s: $n/$want frames, skipped"; touch /tmp/finish_incomplete; return; }
  local vf="$G"; [[ " $FLASH " == *" $s "* ]] && vf="tmedian=radius=1,$G"   # v7: one-frame render flashes (fix_flashes.py found them)
  ffmpeg -y -loglevel error -framerate 30 -pattern_type glob -i "$F/$s/*.png" -vf "$vf" -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -r 30 "$F/$s.mp4"
  python3 overlay_stock.py "$F/$s.mp4" "$s" > /dev/null
  a=$(python3 -c "import json;print(json.load(open('timing/$s.json')).get('audio_file',''))")
  if [ -n "$a" ]; then aw="/mnt/c/${a:3}"; aw="${aw//\\//}"
    ffmpeg -y -loglevel error -i "$F/$s.mp4" -i "$aw" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -ac 2 "$REV/${s}_final.mp4"
  else cp "$F/$s.mp4" "$REV/${s}_final.mp4"; fi
  echo "$s encoded $(date +%H:%M)"
}
rm -f /tmp/finish_incomplete
for s in "${SEL[@]}"; do enc "$s" & done; wait
[ $# -gt 0 ] && exit 0
[ -f /tmp/finish_incomplete ] && { echo "NOT assembling the film: a section is incomplete"; exit 1; }
: > /tmp/concat_final.txt
for s in "${ALL[@]}"; do echo "file '$F/$s.mp4'" >> /tmp/concat_final.txt; done
ffmpeg -y -loglevel error -f concat -safe 0 -i /tmp/concat_final.txt -c copy "$F/_silent.mp4" && \
  python3 mix_audio.py "$F/_silent.mp4" /mnt/c/AER1515_Video/renders/AER1515_final.mp4 && \
  cp /mnt/c/AER1515_Video/renders/AER1515_final.mp4 "$REV/" && echo "FINAL: C:\\AER1515_Video\\renders\\AER1515_final.mp4 ($(ffprobe -v error -show_entries format=duration -of csv=p=0 /mnt/c/AER1515_Video/renders/AER1515_final.mp4) s)"
