# Style and timing spec (all sections)

## Output
- 1920×1080, 30 fps. Each script section is its own Blender **scene** in the live file, named `S1_Motivation`, `S2_Method`, `S3_Eval`, `S4_Gaps`, `S5_Depth`, `S6_Detect`, `S7_Best`, `S8_Refine`, `S9_Conclusion`, `S10_End`. Each starts at frame 1.
- Final edit: scene `EDIT` uses the Video Sequencer: scene strips + stock clips + VO audio.
- Engine: EEVEE for motion graphics. The room shots may use Cycles.

## Look
- Motion-graphics background: near-black blue `#0E1116` (0.0087, 0.0116, 0.0185 linear), or the room itself, blurred or darkened.
- Text: white `#F2F2F2`, font `C:\Windows\Fonts\segoeui.ttf` (titles `seguisb.ttf`). Emission material, strength 1, so AgX doesn't wash it out.
- Colours (used consistently on screen):
  - Ground truth / true 2D: white `#F2F2F2` (GT boxes); green `#0DCC33` for the true-2D run.
  - YOLOE / detector: orange `#FF8005`.
  - Our pipeline (DA3-Nested): blue `#0D4DFF`.
  - LiDAR / perfect depth: teal `#14C8B4`.
  - "Gap" highlights and errors: red `#FF3B3B`.
- Charts are built in 3D: extruded bars, thin axis lines, numbers as text objects. No 2D image charts unless a figure from `results/report/final/` is shown as a textured plane.
- Motion: ease-out (BEZIER, auto-clamped). Elements arrive in 8–12 frames. A typical beat is 2–4 s. Nothing sits still for more than ~3 s.

## Timing (so VO can re-time everything)
- Every section builder is a script `video/blender/sections/<scene>.py`, run in live Blender with exec(). It is idempotent: it deletes and rebuilds its own scene.
- Beat times come from `video/timing/<scene>.json`, `{"beats": {"<beat_name>": <frame>, ...}, "length": <frames>}`. Until the VO is transcribed, use placeholder frames from the script's estimated timings (30 fps, section starts at frame 1).
- Each beat name is the VO cue word or phrase it lands on (e.g. `"iou_drop": 75` for "falls to 0.57"). After WhisperX, `video/timing/make_timing.py` rewrites the JSONs from word timestamps, and the builders are re-run.
- Builders never hard-code frame numbers except offsets relative to a beat.

## Look v2: room backdrop + floating data (decided 2026-12-04, supersedes the plain dark background)
- Every motion-graphics section is staged **inside the room**. The section scene links the room's collections (`Structure`, `GT_Objects`, the tea set, lights) by `scene.collection.children.link(coll)` (never copies them) and uses the same World.
- The section camera sits somewhere in the room (each section in a different spot, for variety). It has depth of field: focus on the data, ~1–1.5 m away; f-stop ~1.2–2. The room is a soft, warm, out-of-focus backdrop. The scene exposure is lowered slightly (~-0.5 to -1) so the floating data reads.
- Data sits on **floating frosted-glass cards**: thin rounded panels, dark translucent (alpha ~0.55–0.7, a touch of roughness), with a faint light rim. Text and charts sit on the cards, parented to them. Cards drift subtly and arrive by sliding/fading in.
- Box overlays on room shots reuse `Viz_Boxes` (`video/blender/import_boxes.py`): GT white, gt2d green, yoloe_perfect orange, yoloe_da3n blue, yoloe_nodepth red.
- Shared helpers: `video/blender/sections/_mg.py`.

## Cues (required for re-timing)
Every `video/timing/<scene>.json` has `"cues": {"<beat>": "<exact 2–5 word phrase from that section's VO>"}`, one per beat, in VO order. `make_timing.py retime` uses these. `"vo"` holds the section's VO text, and `"length"` is the estimated length at 2.5 words/s + 1 s.

