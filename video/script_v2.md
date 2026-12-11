# AER1515 Final Video Script — v2

**Camera-Only Open-World 3D Object Detection** · current cut 4:59.4 (max 5:00)

Numbers are per-frame mAP on the 10 CA-1M validation videos, taken from `results/report/tables.txt`.
Scene IDs (S1…S10) are the anchors the Blender timeline is built on. Timings are estimates until the voice-over is recorded; WhisperX word timestamps set the final cuts. The VISUAL blocks describe what is on screen in build v5 (2026-12-06); the quoted voice-over is unchanged.

---

## S1 · 0:00.0–0:44.6 · Motivation and applications
VISUAL (cut shots in our synthetic room, camera on smooth constant-speed moves; no handheld shake):
- 0:00 room establishing shots (three cuts). Footnote: *Synthetic Blender scene. Results are real CA-1M data unless marked.*
- "That powers…": stock montage, hard cuts, each at least 2 s: Vision Pro photo (slow push-in) → person in a Quest headset → kitchen robot arm (Pexels).
- "where's my mug?": cut back into our room at table height; white true boxes stack onto the table, mug and chairs. Caption *"Where's my mug?"*.
- "lifts 2D detections": caption *Boxer lifts 2D detections into metric 3D boxes*.
- "leans on a depth sensor": a translucent teal depth plane sweeps once through the room. Caption *Depth sensor*.
- "Cheap devices don't have one": stock photo of a phone filming a kitchen (3 s, slow push-in), then back to the room.
- "Remove depth": red no-depth boxes scatter off the objects. Caption (red) *No depth: accuracy drops by more than half*.
- "So our question": the room frosts; *Camera + IMU only* (gold), then *How much of the gap can we close, / and which component closes it?* Course-link note at the bottom.

> Robots and AR headsets need to know what's around them in 3D: which objects are there, where they are, and how big. That powers Apple's Vision Pro, Meta Quest, and robots that map a room once and can later answer "where's my mug?"
>
> Meta's Boxer model does this well. It lifts 2D detections into metric 3D boxes, but it leans on a depth sensor. Cheap devices don't have one, sensors fail, and pre-recorded video has none. Remove depth and Boxer's accuracy drops by more than half.
>
> So our question: **with only a camera and an IMU, how much of that gap can we close, and which component closes it?**

## S2 · 0:44.6–1:35.6 · Method and data
VISUAL (one idea per beat; captions one at a time over the sharp room, cards on the frosted room):
- "three steps": three words, *2D detector — BoxerNet — Fusion*.
- "A 2D detector": card with a walk frame of our room; steel 2D boxes draw on; *2D detector / OWLv2 / one 2D box per object*. Footnote: illustration (YOLOE boxes, synthetic room).
- "BoxerNet": sharp room. A small camera with its image plane floats in the room; orange 2D boxes on the plane, rays shoot out through them. Caption *BoxerNet: DINOv3 features, camera rays, sparse depth*.
- "7-DoF box": orange 3D boxes appear for that frame. Caption *7-DoF box: centre, size, heading*.
- "even the far side": one slow, even orbit to the back of the boxes. Caption *Full size, even the far side*.
- "fused across frames": boxes from the whole walk stack up, then merge into the fused room map as the camera pulls back. Caption *Fused across frames into one room map*.
- "class-agnostic": card, six wire boxes with "?" under each; on "naming can come later" the "?" become names (mug, chair, sofa, lamp, book, plant).
- "Our change": the pipeline again; *LiDAR depth* → *depth from video* (gold), then *OWLv2* → *YOLOE* (gold); Fusion *unchanged*.
- "Apple's CA-1M": *CA-1M (Apple)*; three tiles (iPad video + poses, LiDAR depth, 3D boxes from a laser scan), first from our simulated room, then swapped for a real CA-1M test frame (footnotes say which). *10 rooms · 887 objects* (gold, together, static).

