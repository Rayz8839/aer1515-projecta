#!/usr/bin/env bash
# v7: S6 with the two real CA-1M detection clips, from Room_sections_v7.blend, after the S2/S7 job finishes.
cd "$(dirname "$0")"
P="render_final.sh S2"; P="${P}_Method"
while pgrep -f "$P" > /dev/null; do sleep 15; done
B="/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
echo "S6 start $(date +%H:%M)"
"$B" -b 'C:\AER1515_Video\blend\Room_sections_v7.blend' -S S6_Detect --python "$(wslpath -w blender/render_setup.py)" -a -- --pct 100 --step 1 --engine CYCLES \
    --samples 8 --out 'C:\AER1515_Video\renders\final\S6_Detect' > /tmp/final_S6_v7.log 2>&1
echo "S6 done $(date +%H:%M): $(ls /mnt/c/AER1515_Video/renders/final/S6_Detect/*.png | wc -l) frames"
