#!/usr/bin/env bash
# Boxer on the Blender walk, three ways, then scoring. Run from anywhere.
#   bash video/synthetic/run_synthetic.sh [seq]
#   1. gt2d_perfect   true 2D boxes   + perfect depth (ray-cast, = the sequence's own depth.png)
#   2. yoloe_perfect  YOLOE-11L boxes + perfect depth
#   3. yoloe_da3n     YOLOE-11L boxes + DA3-Nested (16 frames + poses), our best camera-only pipeline
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SEQ="${1:-ca1m-syn-room}"
OUT="$ROOT/results/synthetic"
PY="$ROOT/.venv/bin/python"
mkdir -p "$OUT/logs"
cd "$ROOT"

# 2D detections (same cutoff as the CA-1M runs: 0.019 = 22 boxes/frame on CA-1M)
if [ ! -f "results/det2d/yoloe_syn/$SEQ/owl_2dbbs.csv" ]; then
  .venv-det/bin/python ca1m_eval/detect_2d.py --detector yoloe --name yoloe_syn --thresh 0.019 --seqs "$SEQ" \
    2>&1 | tee "$OUT/logs/det2d.log"
fi
# DA3-Nested multi-view depth
if [ ! -d "results/depth/da3nested_syn/$SEQ" ]; then
  .venv-da3/bin/python ca1m_eval/da3_depth.py --model depth-anything/DA3NESTED-GIANT-LARGE-1.1 --name da3nested_syn \
    --chunk 16 --poses --seqs "$SEQ" 2>&1 | tee "$OUT/logs/da3.log"
fi

run() {  # name depth_dir(empty = sequence depth) extra-args...
  local name=$1 depth=$2; shift 2
  local dir="$OUT/$name"
  mkdir -p "$dir/$SEQ"
  if [ -n "${CACHE2D:-}" ]; then cp "results/det2d/yoloe_syn/$SEQ/owl_2dbbs.csv" "$dir/$SEQ/owl_2dbbs.csv"; fi
  ( cd boxer && BOXER_DEPTH_DIR="$depth" "$PY" run_boxer.py --input "$SEQ" --skip_viz --fuse --output_dir "$dir" "$@" ) \
    2>&1 | tee "$OUT/logs/$name.log"
  "$PY" ca1m_eval/refuse_nms.py "$dir"
  "$PY" ca1m_eval/eval_map.py --pred_dir "$dir" --seqs "$SEQ" --json "$dir/metrics.json" | tee "$dir/metrics.txt"
}

CACHE2D=    run gt2d_perfect  ""                                       --gt2d
CACHE2D=1   run yoloe_perfect ""                                       --cache2d
CACHE2D=1   run yoloe_da3n    "$ROOT/results/depth/da3nested_syn"      --cache2d
echo "done: $OUT/*/metrics.txt"
