#!/usr/bin/env bash
# Compare 2D detectors in front of Boxer, with LiDAR depth (detector effect alone) and with
# DA3-Nested + poses depth (camera-only setting). Results: results/ca1m/<config>_<variant>/.
#
#   variant          detector                    cutoff                        size filter
#   owlv2b           OWLv2 base (HF)             0.1                           on   (sanity: = Boxer's own OWLv2 at 0.1)
#   owlv2b_nosize    OWLv2 base (HF)             0.1                           off
#   owlv2l           OWLv2 large                 0.1                           on
#   yoloworld        YOLO-World v2 X             same boxes/frame as owlv2b    on
#   yoloe            YOLOE-11 L                  same boxes/frame as owlv2b    on
#   <det>_nosize     each of the above           same cutoff as <det>          off
#
# YOLO scores are on a different scale from OWLv2's, so instead of a fixed cutoff they get the
# same box budget (boxes per frame) as OWLv2 base at 0.1; this uses no ground truth.
# The _nosize variants keep each detector's cutoff and only switch off Boxer's size filter
# (drop boxes under 5% or over 90% of the image), so every detector is tested both ways.
#
#   bash ca1m_eval/run_detectors.sh            (all; ~3 h on an RTX 5080; finished steps are skipped)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DPY="$ROOT/.venv-det/bin/python"
DET="$ROOT/ca1m_eval/detect_2d.py"
cd "$ROOT"

done_det() { [[ -f "$ROOT/results/det2d/$1/summary.json" ]]; }

# 1. detectors (raw boxes + default finalize)
done_det owlv2b    || "$DPY" "$DET" --detector owlv2b    --name owlv2b    --thresh 0.1
done_det owlv2l    || "$DPY" "$DET" --detector owlv2l    --name owlv2l    --thresh 0.1
BUDGET=$("$DPY" -c "import json;print(json.load(open('$ROOT/results/det2d/owlv2b/summary.json'))['boxes_per_frame'])")
echo "box budget (OWLv2 base at 0.1): $BUDGET boxes/frame"
done_det yoloworld || "$DPY" "$DET" --detector yoloworld --name yoloworld --boxes_per_frame "$BUDGET"
done_det yoloe     || "$DPY" "$DET" --detector yoloe     --name yoloe     --boxes_per_frame "$BUDGET"
# 2. variants that only re-filter existing raw boxes (same cutoff, size filter off)
for d in owlv2b owlv2l yoloworld yoloe; do
  T=$("$DPY" -c "import json;print(json.load(open('$ROOT/results/det2d/$d/summary.json'))['thresh'])")
  done_det ${d}_nosize || "$DPY" "$DET" --from_raw $d --name ${d}_nosize --thresh "$T" --no_size_filter
done

# 3. Boxer + scoring, LiDAR and DA3-Nested depth
for v in owlv2b owlv2l yoloworld yoloe owlv2b_nosize owlv2l_nosize yoloworld_nosize yoloe_nosize; do
  DET2D=$v bash "$ROOT/ca1m_eval/run_baselines.sh" owl_rgbd owl_da3nested 2>&1 | grep -E "^(per_|  *all|wrote)" || true
done
