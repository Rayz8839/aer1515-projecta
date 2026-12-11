#!/usr/bin/env bash
# Render section scenes headless from a saved copy of the live file, one MP4 per section, then assemble.
#   bash video/render_sections.sh <blend (Windows path)> [pct=50] [scene ...]
# Output: C:\AER1515_Video\renders\sections\<scene>\####.png (local disk, not OneDrive)
set -euo pipefail
BLEND="${1:?blend file (Windows path)}"; PCT="${2:-50}"; shift 2 || true
SCENES=("$@")
[ ${#SCENES[@]} -eq 0 ] && SCENES=(S1_Motivation S2_Method S3_Eval S4_Gaps S5_Depth S6_Detect S7_Best S8_Refine S9_Conclusion S10_End)
B="/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
OUTW='C:\AER1515_Video\renders\sections'   # local disk only, never OneDrive
mkdir -p /mnt/c/AER1515_Video/renders/sections
HERE="$(cd "$(dirname "$0")" && pwd)"
SET="$(wslpath -w "$HERE/blender/render_setup.py")"
for s in "${SCENES[@]}"; do
  t0=$(date +%s)
  "$B" -b "$BLEND" -S "$s" --python "$SET" -a -- --pct "$PCT" --step "${STEP:-1}" --engine "${ENGINE:-EEVEE}" --samples "${SAMPLES:-48}" --out "$OUTW\\$s" > "/tmp/render_$s.log" 2>&1 \
    ; grep -q "Traceback" "/tmp/render_$s.log" && { echo "$s: FAILED"; tail -4 "/tmp/render_$s.log"; } || echo "$s: $(( $(date +%s) - t0 ))s" || { echo "$s: FAILED (see /tmp/render_$s.log)"; tail -5 "/tmp/render_$s.log"; }
done
