#!/usr/bin/env bash
# Final: Cycles 1920x1080, full textures, 8 spp + OptiX denoise (measured 0.69 s/frame, ~1.7 h for 8978 frames; 8 vs 16 spp
# compared at 100% crop: no visible grain). One job at a time: two parallel jobs gave no extra throughput (GPU-bound).
# Each section is encoded as soon as it is done, with its stock overlays and its own VO, into C:\AER1515_Video\review.
#   bash video/render_final.sh [scene ...]      then the whole film is joined and the full VO mix is laid on.
cd "$(dirname "$0")"
B="/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
F=/mnt/c/AER1515_Video/renders/final; REV=/mnt/c/AER1515_Video/review; mkdir -p "$F" "$REV"
SET="$(wslpath -w blender/render_setup.py)"
ALL=(S1_Motivation S2_Method S3_Eval S4_Gaps S5_Depth S6_Detect S7_Best S8_Refine S9_Conclusion S10_End)
[ $# -gt 0 ] && ALL=("$@")
post() {   # encode + stock overlay + section VO, in the background while the next section renders
  local s=$1 t0=$2
  ffmpeg -y -loglevel error -framerate 30 -pattern_type glob -i "$F/$s/*.png" -vf "hqdn3d=0:0:6:6,$(cat /mnt/c/AER1515_Video/scratch/grade_filter.txt)" -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -r 30 "$F/$s.mp4"
  python3 overlay_stock.py "$F/$s.mp4" "$s" > /dev/null
  a=$(python3 -c "import json;print(json.load(open('timing/$s.json')).get('audio_file',''))")
  if [ -n "$a" ]; then
    aw="/mnt/c/${a:3}"; aw="${aw//\\//}"
    ffmpeg -y -loglevel error -i "$F/$s.mp4" -i "$aw" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -ac 2 "$REV/${s}_final.mp4"
  else cp "$F/$s.mp4" "$REV/${s}_final.mp4"; fi
  echo "$s: $(ls "$F/$s"/*.png | wc -l) frames in $(( $(date +%s) - t0 ))s at $(date +%H:%M) -> review/${s}_final.mp4"
}
for s in "${ALL[@]}"; do
  t0=$(date +%s)
  "$B" -b 'C:\AER1515_Video\blend\Room_sections.blend' -S "$s" --python "$SET" -a -- --pct 100 --step 1 --engine CYCLES \
      --samples "${SAMPLES:-8}" --out "C:\\AER1515_Video\\renders\\final\\$s" > "/tmp/final_$s.log" 2>&1
  grep -q Traceback "/tmp/final_$s.log" && { echo "$s: FAILED"; tail -5 "/tmp/final_$s.log"; continue; }
  post "$s" "$t0" &
done
wait
: > /tmp/concat_final.txt
for s in S1_Motivation S2_Method S3_Eval S4_Gaps S5_Depth S6_Detect S7_Best S8_Refine S9_Conclusion S10_End; do
  [ -f "$F/$s.mp4" ] && echo "file '$F/$s.mp4'" >> /tmp/concat_final.txt
done
ffmpeg -y -loglevel error -f concat -safe 0 -i /tmp/concat_final.txt -c copy "$F/_silent.mp4" && \
  python3 mix_audio.py "$F/_silent.mp4" /mnt/c/AER1515_Video/renders/AER1515_final_v6.mp4 && \
  cp /mnt/c/AER1515_Video/renders/AER1515_final_v6.mp4 "$REV/" && echo "FINAL: C:\\AER1515_Video\\renders\\AER1515_final_v6.mp4"
