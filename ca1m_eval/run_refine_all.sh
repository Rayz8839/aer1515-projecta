#!/usr/bin/env bash
# Multi-view box refinement (ca1m_eval/refine_boxes.py) as an optional step after Boxer's fusion.
# Each line: refine the room boxes of one finished run, then score them per scene.
# Output: results/ca1m/<run>/<seq>/boxer_3dbbs_<name>.csv and results/ca1m/<run>/refine_<name>.txt
#
#   run                    depth for points   name           what
#   owl_rgbd               lidar              refined        box refinement (2D term + point term)
#   owl_rgbd               none               refined_2d     2D term only
#   owl_rgbd               lidar              refined_pts    point term only
#   owl_rgbd               lidar              refined_p1     refined + prior_w 1  (pull towards the averaged box)
#   owl_rgbd               lidar              refined_p10    refined + prior_w 10
#   owl_da3nested_yoloe    da3nested          refined        best camera-only setup + box refinement
#   owl_da3nested_yoloe    none               refined_2d     ... 2D term only
#   owl_da3nested_yoloe    da3nested          refined_p10    ... + prior_w 10
#   owl_rgb_yoloe          none               refined_2d     YOLOE, no depth (2D term is the only option)
#
#   bash ca1m_eval/run_refine_all.sh        (~10 min, CPU only)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PY:-$ROOT/.venv/bin/python}"
R="$ROOT/results/ca1m"

run() {  # run_dir name args...
  local d="$R/$1" name="$2"; shift 2
  [[ -d $d ]] || { echo "skip $d (missing)"; return; }
  "$PY" "$ROOT/ca1m_eval/run_refine.py" "$d" --name "$name" "$@" | tail -1
  "$PY" "$ROOT/ca1m_eval/eval_map.py" --pred_dir "$d" --fused "$name" --scene_only | grep -E "^per_scene|^ +all" \
    | tee "$d/refine_$name.txt"
}

run owl_rgbd            refined     --depth lidar
run owl_rgbd            refined_2d  --depth none
run owl_rgbd            refined_pts --depth lidar --no_2d
run owl_rgbd            refined_p1  --depth lidar --prior_w 1
run owl_rgbd            refined_p10 --depth lidar --prior_w 10
run owl_da3nested_yoloe refined     --depth da3nested
run owl_da3nested_yoloe refined_2d  --depth none
run owl_da3nested_yoloe refined_p10 --depth da3nested --prior_w 10
run owl_rgb_yoloe       refined_2d  --depth none
