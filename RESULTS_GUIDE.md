# Results guide (for us, not for submission)

What every number and figure is, where it came from, and the exact command that makes it again.
All tables: `results/report/tables.txt`. All final figures: `results/report/final/`.

---

## 1. The project in one minute

- **Goal.** Metric 3D boxes around objects from an ordinary video, for phones and robots with **no depth sensor**.
  We assume a camera plus an IMU (inertial measurement unit), which gives the camera poses and the direction of gravity. ARKit already does this on iPhones and iPads.
- **Base method.** Boxer (Meta, ECCV 2026). It works in three steps:
  1. A 2D detector draws boxes on each frame.
  2. BoxerNet turns each 2D box into a 3D box. It uses the image, the camera pose, gravity and (optionally) depth.
  3. Fusion merges the boxes of the same object across frames into one room map.
- **Data.** CA-1M (Apple), the 10 validation videos Boxer reports on:
  - 6,157 frames and 887 objects in total;
  - iPad RGB video and iPad LiDAR depth;
  - camera poses registered to the laser scan (not ARKit's live poses; CA-1M paper, section 3);
  - true 3D boxes, annotated on a separate laser scan.
- **Score.** Class-agnostic mAP. Details in section 5.

### The three questions and the answers

| Question | Answer | Evidence |
|---|---|---|
| 1. How much of the gap to LiDAR can depth models close? | Only the multi-view, pose-aware model closes a real part of it: DA3-Nested closes **54%** (0.162, against no depth 0.100 and LiDAR 0.216). Single-image models close 1–14%. Small models make Boxer worse than no depth at all. Multi-view depth fails when the camera barely moves (11% error vs 3.4%). | Table D, `fig_depth_models`, `fig_depth_motion`, `qual_da3_bad` |
| 2. Does our box refinement help? | **No.** The best version ties Boxer's averaging (camera-only 0.173 vs 0.175 per scene) and loses with LiDAR (0.260 vs 0.288). | Table G, `fig_refine` |
| 3. Does a lower 2D confidence cutoff help with the 2D box gap? | **A little.** Cutoff 0.1 instead of 0.25 lifts per-frame mAP (LiDAR 0.216 → 0.243; DA3-Nested 0.162 → 0.182), but closes only 12% of the 2D-detection gap. No other detector does better either. | Tables E and F, `fig_threshold`, `fig_detectors` |

### The best camera + IMU configuration (Table H)

- **Setup.** YOLOE-11L 2D boxes, DA3-Nested-Giant depth (16 frames at a time plus the CA-1M poses), and Boxer's normal averaging.
- **Per-frame mAP 0.188.** That is:
  - +89% over no depth (0.100);
  - 87% of LiDAR (0.216);
  - 76% of the paper-setup gap closed.
- **Fairer comparison.** With the same YOLOE boxes on every row (no depth 0.116, LiDAR 0.249), it closes **55%** of the depth gap. Use this number when the point is the depth effect alone.
- **Room map (per scene).** 0.175. OWLv2 + DA3-Nested is slightly better per scene (0.183–0.184), so YOLOE's win is per frame only.
- **Speed.** YOLOE runs at 48 fps against 17 fps for OWLv2-B (detector only, RTX 5080).

---

## 2. Pipeline and files

```
video frame ──► 2D detector ──► BoxerNet (+ pose, gravity, depth points) ──► per-frame 3D boxes
                 OWLv2 or                     depth: LiDAR | none | results/depth/<name>/
                 results/det2d/<name>/                                    │
                                                                          ▼
                                       fusion (average boxes of the same object) ──► room map
                                       optional: run_refine.py (multi-view refinement) instead of averaging
```

| File | What it does | Run with |
|---|---|---|
| `ca1m_eval/download_ca1m_eval.py` | downloads the 10 videos into `boxer/sample_data/` | `.venv` |
| `ca1m_eval/run_baselines.sh` | **main entry point**: runs Boxer for a config, then fusion + NMS, then scoring | bash (uses `.venv`) |
| `ca1m_eval/eval_map.py` | our scorer (Boxer's is unreleased) | `.venv` |
| `ca1m_eval/refuse_nms.py` | re-runs Boxer's fusion with the paper's 3D NMS (0.6) on → `boxer_3dbbs_fused_nms.csv` | called by `run_baselines.sh` |
| `ca1m_eval/da3_depth.py` | Depth Anything 3 depth for every frame → `results/depth/<name>/` | `.venv-da3` |
| `ca1m_eval/moge_depth.py` | MoGe depth → `results/depth/<name>/` | `.venv-moge` |
| `ca1m_eval/detect_2d.py` | any 2D detector → `results/det2d/<name>/` (Boxer's 2D box format) | `.venv-det` |
| `ca1m_eval/run_detectors.sh` | runs all detectors + Boxer with each | bash |
| `ca1m_eval/refine_boxes.py` | box refinement of ONE box (numpy only; `python refine_boxes.py` runs its self-test) | `.venv` |
| `ca1m_eval/run_refine.py` | glue: Boxer's fusion groups → `refine_box` per object → NMS → `boxer_3dbbs_<name>.csv` | `.venv` |
| `ca1m_eval/run_refine_all.sh` | all refinement variants + scores | bash |
| `ca1m_eval/analyze_frames.py` | per-object table (size, distance, best IoU per setup) → `results/report/final/object_stats.csv` | `.venv` |
| `ca1m_eval/make_tables.py` | writes `results/report/tables.txt` from the metric files | `.venv` |
| `ca1m_eval/make_final_figs.py` | all charts in `results/report/final/` | `.venv` |
| `ca1m_eval/make_fig6.py` | example frame: boxes on the image + seen from above (+ optional depth row) | `.venv` |
| `ca1m_eval/make_example_figs.py` | 2D box comparison and whole-room map | `.venv` |
| `ca1m_eval/make_fig_pipeline.py` | the pipeline figure of the paper | `.venv` |
| `patches/boxer_ca_loader.patch` | our only change to Boxer: `BOXER_DEPTH_DIR` swaps LiDAR for any depth folder | `git -C boxer apply ../patches/boxer_ca_loader.patch` |

**Config names** (folders in `results/ca1m/`) are `<2D boxes>_<depth>[_<variant>]`:
- `owl_rgbd`: OWLv2 + LiDAR. `owl_rgb`: OWLv2, no depth. `gt2d_*`: true 2D boxes.
- `owl_<name>`: OWLv2 + depth from `results/depth/<name>/`.
- `_t0.1`: OWLv2 cutoff 0.1 instead of 0.25.
- `_<detector>`: 2D boxes from `results/det2d/<detector>/`.

**Files inside a config folder, per video:**
- `owl_2dbbs.csv`: the 2D boxes Boxer lifted.
- `boxer_3dbbs.csv`: per-frame 3D boxes.
- `boxer_3dbbs_fused.csv`: room map, Boxer's code default.
- `boxer_3dbbs_fused_nms.csv`: room map with the paper's NMS. This is the one we score.
- `boxer_3dbbs_refined*.csv`: refinement outputs.

**Environments:**
- `.venv`: Boxer, scoring, figures.
- `.venv-da3`: Depth Anything 3.
- `.venv-moge`: MoGe.
- `.venv-det`: HF OWLv2, YOLO-World, YOLOE. Weights are in `ckpts_det/`.

They are separate because the packages conflict.

---

## 3. How each result was collected (and how to make it again)

Every Boxer run takes 5–10 min on the RTX 5080; a finished video is skipped on re-runs.
Delete `results/ca1m/<config>/` to force a re-run.

### A. Reproduction of Boxer (Table A, `fig_reproduction`)
- **What:** Boxer exactly as released, 4 settings (OWLv2 or true 2D boxes × LiDAR or no depth).
- **How:** `run_baselines.sh` calls Boxer's `run_boxer.py --fuse` per video. `eval_map.py` scores per frame and per scene.
- **Result:** per-frame within 0.01–0.04 of the paper, with the same ranking. Per-scene is further off (cause unknown), which is why per frame is our main metric.
- **Independent check:** the teammate's notebook scorer got almost the same numbers (0.094 / 0.212 / 0.453).
```bash
bash ca1m_eval/run_baselines.sh owl_rgbd owl_rgb gt2d_rgbd gt2d_rgb
```

### B. Depth sources (question 1, Table D, `fig_depth_models`)
- **What:** each model predicts depth for every frame, saved as 16-bit PNG in millimetres, same layout as the iPad LiDAR. Boxer reads it instead of LiDAR (`BOXER_DEPTH_DIR`). Nothing else changes.
- **Depth error:** measured against LiDAR at the same pixels (AbsRel = mean |pred − LiDAR| / LiDAR), saved in `results/depth/<name>/depth_errors.json`.
- **Scale:** single-image models output metres themselves.
  - DA3-Metric is converted with the official focal-length rule.
  - MoGe gets the true field of view from the camera intrinsics.
  - DA3-Nested and DA3-Small get 16 frames plus the CA-1M poses, so their metric scale comes from the poses.
```bash
.venv-da3/bin/python ca1m_eval/da3_depth.py --model depth-anything/DA3METRIC-LARGE --name da3metric
.venv-da3/bin/python ca1m_eval/da3_depth.py --model depth-anything/DA3NESTED-GIANT-LARGE-1.1 --name da3nested --chunk 16 --poses
.venv-da3/bin/python ca1m_eval/da3_depth.py --model depth-anything/DA3-SMALL --name da3small --chunk 16 --poses
.venv-moge/bin/python ca1m_eval/moge_depth.py --model Ruicheng/moge-2-vits-normal --name moge2s
.venv-moge/bin/python ca1m_eval/moge_depth.py --model Ruicheng/moge-3-vitg --name moge3g
bash ca1m_eval/run_baselines.sh owl_da3metric owl_da3nested owl_da3small owl_moge2s owl_moge3g
```

### C. Confidence cutoff (question 3, Table E, `fig_threshold`)
- **What:** Boxer's own OWLv2 with cutoff 0.1 instead of 0.25.
- **How:** `THRESH2D` makes Boxer pass `--thresh2d`; results go to `<config>_t0.1/`.
```bash
THRESH2D=0.1 bash ca1m_eval/run_baselines.sh owl_rgbd owl_rgb owl_da3nested
```

### D. Other 2D detectors and the size filter (question 3, Table F, `fig_detectors`, `fig_size_filter`)
- **How:** `detect_2d.py` runs a detector on every frame with Boxer's 1,219 object names, then writes Boxer's 2D box CSV.
  - It applies Boxer's own filters: drop boxes under 5% or over 90% of the image side, then same-name NMS 0.5.
  - `DET2D=<name>` makes Boxer use those boxes.
- **Cutoffs:** OWLv2 models use cutoff 0.1. YOLO scores are on a lower scale, so each YOLO model gets the cutoff that gives the same boxes per frame as OWLv2-B at 0.1 (22). That rule uses no ground truth.
- **Sanity check:** OWLv2-B through our plug-in gives exactly Boxer's own OWLv2 result at 0.1 (0.243).
- **Size filter:** every detector was also run with the filter off (`<name>_nosize`, same cutoff, so only the filter changes).
  - Removing it keeps small boxes, so many more objects are found (52% → 62–65% with DA3-Nested) and small-object mAP rises.
  - Per frame it barely moves: YOLOE 0.188 → 0.191, the others −0.016 to +0.003.
  - Per scene it always drops, by 0.02–0.06 (YOLOE 0.175 → 0.152). Small, unreliable boxes become extra wrong objects in the room map (930 → 1,482 room boxes for YOLOE).
  - So we keep Boxer's filter on for every detector. It is one rule, applied to all detectors equally.
- **Log:** `results/logs/det2d_run.log`, `results/logs/det2d_nosize_run.log`. Settings and speeds are in `results/det2d/<name>/summary.json`.
```bash
bash ca1m_eval/run_detectors.sh                           # all detectors, filter on and off
DET2D=yoloe bash ca1m_eval/run_baselines.sh owl_rgb      # YOLOE without depth (for the fair gap number)
```

### E. Box refinement (question 2, Table G, `fig_refine`)
- **Idea:** Boxer's fusion groups the boxes of one object over many frames and averages them. Refinement instead adjusts the averaged box (centre, size, yaw) to fit every frame's evidence. It uses Levenberg–Marquardt with a Huber loss, weighted by Boxer's confidence. The evidence is:
  1. **2D term:** the box projected into each frame should match that frame's 2D detection.
  2. **Point term:** the box faces should touch the depth points near the object.
- **How we ran it:** `run_refine.py` does four things.
  1. Re-runs Boxer's own fusion to get exactly the same groups.
  2. Feeds each group to `refine_box`: the 2D boxes, camera poses and intrinsics of up to 60 frames, plus up to 400 depth points per frame from the same depth the run used.
  3. Applies the same NMS.
  4. Writes `boxer_3dbbs_<name>.csv`.

  Only the room map changes, so only the per-scene score changes.
- **Sanity check:** with both terms switched off, the output scores exactly Boxer's 0.288.
- **The 2D term is one-sided:** a projected 3D box is always a bit larger than the object's outline, so the projection only has to *contain* the 2D detection, not equal it.
- **Results (per scene):**

  | Variant | OWLv2 + LiDAR | Ours (YOLOE + DA3-Nested) |
  |---|---|---|
  | Boxer averaging | **0.288** | **0.175** |
  | Box refinement (2D + points) | 0.153 | 0.112 |
  | 2D term only | 0.230 | 0.162 |
  | Point term only | 0.149 | – |
  | + pull towards the averaged box (`prior_w` 1) | 0.241 | – |
  | + pull towards the averaged box (`prior_w` 10) | 0.260 | 0.173 |

  - The point term hurts most. It pulls box faces onto wall, floor and neighbouring-object points inside the search region; only about 66% of those points are on the object. Boxes grow to about 1.9× the true volume.
  - The stronger the pull back to the average, the better the score. So the average is the better box.
- **Why averaging wins:** BoxerNet's per-frame boxes already include a learned guess of each object's hidden back and size. Averaging many of those guesses beats fitting raw evidence that is biased:
  - 2D boxes often cover part of the object, or are tighter than the box outline;
  - depth only shows the front surfaces, and the points include clutter.
- **Caveat:** we tried 6 variants on the evaluation videos themselves. Even this tuning advantage did not beat averaging, so the "no" is safe.
```bash
.venv/bin/python ca1m_eval/refine_boxes.py          # self-test, 8 checks
bash ca1m_eval/run_refine_all.sh                     # all variants (~10 min, CPU)
```

### F. Per-object analysis (`fig_distance`, choice of example frames)
- **What:** for each true object in each frame we save its volume, its distance from the camera, the DA3-Nested depth error in that frame, and the best 3D IoU any box of each setup reaches.
- **Where:** `results/report/final/object_stats.csv`.
```bash
.venv/bin/python ca1m_eval/analyze_frames.py        # ~40 min
```

### G. Tables and figures
```bash
.venv/bin/python ca1m_eval/make_tables.py           # results/report/tables.txt
.venv/bin/python ca1m_eval/make_final_figs.py       # charts
# image figures: see section 4 for the exact frames
```

---

## 4. Figures (`results/report/final/`, each as .png and .pdf)

| File | Shows | Use for |
|---|---|---|
| `fig_reproduction` | our numbers next to the paper's | "we reproduced Boxer" |
| `fig_gaps` | true 2D + LiDAR 0.450 / OWLv2 + LiDAR 0.216 / ours 0.188 / no depth 0.100 | the two-gaps slide |
| `fig_iou_harsh` | IoU vs shift for a line, an image box and a 3D box | why 3D IoU is strict |
| `fig_boxes2d` | same frame: OWLv2 boxes, YOLOE boxes, true 3D boxes and their projected 2D boxes | 2D detector gap; how true 2D boxes are made |
| `fig_depth_models` | mAP vs model size, with depth error and gap closed | question 1 |
| `fig_threshold` | cutoff 0.25 vs 0.1, mAP and objects found | question 3 |
| `fig_detectors` | 4 detectors × LiDAR / DA3-Nested, with speed | question 3 |
| `fig_size_filter` | Boxer's 2D size filter on vs off, every detector, DA3-Nested + poses | question 3 |
| `fig_results` | (a) AP vs IoU threshold, (b) mAP by object size | small objects fail |
| `fig_distance` | share of objects boxed vs distance from the camera | "closer is better" claim |
| `fig_depth_motion` | DA3-Nested depth error vs how far the camera moved in the 16-frame chunk | why multi-view depth sometimes fails |
| `fig_refine` | refinement variants vs averaging | question 2 |
| `fig_roommap` | one whole room from above: LiDAR / ours / no depth / truth | final result, visual |
| `qual_da3_good` | example frame where DA3-Nested matches LiDAR | depth works |
| `qual_da3_bad` | example frame where DA3-Nested fails, with the depth maps and the error map | depth fails, and why |
| `../paper/fig_qualitative` | the interim paper's Fig. 3 (unchanged; DA3-Metric) | keep as is |

**How the example frames were chosen** (from `object_stats.csv`, frames with at least 8 objects; all panels use the same
OWLv2 2D boxes, so only the depth differs):
- **Good example: `ca1m-val-45662921` frame 623.**
  - DA3-Nested boxes the same share of objects as LiDAR (75% at IoU ≥ 0.25); no depth boxes 12%.
  - Depth error is 1% (scale ×1.00).
- **Bad example: `ca1m-val-45261615` frame 114.**
  - LiDAR boxes 77% of objects; DA3-Nested boxes 0%.
  - **Why:** depth is 21% too close everywhere (scale ×0.79). The 16-frame chunk this frame belongs to has the camera moving only **6 cm**, the least of the video's 33 chunks (median 40 cm). With almost no movement, the poses cannot fix the scale.
  - **This holds across all videos** (`fig_depth_motion`): chunks where the camera moves <10 cm have 11.0% depth error; chunks where it moves >40 cm have 3.4%. Multi-view depth needs the camera to move, just like stereo.
  - **Possible fix (not tried):** pick the chunk's frames by distance travelled instead of 16 consecutive frames.
- **2D boxes: `ca1m-val-42897552` frame 18.**
  - OWLv2 4 boxes, YOLOE 12, true 21.
  - Both detectors miss the small wall mirrors, hooks and the switch.
- **Room map: `ca1m-val-42897552`** (the same video as the interim paper's Fig. 3).

Commands:
```bash
.venv/bin/python ca1m_eval/make_fig6.py --seq ca1m-val-45662921 --frame 623 --panels owl_rgbd owl_da3nested owl_rgb gt --depth_row da3nested --out final/qual_da3_good
.venv/bin/python ca1m_eval/make_fig6.py --seq ca1m-val-45261615 --frame 114 --panels owl_rgbd owl_da3nested owl_rgb gt --depth_row da3nested --out final/qual_da3_bad
.venv/bin/python ca1m_eval/make_example_figs.py boxes2d --seq ca1m-val-42897552 --frame 18
.venv/bin/python ca1m_eval/make_example_figs.py roommap --seq ca1m-val-42897552
.venv/bin/python ca1m_eval/make_fig6.py            # the interim paper's Fig. 3, unchanged
```

Note on true 2D boxes: they have **no occlusion check**. An object listed as visible in a frame gets its full projected box even when it is partly behind a wall. This is how Boxer and CA-1M define them.

---

## 5. How the score works (check against the video notes)

1. **3D IoU** = shared volume / combined volume of a predicted and a true box (1 = identical, 0 = not touching).
2. **Matching, at one IoU threshold.**
   - Sort all predicted boxes by confidence, highest first.
   - Each prediction in turn takes the not-yet-taken true box it overlaps most. If that IoU is at least the threshold, it is a true positive and the true box is used up. Otherwise it is a false positive.
   - True boxes never taken are false negatives (missed).
   - Nothing is re-assigned later; it is greedy (COCO style).
3. **Precision and recall.** Walking down the sorted list gives precision = TP / (TP + FP) and recall = TP / (TP + FN) at each step. **AP** = area under the precision–recall curve (COCO 101-point).
4. **mAP** = the mean of AP over **10 IoU thresholds, 0.05, 0.10, …, 0.50** (same as the Boxer paper, following Omni3D).
   - It is *not* the AP at 0.25. AP@0.25 is only an extra column in our tables.
   - Labels are ignored, so all objects form one class. "mean" is over thresholds, not over classes.
5. **Per frame vs per scene.**
   - Per frame: each frame's boxes are compared with the objects visible in that frame, and predictions are pooled over all frames for the ranking.
   - Per scene: the fused room boxes are compared with all objects seen in the video.
6. **Fixed rules from the paper:** floors and walls are removed, objects bigger than 3 m are removed, and box sides under 5 cm are expanded to 5 cm. Our unstated choices are listed in `ca1m_eval/README.md`.

---

## 6. Checking the video notes

Lines that are correct are not listed. Corrections first, then claims that need the right number.

| Note says | Correct version |
|---|---|
| CA-1M is "10 different rooms … small dataset" | CA-1M itself is large. We use the **10 validation videos** Boxer reports on (6,157 frames, 887 objects); we have not checked that they are 10 different rooms, so say "10 videos". True boxes come from a **separate laser scan**, not the iPad. Video and LiDAR depth come from the iPad. The poses are the iPad captures registered to the laser scan, so they are more accurate than ARKit's live poses. |
| Boxer is class-agnostic "because class confusion would be catastrophic" | That reason isn't from the paper. BoxerNet only receives the 2D box, not its label, so it works for any kind of object (open-world). Scoring also ignores labels. Labels from the 2D detector are carried along and can be used later (your margin note is right). |
| "Original method … named … boxer is better" | Fill in: **CuTR** (Cubify Transformer, Apple, from the CA-1M paper). With OWLv2 boxes, per frame on CA-1M: CuTR 0.178 vs BoxerNet 0.204 with depth; 0.064 vs 0.081 without. |
| Old methods "stitch 2D boxes + shallowest/deepest point of the segment" | That is not what Boxer is compared with; CuTR is itself a learned model. Segment + depth + box-around-visible-points is a simple geometric approach worth mentioning, but we did not test it, so don't present it as "the original method". |
| "BoxerNet improvement is it can infer the overall size" | Fine as the idea (it learns to guess the hidden extent), but we did not measure it against a geometric box. Say "is designed to". |
| "We use 0.25 like the paper" | We (and the paper) use **mAP over 10 thresholds, 0.05–0.50**. The harsh-IoU argument explains why the thresholds stop at 0.5, while 2D detection goes up to 0.95. |
| Matching pseudo-code (loop over true boxes, re-mark if a better IoU appears) | Matching loops over **predictions in confidence order**, greedy, with no re-marking (section 5). Your FN rule is right. |
| "Even dropping the threshold to 0.1 didn't help" | It helped a little: per-frame LiDAR 0.216 → 0.243, DA3-Nested 0.162 → 0.182, objects found 43.6% → 56.8%. It closes only **12%** of the 2D-detection gap, and per-scene is unchanged. |
| "Only DE3 multiview closed the gap, over 50%" | "DA3" (Depth Anything 3), not "DE3". DA3-Nested closes **54%** (per frame, cutoff 0.25). MoGe-3 ViT-G closes 14% and DA3-Metric 1%; the two small models make it worse (−24%, −14%). So "only the multi-view model closes a large part" is right. |
| Small objects fail "because of poor confidence scores and detectability" | Supported, with a third reason. With true 2D boxes small-object mAP is **0.388**, but with OWLv2 only **0.096**, so the 3D step can handle small objects and the 2D boxes are the problem. Lower cutoff: small 0.096 → 0.111. Boxer also **throws away boxes under 48 px** (5% of the 960 px image). Removing that filter (tested on all 4 detectors) raises small-object mAP (OWLv2-B LiDAR 0.110 → 0.145) and objects found (57% → 74%), but adds many wrong boxes: per-frame mAP barely moves and the room map gets worse. |
| "Our new stitching method … closed the gap further by …" | **It did not.** Say: we tried replacing averaging with multi-view refinement; it did not beat averaging (Table G), and here is why (section 3E). |
| "Best pipeline DE3-multiview + YOLOE + new stitching gave …" | **YOLOE + DA3-Nested + poses + Boxer's averaging: 0.188 per frame.** It closes 76% of the gap between the paper's OWLv2 + iPad depth (0.216) and no depth (0.100), or 55% with YOLOE on every row. YOLOE is 2.8× faster than OWLv2-B (48 vs 17 fps). |
| "As a robot explores … it gets better, especially when it gets closer" | **Supported for "closer"** (`fig_distance`). Our camera + IMU setup boxes 54% of small objects within 1 m of the camera (IoU ≥ 0.25 in that frame), 12% at 2–2.5 m, and 1% beyond 3 m; LiDAR is almost the same. With true 2D boxes it is still 37% beyond 3 m, so far-away small objects are lost by the **2D detector**, not by depth. "Explores more" was not measured on its own; the room map does combine every view of an object. |
| Two-gaps diagram | Correct: true 2D + LiDAR 0.450, OWLv2 + LiDAR 0.216, OWLv2 no depth 0.100. 2D-detection gap 0.234, depth gap 0.116. "Perfect boxes" = true 3D boxes projected into the image: 10 points per edge of the 3D box, keep those in view, draw the rectangle around them. Even with perfect 2D boxes the score is only 0.450, because of the lifting itself, fusion and the strict 3D IoU. |

**Simulated gravity / pose estimation: dropped.** We assume camera + IMU. A phone or robot gets poses and gravity from exactly that (visual-inertial odometry, e.g. ARKit). We use CA-1M's laser-registered poses as a stand-in, which are more accurate than live ones (see caveats).

---

## 7. Caveats to state in the report and video

- **Poses:** CA-1M poses are registered to the laser scan (CA-1M paper, section 3), not ARKit's live poses. They are better than what a phone's camera + IMU gives live, so our "camera + IMU" number is an upper bound for that setup. DA3-Nested's scale comes from these poses, so it is the result most affected.
- **Configuration choice:** the best configuration was picked from about 10 options using the same 10 videos we report, so its score is slightly optimistic. The picks were large, simple choices (detector, depth model), not fine-tuned settings, so the effect is small. One sentence in the report is enough.
- **Per scene:** our per-scene numbers do not match the paper (cause unknown), so per frame is the main metric.
- **Speeds:** RTX 5080, not optimised, detector only unless stated.
- **Small models make things worse:** depth with 11–12% error makes Boxer worse than no depth. Bad depth is worse than none.

---

## 8. Cleanup done on 2026-11-29

- **Deleted (unused or superseded):**
  - the old report figures `results/report/fig1–fig6`, `captions.txt` and their script `make_report_figures.py`;
  - `depth_check_da3_vs_lidar.png`, `terminal_output.txt` (same numbers are in each `metrics.txt`);
  - `interim_findings.md` and `detectors_2d.md` (both folded into this guide and `tables.txt`);
  - the `results/report/viz/` frame dumps (140 MB);
  - LaTeX build files.
- **Notebook removed:** the teammate's notebook. Its box refinement now lives in `refine_boxes.py`, and its evaluation duplicated ours. It is still in git history: `git show e516bd0:AER1515_weeks1_2_and_6_7_combined.ipynb > notebook.ipynb`.
- **Moved:** run logs to `results/logs/`.
- **Kept:** all processed data (depth maps, Boxer outputs, detector outputs), so any test can be re-scored without re-running.