> Boxer works in three steps. A 2D detector, OWLv2, draws boxes on each frame. BoxerNet, a transformer on DINOv3 features, camera rays and sparse depth, turns each 2D box into a gravity-aligned 7-DoF box: centre, size and heading. It predicts the full size, even the far side the camera can't see. Then boxes of the same object are fused across frames into one room map. Boxer is class-agnostic on purpose: it boxes everything, and naming can come later.
>
> Our change: replace the LiDAR with depth predicted from the video itself, then swap the detector.
>
> We use Apple's CA-1M: iPad video with camera poses, LiDAR depth, and 3D boxes annotated on a laser scan. We evaluate on the same ten rooms as Boxer, with 887 objects.

## S3 · 1:35.6–2:16.6 · Evaluation
VISUAL (frosted room throughout):
- *Evaluation, reimplemented*.
- "3D intersection over union": the real tea-cup model with a true box and a predicted box; the intersection volume fills teal and the IoU readout follows the overlap. "threshold": a slider sweeps 0.05 → 0.5.
- "precision and recall": PR curve draws; on "area under" it fills, with *AP / area under the precision-recall curve*. "averages": curves for several thresholds stack; *mAP: mean AP over IoU 0.05 to 0.5*.
- "3D IoU is harsh": the predicted box shifts 10% per axis; readout lands on 0.57. On "ten-centimetre mug", dimension lines *10 cm* and *1 cm* appear together.
- "Our reproduction": gold (ours) vs grey (paper) bars, with LiDAR and without depth: 0.216 / 0.204, 0.100 / 0.081. ✓ *Validated: same ranking as the paper* (green).

> Boxer's evaluation code is unreleased, so we reimplemented it. A predicted box is correct if its 3D intersection over union with a true box passes a threshold. That gives precision and recall; AP is the area under the precision–recall curve, and mAP averages it over IoU thresholds from 0.05 to 0.5.
>
> 3D IoU is harsh. Shift a box by 10% of its size on each axis and IoU falls to 0.57. For a ten-centimetre mug, that's one centimetre.
>
> Our reproduction gives 0.216 with LiDAR and 0.100 without, against the paper's 0.204 and 0.081. Same ranking, so our scorer is validated.

## S4 · 2:16.6–2:30.4 · The two gaps
VISUAL: *The two gaps*. Three bars rise on their numbers: 0.450 (green, true 2D + LiDAR), 0.216 (steel, OWLv2 + LiDAR), 0.100 (grey, no depth). Brackets draw on: *2D detection gap 0.450 → 0.216*, *Depth gap 0.216 → 0.100*. On "depth first" the detection bracket dims and the title becomes *We attacked depth first*.

> With true 2D boxes and LiDAR, Boxer reaches 0.450. With OWLv2's boxes, 0.216. Without depth, 0.100. So there are two gaps: a detection gap and a depth gap. We attacked depth first.

## S5 · 2:30.4–3:11.4 · Closing the depth gap
VISUAL:
- "Single-image depth": the depth-gap chart: No depth, MoGe-2, DA3-Small, DA3-Metric, MoGe-3, LiDAR, with the red depth-gap band. DA3-Nested's slot holds a gray outlined placeholder with "?" until it is revealed. Callouts above the band, one per model, each ≥ 2 s: *8.7% error* → *closes 1%*; *7.0% error* → *closes 14%*.
- "ten centimetres at three metres": hard cut to a close-up of the real cup with a red ghost cup 10 cm beside it. Caption *A few % error at 3 m = 10 cm*.
- "Multi-view depth": hard cut back, card *Multi-view depth: DA3-Nested*: 16 walk frames tile in, a gold pose path draws under them, a highlight steps frame by frame; *Poses give metric scale*.
- "halves the error": *Depth maps: LiDAR vs ours*: real CA-1M LiDAR depth beside DA3-Nested depth; *8.7% → 4.3%* depth error (footnote: real CA-1M test frame).
- "reaches 0.162": the chart returns and the placeholder is now the gold DA3-Nested bar, 0.162; *54% of the depth gap closed*.
- "needs the camera to move": four bars of depth error by camera motion in a 16-frame chunk: < 10 cm 11.0% (red, *Barely moving: depth drifts*) … > 40 cm 3.4% (gold, *Moving: depth locks in*).

