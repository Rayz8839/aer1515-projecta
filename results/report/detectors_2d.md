# 2D detector comparison (in front of Boxer)

Date: 2026-11-21. CA-1M validation, 10 sequences, 6,167 frames. Class-agnostic 3D mAP over IoU 0.05–0.5.

## Code

| File | What it does |
|---|---|
| `ca1m_eval/detect_2d.py` | Runs a 2D detector on every frame and writes Boxer's 2D box file (`results/det2d/<name>/<seq>/owl_2dbbs.csv`). No Boxer code. Step 1 saves all raw boxes; step 2 applies the cutoff, Boxer's size filter (drop boxes <5% or >90% of the image side) and per-class NMS 0.5. Writes `summary.json` with cutoff, boxes/frame and detector speed. |
| `ca1m_eval/run_baselines.sh` | New option `DET2D=<name>`: Boxer reads that detector's boxes instead of running OWLv2. Results go to `results/ca1m/<config>_<name>/`. |
| `ca1m_eval/run_detectors.sh` | Runs all detectors below, then Boxer + scoring with LiDAR (`owl_rgbd`) and DA3-Nested + poses (`owl_da3nested`). |

All detectors search for Boxer's 1,219 LVIS+ names. Adding a detector = one class that takes an image and returns boxes, scores and label numbers.

Environment: `.venv-det` (torch 2.11, transformers 5.23, ultralytics 8.4). YOLO weights in `ckpts_det/`.

## Detectors

| Name | Model | Params | Cutoff | Boxes/frame | Detector speed* |
|---|---|---|---|---|---|
| owlv2b | OWLv2 base (Boxer's default) | ~155M | 0.1 | 22.0 | 17.0 fps |
| owlv2b_nosize | same, size filter off | ~155M | 0.1 | 42.5 | 17.0 fps |
| owlv2l | OWLv2 large | ~440M | 0.1 | 22.0 | 7.8 fps |
| yoloworld | YOLO-World v2 X | ~73M | 0.042 | 22.0 | 40.1 fps |
| yoloe | YOLOE-11 L (seg) | ~36M | 0.019 | 22.0 | 47.7 fps |

\* RTX 5080, detector only, fp16 for OWLv2, not optimised. Parameter counts are approximate published sizes.
YOLO cutoffs were set so they give the same boxes/frame as OWLv2 base at 0.1 (YOLO scores run lower). This uses no ground truth.

## Results (per-frame mAP; per-scene in brackets)

| Detector | LiDAR depth | DA3-Nested + poses | Small (DA3) | Found @0.05 (DA3) |
|---|---|---|---|---|
| Boxer's own OWLv2 @0.1 (reference) | 0.243 (0.280) | 0.182 (0.184) | 0.078 | 52.2% |
| owlv2b | 0.243 (0.283) | 0.184 (0.172) | 0.079 | 52.7% |
| owlv2b_nosize | 0.243 (0.207) | 0.171 (0.112) | 0.086 | 65.0% |
| owlv2l | 0.235 (0.252) | 0.180 (0.163) | 0.077 | 52.4% |
| yoloworld | 0.213 (0.269) | 0.162 (0.184) | 0.073 | 50.8% |
| yoloe | **0.249** (0.275) | **0.188** (0.175) | 0.079 | 51.6% |
| True 2D boxes (upper bound) | 0.450 | – | – | – |

## Findings

1. **The plug-in is correct.** owlv2b reproduces Boxer's own OWLv2 at 0.1 (0.243 vs 0.243 with LiDAR).
2. **No detector closes the 2D gap.** All are within ±0.03 of OWLv2 base, far from 0.450 with true 2D boxes.
3. **YOLOE matches OWLv2 at 2.8× the speed and ~1/4 the size.** That's the best detector for the mobile setting (+0.006 per-frame, −0.008 per-scene vs OWLv2 base; within noise).
4. **Bigger OWLv2 does not help** (0.235 vs 0.243).
5. **Removing the size filter finds many more objects but does not raise mAP.** Recall at 0.05 rises from 57% to 74% (LiDAR) and small-object AP from 0.110 to 0.145, but the extra boxes are mostly false or duplicate. Per-scene mAP drops (0.283 → 0.207) because fusion produces twice as many boxes (1,837 for 887 objects).

## Reproduce

```bash
bash ca1m_eval/run_detectors.sh                     # all (~3 h)
.venv-det/bin/python ca1m_eval/detect_2d.py --detector yoloe --name yoloe --thresh 0.02
DET2D=yoloe bash ca1m_eval/run_baselines.sh owl_rgbd owl_da3nested
```