## Look v3 (decided 2026-12-05, supersedes the v1/v2 colours and fonts above)
- **Palette: gray + gold** (hex values from schemecolor "Gray and Gold": 8C8C8C 696969 CFCFC5 BEA042 B28D34 A07A28). One meaning per colour, everywhere (charts, 3D boxes, chips):
  - gold `#C9A646`: **ours / the thing to look at** (YOLOE + DA3-Nested, our numbers, highlights, caption rules). Darker golds B28D34 / A07A28 for secondary fills and frames.
  - white `#F2F2F2`: ground truth. green `#5DBB63`: true 2D boxes (oracle). teal `#3FB8AF`: LiDAR.
  - steel `#7FA3C7` (light `#A9C1DA`): the other detector / comparison config (was orange).
  - grey `#8C8C8C`: no depth / baseline; light grey `#B8B8AE`: other depth models; red `#E05A4F`: gap / failure.
  - UI: secondary text stone `#CFCFC5`, rims `#696969` hairlines, chip fill `#151515`. No blue or purple accents.
  - `_mg.py` HEX has the names (`gold`, `steel`, `stone`, ...); legacy names map `blue`->gold and `orange`->steel; REMAP rewrites old literal hexes.
- **Shapes:** plain SHARP corners on every card and chip (`SHARP = True` in `_mg.py`; user rejected both rounding and chamfers), hairline rims, chips carry colour in the text + a thin left accent bar.
- **Glow:** compositor Bloom on the FG (content) layer only, added over the frosted room (`GLOW = (threshold 1.6, size .55, strength .45)`). Highlight = bright emission, not a thicker outline.
- **Fonts:** Roboto (Regular / Medium, `AER1515_Presentation_Assets\fonts`) for words; Segoe UI / Semibold kept for numbers (`text()` picks by content; `live_text` always numbers).
- **Disclaimers:** `footnote()` = small stone line with a gold asterisk, shown briefly. S1 opening (synthetic scene, results real unless marked), S2 detector card (YOLOE boxes illustrate OWLv2), S2 data card ("simulated" then swaps to a real CA-1M sample), "real CA-1M test frame" tags on S5 depth maps and S6 detectors.
- **Real data panels:** `video/real_panels.py` -> `generated\real\` (data_sample, depth_real(_bad), det2d_real, best_real), in this palette.
- **Engines:** prototypes in EEVEE from the lite 1K-texture copy (default). Cycles only for the final render once everything is locked (`ENGINE=CYCLES SAMPLES=..` in render_sections.sh).

## v3.1 changes (2026-12-05)
- **Motion:** no camera shake anywhere (S1 `shot()` forces amp=0). Pops are near-cuts: `_fast()` in `_mg.py` makes every scale-in finish in 4 frames and every exit in 3, starting on the cue; cards slide in over 5 frames.
- **Lighting (sparse):** the 5 ceiling area lights are hidden from render (`make_section_scene` sets `hide_render`), the per-section kitchen/lounge points are gone; light = window area light + HDRI sky + one warm practical at the ceiling lamp. Section exposure = builder value + 0.4 (the old darkening hack is mostly undone).
- **Depth colouring:** user prefers the synthetic rainbow. Real depth uses the same formula as `synthetic/make_assets.py`: turbo over 0.5-4.5 m; error = |pred - LiDAR| in magma over 0-15 cm (`video/real_panels.py`).

## v3.2 text and layout rules (user, 2026-12-05) — apply to every section
1. **Pop-up text only for key phrases.** Don't caption everything the VO says; keep on-screen text to the few phrases and numbers that carry the point.
2. **Centre content in the box it sits in.** Text inside chips/cards/tiles is centred (horizontally and vertically) on its container.
3. **No decorative accents.** Remove the coloured left accent bars on chips/tags and the short coloured rule under section headers (`card_cap` underline, chip `chipa_` bar). Colour lives in the content (bars, boxes, key numbers), not in decoration.
4. **A small fixed type scale instead of underlines.** Use ~4 sizes consistently, e.g. title 0.95, heading 0.6, body 0.42, footnote 0.28 (stage units); hierarchy comes from size/weight, never underlines.
5. **Correct capitalisation.** Sentence case for sentences and labels ("Depth maps: LiDAR vs ours", "Four 2D detectors"); no ALL-CAPS headers (`card_cap` currently upper-cases); keep proper nouns/acronyms (LiDAR, CA-1M, YOLOE, DA3-Nested, OWLv2, mAP).

## Look v4: clean and minimal (2026-12-05, supersedes the card/chip/annotation parts of v2-v3.2)
User brief: less on screen, one idea at a time; text boxes/chips, annotations and frosted card overlays redesigned to be clean;
tacky animations removed; 3D pop-in/out of boxes and 3D charts kept. Room backdrop, palette, real-data panels + * disclaimers,
sharp corners, no shake, sparse light all unchanged.
- **No glass slabs.** `glass_card()` is now an invisible anchor (no slab, rim, slide or drift). The frosted room is the only
  backdrop. To keep text legible the frosted room is darkened (`FROST_EXP` -1.7), flattened toward a dark warm tone
  (`FROST_DIM` .35) and highlight-capped (`FROST_CAP`, Darken, linear .075/.062/.052; added because a blurred white vase
  behind the S5 card washed text out). All three scale with the frost amount, so sharp room shots are untouched.
- **Plates only over the sharp room.** `plate()`: flat dark rectangle, alpha .9, sharp, no rim, `use_transparency_overlap=True`
  (with the depth prepass on, invisible plates at the same spot cut holes in the visible one).
- **Labels.** `chip()` = text centred on a plate fitted to it (measured with `blf`, `text_w()`); no outline, no accent bar.
  `caption()` = the one lower-third line for sharp room shots (centred, z -3.55). `heading()` = sentence-case heading, `head`
  size, stone, centred at the top of a card. `footnote()` is centred at the bottom by default.
- **Type scale** (`TS` in `_mg.py`, `text()`/`live_text()` snap every size to it): display 2.2 (one hero number), title .95,
  head .6, body .42, note .28. Segoe (numbers) draws ~25% smaller than Roboto at the same size, so numbers are scaled by
  `NUM_K` = .748/.556 and both fonts look the same per step. Roboto has no arrow glyph: a bare "→" is set in Segoe.
- **Glow:** only gold text glows (emission 2.4); all other text is 1.35, below the bloom threshold, so plain text has no haze.
- **Motion:** flat things (text, lines, images, groups/empties, plates) fade (`FADE_IN` 6 / `FADE_OUT` 5 frames, starting on
  the cue) instead of scaling from a card centre; `scale_seq()` routes objects with `o['flat']` to fades, values clipped to 0..1
  (no pulses or overshoot). 3D objects (bars, wireboxes, markers, cups) keep the fast scale pop. Fades are applied in
  `restore_scene()` by `apply_fades()`: each object's fade is combined (min) with its ancestors' and keyed on a transparency
  mix in its materials (DITHERED, depth-correct; room materials are copied, never edited); while fully faded out the object
  is also `hide_render`-keyed.
- **Removed:** card slide/scale-in and drift, chip outlines and accent bars, uppercase captions + gold underline rules,
  number count-ups on bar labels (values appear when the bar lands; the S3 IoU readout and threshold still run live),
  the S2 glow plates and LiDAR pulse, the S4 bracket slam and pulse, S6 scan-line wipes, the S9 typewriter wipe.
- **Text kept to key phrases.** Per section, what stays on screen:
  - S1: footnote (synthetic scene); stock-slot markers (note, top-left, placeholders); captions "Where's my mug?",
    "Boxer lifts 2D detections into metric 3D boxes", "Depth sensor", "No depth: accuracy drops by more than half";
    the question (Camera + IMU only / two title lines) + course-link note.
  - S2: three-step pipeline as three words + arrows; detector card (2D detector / OWLv2 / one 2D box per object);
    one caption per BoxerNet idea; class-agnostic = six 3D wireboxes whose "?" turn into names; "Our change" = two plain
    swaps (OWLv2 -> YOLOE, LiDAR depth -> depth from video); CA-1M card (simulated -> real tiles, 10 rooms, 887 objects).
  - S3: title; headings per idea; IoU readout; threshold slider; AP/mAP; 10 cm / 1 cm; reproduction bars with a two-word
    legend and one "Scorer validated" line.
  - S4: heading, three bars, two brackets that draw on; detection gap dims at "attacked depth first".
  - S5: single-image chart with short red "closes 1% / 14%"; one 10 cm caption (ghost cup now red = error); multi-view
    card with one phrase "Poses give metric scale"; depth maps with "8.7% -> 4.3%"; 54% card; motion bars.
  - S6: detector list; cutoff card (+0.02, closes only 12%); detector chart + ceiling; speed bars, numbers land on their cues.
  - S7: three synced clips + footnote; 0.188 + three bars, then one comparison line at a time; room map + 55%.
  - S8: one caption at a time (7, each on its VO phrase); refined box steel (was off-palette purple); takeaway on frost.
  - S9: table heading corrected to **per-frame** mAP (the values are per-frame; v3 said per-scene); three takeaways one at a
    time; Limits card centred; failures card; closing captions.
  - S10: sentence-case title, no rule; end card 120 frames (was 150).

## v5 (2026-12-06): steady camera, timing rules, stock
**Camera.** No shake, no handheld noise, anywhere (WalkCam included). Camera paths are sampled per frame from waypoints:
eased stops (cosine ramps, 30% of each move), `'via'` points pass through without stopping, one-frame gaps are hard cuts.
Keep rotation under ~0.6 deg/frame; a move that would be faster becomes a cut (EEVEE has no motion blur here, so fast
moves strobe at 30 fps). Cuts go inside focus (frost) changes where possible.

**Timing rules** (checked by `blender/audit_timing.py`; target max(2 s, characters / 15) s per text item):
1. An item starts fading in 3 frames before its cue.
2. It holds until the next item in the same place replaces it, or until its card leaves; no early exits.
3. Lists, labels and numbers that belong together appear together (no drip of 3-8 frames per item).
4. A card may hold up to ~0.8 s past the next cue so its last item gets 2 s; the next card starts that much later.
5. If an item still can't get its reading time, merge it with a neighbour or cut it.

**Per-section changes**
- S1: captions hold until replaced ("Where's my mug?" 0.8 -> 4.0 s); "Depth sensor" in white (teal on the teal sweep was
  unreadable); "No depth…" starts on "Remove depth"; shorter footnote; sweep is one pass; real stock in four slots.
- S2: opening strip is the three words only; "BoxerNet" merged into "BoxerNet: DINOv3 features, camera rays, sparse depth";
  "?" and names appear as groups; cards hold 1/3 s into "Our change" and "CA-1M"; 10 rooms and 887 objects together, static.
- S3: shift shot holds 0.5 s into "Our reproduction"; "10 cm" and "1 cm" together; AP and its definition as one group;
  "Validated: same ranking as the paper".
- S5: gray outlined "?" placeholder in DA3-Nested's slot; callouts >= 2 s; depth-map card = LiDAR vs ours + "8.7% -> 4.3%"
  (error map and long caption cut), held into "reaches"; chart returns with the gold bar.
- S6: box-count labels cut; four names as one group; all fps numbers land together on "48 frames per second".
- S7: the three comparisons stack and stay (89% / 87% / 76%).
- S8: two opening captions merged; "The evidence is biased" stays on top while its two reasons follow below.
- S9: failures card holds into "robot"; shorter footnote.
- S10: everything appears at once; credits on two lines (models + data / assets + Pexels).

## v6 timing (real VO)
- Beats come from the edited VO (WhisperX), not script estimates. The real VO is ~8% faster than the 2.5 words/s estimate,
  so some single words / short labels now sit 1.3-1.9 s; anything under ~1.3 s was lengthened (S2 swap labels, S5 54%,
  S7 55%, S9 table rows, Thanks for watching).
- One sound effect in the whole video (S7 0.188 reveal). No music.