> Single-image depth barely helped. Depth Anything 3 Metric has under 9% depth error, yet closes only 1% of the gap. MoGe-3, the best single-image model, closes 14%. A few percent error is still ten centimetres at three metres, bigger than many objects.
>
> **Multi-view depth is what worked.** DA3-Nested takes sixteen frames with their camera poses, which give it metric scale and keep depth consistent between frames. It halves the error to 4.3% and reaches **0.162, closing 54% of the gap.** It does need the camera to move: under ten centimetres of motion, error climbs to 11%; over forty, it's 3.4%.

## S6 · 3:11.4–3:38.0 · The detection gap
VISUAL:
- *Four 2D detectors*: a real CA-1M frame with OWLv2's boxes; the four names listed together (OWLv2-B, OWLv2-L, YOLO-World, YOLOE in gold); on "YOLOE" the frame swaps to YOLOE's boxes.
- *Confidence cutoff*: slider 0.25 → 0.1; bars 0.216 → 0.243 and the 0.450 true-2D bar; *+0.02*, *closes only 12% of the gap* (red).
- *Detectors, mAP at cutoff 0.1*: paired bars per detector (teal LiDAR, gold DA3-Nested); green line *True 2D boxes: 0.450*; *The detector is the ceiling*.
- *Speed, frames per second*: horizontal bars, YOLOE 48 (gold), YOLO-World 40, OWLv2-B 17, OWLv2-L 8, with each mAP beside them; all numbers land together on "48 frames per second". *Same accuracy, nearly 3× faster*.

> Then the detector. We tested OWLv2 base and large, YOLO-World and YOLOE. Lowering the confidence cutoff from 0.25 to 0.1 adds about 0.02, but closes only 12% of the detection gap, and no detector beats OWLv2 by more than a hundredth. The detector is now the ceiling.
>
> But YOLOE matches OWLv2's accuracy at nearly three times the speed: 48 frames per second against 17.

## S7 · 3:38.0–3:55.4 · Best camera-only pipeline
VISUAL:
- Three synced walk clips of our synthetic room (steady camera): true 2D + perfect depth 0.707, YOLOE + perfect depth 0.585, YOLOE + DA3-Nested 0.541. Footnote: *Synthetic demo scene, illustrative. Per-frame mAP.*
- "0.188": *Best camera + IMU pipeline*, big gold 0.188, three bars (no depth 0.100, ours 0.188, LiDAR 0.216). Three lines stack and stay on their words: *89% better than no depth*, *87% of LiDAR*, *Closes 76% of the gap*.
- "same YOLOE boxes": the CA-1M room-map figure; *Depth alone closes 55%*.

> Our best camera-plus-IMU pipeline is YOLOE boxes, DA3-Nested depth and Boxer's fusion. It reaches **0.188**: 89% better than no depth, 87% of LiDAR, **closing 76% of the gap.** Even with the same YOLOE boxes on every row, depth alone closes 55%.

## S8 · 3:55.4–4:18.8 · Multi-view refinement (why averaging wins)
VISUAL (sharp room, one chair; three held shots with slow drifts, cut where the captions change):
- 120 per-frame boxes of one chair converge into the gold fused box. Caption *120 per-frame boxes, averaged into one*.
- "multi-view refinement": a steel refined box fits the depth points. Caption *Refinement: fit to 2D boxes and depth points*; then *At best it ties: 0.175 vs 0.173 per scene*.
- "The evidence is biased": top line stays while the reasons follow below: *2D boxes often cut objects off*, then (teal) *Depth sees only front faces and clutter*; the refined box drifts onto wall/floor points and inflates (illustrative).
- "averaged guesses": the room frosts; *BoxerNet's averaged guesses win*.

> We also tried replacing the averaging with a multi-view refinement, fitting each box to every frame's 2D detections and depth points with Levenberg–Marquardt. At best it ties: 0.173 against 0.175 per scene. The evidence is biased: 2D boxes often cut objects off, and depth sees only front faces and clutter. BoxerNet's averaged guesses are simply better.

## S9 · 4:18.8–4:55.4 · Conclusion and limitations
VISUAL:
- *Per-frame mAP on CA-1M* table, rows appear on their words: no depth 0.100; OWLv2 + DA3-Nested + poses 0.162 (*Multi-view depth closes most of the gap*); YOLOE + DA3-Nested (ours) 0.188 on a plate (*YOLOE: nearly 3× faster, same accuracy*); LiDAR 0.216; true 2D + LiDAR 0.450 (*The 2D detector is now the bottleneck*).
- *Limits*: *We use CA-1M's poses* / registered to a laser scan, cleaner than live ARKit tracking / *Fully estimated poses: untested*.
- *Failures: small and distant objects*: our synthetic walk clip (YOLOE + DA3-Nested, steady camera) beside the AP-vs-distance figure; *Up close, we match LiDAR* (teal).
- "a robot": the room sharpens, our fused boxes (gold) appear in place, slow pull-back. Caption *As a robot gets closer, objects come into range*, then *Thanks for watching*.

> So: multi-view depth closes most of the gap to a depth sensor, YOLOE makes the pipeline almost three times faster at the same accuracy, and the 2D detector, not depth, is now the bottleneck.
>
> Limits: we use CA-1M's poses, which are registered to a laser scan and cleaner than live ARKit tracking, so fully estimated poses are untested.
>
> Failures are mostly small and distant objects; up close we match LiDAR. For a robot that's forgiving: as it explores and gets closer, those objects come into range. Thanks for watching.

## S10 · 4:55.4–4:59.4 · End card
VISUAL: frosted room, slow push. All at once: *Camera-only open-world 3D object detection*, *AER1515 final project*, *Team: [names]*; credits: *Models: Boxer (Meta), Depth Anything 3, YOLOE · Data: CA-1M (Apple)* / *Assets: Poly Haven (CC0) · Stock photos and video: Pexels*. No voice-over.

---

## Key numbers (per-frame mAP)

| Configuration | mAP | Gap closed |
|---|---|---|
| OWLv2, no depth (RGB only) | 0.100 | 0% |
| OWLv2 + DA3-Metric (single image) | 0.101 | 1% |
| OWLv2 + MoGe-3 ViT-G (single image) | 0.116 | 14% |
| OWLv2 + DA3-Nested + poses (multi-view) | 0.162 | 54% |
| OWLv2 + iPad LiDAR (paper setup) | 0.216 | 100% |
| **YOLOE + DA3-Nested + poses (ours, best)** | **0.188** | **76%** (55% with YOLOE on every row) |
| True 2D boxes + LiDAR (upper bound) | 0.450 | – |

## Q&A cheat sheet

- **Why is mAP so low?** 3D IoU is harsh, small objects dominate (28,797 of 65,219 per-frame objects), and even with LiDAR only about 44% of objects get any box.
- **Does this beat Boxer with LiDAR?** No. YOLOE + DA3-Nested gets 0.188, against 0.249 for YOLOE + LiDAR.
- **Why does a lower cutoff help per-frame but not per-scene?** The extra detections help per frame, but fusion then makes more duplicate room boxes (LiDAR per-scene 0.288 → 0.280).
- **Why class-agnostic?** Label confusion would be catastrophic for matching. A classifier, or an LLM, can name the boxes afterwards.
- **Why does multi-view beat single-image depth?** The poses give metric scale and keep depth consistent across frames; single-image models carry a per-frame scale error.
- **Why not drop the 5% size filter to catch small objects?** It finds more objects (52% → 64%) but adds many wrong room boxes; per-scene mAP drops (YOLOE 0.175 → 0.152).
- **Why per-frame, not per-scene?** Our room-level scores don't match the paper's protocol (0.288 vs 0.204), so we lead with per-frame, which matches within 0.01–0.04.
- **Do small models help?** No: MoGe-2 ViT-S and DA3-Small make Boxer worse than no depth (0.072 and 0.083).
- **Why doesn't refinement beat averaging?** Per scene: 0.288 vs 0.260 at best with LiDAR, 0.175 vs 0.173 for ours. The point term pulls faces onto wall/floor/neighbour points (only ~66% of points are on the object; boxes grow ~1.9× in volume), and the more we pull back to the average, the better it scores. With both terms off it reproduces 0.288 exactly.
- **Which poses?** CA-1M's, registered to the laser scan. Live ARKit or SLAM poses are the next test.
