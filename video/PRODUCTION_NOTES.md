# Video production notes

Living record of decisions, so nothing depends on chat history.

## Setup
- Blender: Windows 5.3 (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`). Headless from WSL works.
- Live control: MCP for Blender add-on (ahujasid, v2.1) in Blender, socket `localhost:9876`; Claude Code server `uvx mcp-for-blender`, `DISABLE_TELEMETRY=true`, local scope. WSL uses mirrored networking.
- Live scene: `C:\Users\alege\OneDrive\Documents\AER1515_Presentation_Assets\Blender_Scene\Presentation.blend`.
- MCP `look` tool: needs server env `TMPDIR=/mnt/c/tmp` plus Windows junction `C:\mnt\c\tmp -> C:\tmp` (both set up 2026-12-03), because Blender on Windows writes the image and the WSL server reads it. Fallback: `video/blender/preview.py` renders to `C:\AER1515_Video\scratch\prev_<name>.png`.
- Voice-over sync: WhisperX word timestamps → keyframes (env not built yet).
- No DaVinci Resolve (free version, no scripting). Everything is edited in Blender.

## Assets
Source assets (the user's, left in place): `C:\Users\alege\OneDrive\Documents\AER1515_Presentation_Assets` (live Presentation.blend, Poly Haven cache, tea set, fonts).
Everything generated (blend copies, renders, generated panels, figs, stock, scratch): `C:\AER1515_Video\` only. See "Folder layout" in the v5 section.
- `AER1515_Video_Script.pdf`: teammate's original template (superseded by `script_v2.md`)
- `tea_set_01_4k.blend`: 10 objects, real-world scale
- `74-kitchen/`: Kitchen.obj/.fbx/.max
- Stock: 4 Pexels items (2 photos, 2 videos) in `C:\AER1515_Video\assets\stock\raw\`, sources in `stock\SOURCES.txt`, cut versions in `stock\cut\` (see v5 below).

## Decisions
- Script: `video/script_v2.md`, scenes S1–S10, ~716 words / ~4:50.
- No failed implementations in the narration, except one short refinement scene (S8): what it is, why averaging wins.
- Per-frame mAP is the headline metric; all numbers come from `results/report/tables.txt`.
- Speakers are assigned per scene later, based on transcription quality.

## Synthetic room + Boxer demo (decided 2026-12-04)
- Kitchen OBJ deleted. The room is built from Poly Haven CC0 assets (kitchen + dining + lounge, ~25 GT objects) by `video/blender/build_scene.py`; a copy is saved to `Blender_Scene/Room_v1.blend`. Poly Haven has no counters or cabinets, so those are built from primitives.
- Conventions: GT objects are top-level in collection `GT_Objects`, with props `gt_id` and `gt_category`, yaw-only. Camera `WalkCam`, 1024×768, fx = 853.65 (CA-1M), frames 1–600 at 30 fps.
- Pipeline: `video/synthetic/blender_export.py` (headless Blender: RGB + ray-cast depth/ids) → `make_sequence.py` (CA-1M folder `boxer/sample_data/ca1m-syn-room`) → `run_synthetic.sh`, which runs three configs (gt2d_perfect, yoloe_perfect, yoloe_da3n) into `results/synthetic/`.
- Detector locked: YOLOE-11L, cutoff 0.019.
- Synthetic numbers are labelled "illustrative" on screen; CA-1M numbers stay the headline.
- Stock clip list: `video/STOCK_CLIPS.md`; files live in `C:\AER1515_Video\assets\stock\`.

## Old scene layout (kitchen OBJ, deleted; kept for reference)
- Kitchen: imported in inches, object scale 0.0254 → 4.19 × 1.74 × 2.27 m, floor z=0. Counter top z = 0.788. Front edge of the counter is about y = -0.5; back wall at y ≈ 0.1. Flat 3ds Max `wire_*` colours, no textures.
- Tea set renamed `tea_*` (teapot, lids, cup_small_01/02, saucer_01/02, sugar_cup, plate_square, plate_circular). Arranged on the left counter at x 0.55–1.0, y -0.25 to -0.5; the plates are on the right counter at (2.75, -0.33). A pillar at x ≈ 1.08 bounds the left counter area.

## Room status (2026-12-04)
- Room v1 is built and saved: 46 GT objects (cabinets, stove, cookware, tableware, tea set, 4 bottles, books ×2, clock, frames, ceiling lamp shade, sofa, plants…). All image paths are absolute; the headless render is verified to have no missing textures.
- Export: the headless copy at `C:\AER1515_Video\archive\Room_export.blend` takes ~2 s/frame. Pipeline validated on 10 frames: gt2d + perfect depth gave per-frame mAP 0.786 (so the conventions are correct).
- Known cosmetic items: countertop grain is a little large; backsplash tiles are big; the window frame is plain.

## Synthetic results (ca1m-syn-room, 200 frames, 46 objects; `results/synthetic/*/metrics.txt`)
| config | per-frame mAP | small | found @0.05 | per-scene |
|---|---|---|---|---|
| true 2D + perfect depth | 0.707 | 0.666 | 92.5% | 0.722 |
| YOLOE + perfect depth | 0.585 | 0.521 | 76.7% | 0.743 |
| YOLOE + DA3-Nested | 0.541 | 0.503 | 75.8% | 0.658 |
DA3-Nested depth error on the walk is AbsRel 1.06% (2.4 cm), against 4.3% on CA-1M. Same story as CA-1M: detection gap 0.12 > depth gap 0.044.
`.venv-da3` was missing on 2026-12-04 and was rebuilt (`uv pip install -e third_party/depth-anything-3` + `addict`).

## Box visualisation
- `video/blender/import_boxes.py` (exec in live Blender) builds the `Viz_Boxes` collection:
  - `Box_GT` (white);
  - `Box_<cfg>_frame` (per-frame boxes, each shown for its 3-frame window of the 30 fps walk);
  - `Box_<cfg>_fused` (room map, hidden by default).
- Each layer is a point cloud plus its own geometry-nodes group `BoxWire_<layer>` (tube radius 3.5 mm, Set Material inside, because the object slot isn't inherited).
- Colours: gt2d green (0.05, 0.8, 0.2), yoloe_perfect orange (1, 0.5, 0.02), yoloe_da3n blue (0.05, 0.3, 1). Emission strength 1, because AgX washes brighter emission out to white.
- Blender 5.3: `mod[identifier] = value` on a geometry-nodes modifier raises TypeError, so set group defaults instead.
- Comparison test frame 520 (lounge) shows the detection and depth gaps clearly.
- WhisperX env: `.venv-whisperx`.

## Rendering (2026-12-04)
- **Always render from a lite copy.** `blender/make_lite.py` makes one with every texture at most 1K, saved as 8-bit PNG (cache `C:\AER1515_Video\blend\tex_1024`). With the full textures (885 MP, float EXRs, 4K tea set) EEVEE overflows the 16 GB GPU and takes 12 s/frame at 960×540; with the lite copy it takes 0.5 s. For the final 1080p render, try a 2K lite copy (`--max 2048`).
- `render_sections.sh` (headless, PNG frames per section) → `render_prototype.sh` (ffmpeg encode + concat → `renders/prototype_v1.mp4`).
- Blender 5.3 gotchas:
  - `image_settings.file_format = "FFMPEG"` no longer exists, so we use PNG + ffmpeg.
  - Blender passes everything after `--` to the script, so `-a`/`-f` must come before it.
  - Blender exits 0 even when the Python script raises, so grep the log for "Traceback".

## Scene status
| Scene | Status |
|---|---|
| S1–S10 | not started |

## Prototype v1 → v2 (2026-12-04)
- walk_boxes now floors the walk frame (boxes span integer frames [f0,f0+2]; fractional values fell in gaps and blinked).
- v1: renders\prototype_v1.mp4, all sections, 960x540 30 fps, 5:00.4, no audio.
- v2 fixes: S1 no-depth boxes now per-frame (walk frames 280→400) beside the white GT, not 3.8k accumulated boxes;
  S6 "the detector is the ceiling" moved under the ceiling line (was under the legend).
- `VER=v2 bash render_prototype.sh <scenes...>` re-renders only those scenes, re-encodes all, writes prototype_v2.mp4.
- Still open: S10 "Team: [names]", S2 card labels OWLv2 over YOLOE boxes (illustrative), stock placeholders.

## STATE FOR A FRESH SESSION (2026-12-05)
**Where things are**
- Live Blender file: `AER1515_Presentation_Assets\Blender_Scene\Presentation.blend` (saved 2026-12-05 20:24 with all sections built; user closed the window). To edit again: user reopens it and starts the MCP add-on server, then check with get_scene_info. Same content also in `C:\AER1515_Video\blend\Room_sections.blend`.
- Section builders: `video/blender/sections/S*.py` + helpers `_mg.py` (palette HEX/REMAP, fonts, SHARP cards, `_fast` pops, frost + glow compositor, sparse lights) and `_mg_ext.py` (panel, chip, footnote, real_tiles, walk_boxes with FLOOR, seq_plane, img_plane). Run each builder in the live Blender via MCP: `exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\sections\<S>.py").read(), {'__name__':'__main__'})`.
- Timing: `video/timing/<S>.json` (beats from script word estimates; retime from WhisperX when VO audio arrives: `make_timing.py transcribe/retime`).
- Built copy (local disk, NOT OneDrive): `C:\AER1515_Video\blend\Room_sections.blend`. Lite render copy: `C:\AER1515_Video\blend\proto_lite.blend` (`blender/make_lite.py`, 1K textures in `C:\AER1515_Video\blend\tex_1024`).
- Renders (local disk only, never OneDrive): `C:\AER1515_Video\renders\sections\<S>\####.png`, `<S>.mp4`, `prototype_vN.mp4`. v3 = first gray/gold version (latest complete render). v4 (sharp corners, sparse light, fast pops, no shake, rainbow real depth) was CANCELLED part-way; the builders already contain those changes.
- Real CA-1M panels: `video/real_panels.py` -> `C:\AER1515_Video\assets\generated\real\` (data_sample, depth_real(_bad), det2d_real, best_real + JSONs). S7/S9 walk clips: `blender/render_walk3.py` -> `assets\generated\walk3`.
- Benchmark: `blender/bench_frame.py -- <scene> <frame>`.

**How to render a prototype**
1. Rebuild sections in the live Blender (MCP), save copy to `C:\AER1515_Video\blend\Room_sections.blend`.
2. `blender.exe -b C:\AER1515_Video\blend\Room_sections.blend --python video/blender/make_lite.py -- --out C:\AER1515_Video\blend\proto_lite.blend`
3. `VER=vN JOBS=2 bash video/render_prototype.sh [scenes...]` (EEVEE, 50%, 2 Blenders in parallel; measured 59.5 min for all 8982 frames in v4). Cycles (`ENGINE=CYCLES`) ONLY for the final render.

**Performance facts (measured, S4 frame, 960x540)**: 0.70 s/frame = shadows ~0.35 s, fixed per-render overhead ~0.21 s, FG pass ~0.13 s; ray tracing 0.02 s, compositor ~0, animation eval 0.003 s. Earlier slowness = OneDrive syncing renders (31 GB RAM) + viewport holding full textures in VRAM. Halving shadow resolution: 0.70 -> 0.51 s (not adopted yet, needs a visual check). The sparse lighting (v3.1) removes 7 of 9 shadow-casting lights, so it should also be faster.

**Open items**
- (done in v4) v3.2 text/layout rules applied to every builder; S7/S9 rebuilt with the v3-palette figures from `C:\AER1515_Video\assets\figs\`.
- VO audio not recorded yet (2026-12-05): all beats are still script estimates at 2.5 words/s. When it exists: WhisperX
  transcribe + `make_timing.py retime`, rebuild, re-render. Check the total again: it must stay <= 9000 frames.
- S10 "Team: [names]" (need names); teammate VO -> WhisperX retime + audio in the edit. (Stock: done in v5.)
- best_real panel (LiDAR / ours / no depth on a real frame) generated but unused.
- Final: Cycles at 1920x1080 with full textures; consider low samples for frosted spans.

## v4: pacing + clean motion graphics (2026-12-05)
- Latest complete render: `C:\AER1515_Video\renders\prototype_v4.mp4`, 8982 frames = **4:59.4** (v3 was 9012 = 5:00.4, over the cap).
  Built copy `C:\AER1515_Video\blend\Room_sections.blend`, lite `C:\AER1515_Video\blend\proto_lite.blend`; live `Presentation.blend` holds the same
  builds (rebuilt in the session, not saved over by me; save it if you keep this version).
- Decisions (full spec: STYLE_AND_TIMING.md "Look v4"): no glass slabs (frosted room = backdrop, darkened/flattened/capped);
  plates only behind captions on sharp room shots; one caption or idea at a time, key phrases only; 5-step type scale;
  text/lines/images fade (6/5 frames) while 3D boxes and charts keep their 4-frame scale pops; only gold glows; removed
  slides, drift, pulses, slams, scan wipes, count-ups, typewriter, accent bars, underlines, uppercase captions.
- Pacing: every visual still starts on its cue in `timing/*.json` (beats unchanged; no audio yet). What changed is how much
  is on screen per beat: S1 12 tags -> 4 captions, S2 4 caption panels with 13 chips -> 5 single captions, S8 6 tags + 2 panels
  -> 7 sequential captions, S7 three stat chips -> one line that changes on each cue, S6 fps numbers land on "48 frames per
  second" / "against 17". S10 end card 150 -> 120 frames (only change to a section length).
- Fix: S9 table heading said "per-scene mAP" but shows per-frame values; now "Per-frame mAP on CA-1M".
- New helper: `blender/check_frames.py` (render check frames of a section in the live Blender: set `CHECK=(scene, [frames])`,
  exec; makes the scene the window's active scene before frame_set; writes `C:\AER1515_Video\scratch\chk\`).
- Lights (checked 2026-12-05): each section renders 2 lights + HDRI sky (`Light_Window` 450 W area + its own `S#_lamp_warm`
  220 W point). `Light_Ceiling_1..5` still exist in the room but are hide_render in every section (not deleted: room objects).
- Performance (measured from the v4 render logs, EEVEE, 960x540 = 50%, lite file, 2 Blenders in parallel): 0.55-0.82 s/frame
  per section (mean ~0.75; S9 0.55), wall time **59.5 min** for 8982 frames (20:55 -> 21:54). The old "~35 min" estimate was
  wrong. Halving shadow resolution measured 0.70 -> 0.51 s/frame earlier (not adopted; needs a visual check) would save ~15 min.
- `video/` is not tracked in git. The v3 builders (before this pass) are kept in `C:\AER1515_Video\archive\v3_builders\`.

## v5: one local folder, no camera shake, real stock, timing audit (2026-12-06)
**Folder layout** (user: "keep them in one clean windows local folder"). Nothing new goes to OneDrive or `C:\tmp`.
```
C:\AER1515_Video\
  blend\      Room_sections.blend (built copy), proto_lite.blend + tex_1024\ (render copy)
  assets\     generated\ (real CA-1M panels, walk3 clips, depth/det2d stills; moved out of OneDrive), figs\,
              stock\raw (Pexels downloads) + stock\cut (slot-length clips) + SOURCES.txt, synthetic_raw\ (walk export)
  renders\    prototype_v3/v4.mp4, sections\ (per-section MP4s + PNG frames while rendering), old\ (v1, v2)
  scratch\    chk\ (check frames), logs\, prev_*.png
  archive\    v3_builders\, script_v2_before_v5.md, Room_export.blend, old .blend1 copies
```
- Moved there on 2026-12-06: `C:\AER1515_Work`, `C:\AER1515_Renders` (PNG frames deleted, MP4s kept), the scratch in `C:\tmp`
  (now empty; the folder stays because the Blender MCP `look` tool writes there), and from OneDrive the agent-made
  `generated\`, `renders\`, `stock\SOURCES.txt` and `Blender_Scene\Room_v1_sections.blend(1)`. All script paths updated; the
  live session's 19 images were remapped to the new paths. `C:\AER1515_Renders\prototype_v4.mp4` was locked (open in a
  player), so it was copied; delete the original and the empty `C:\AER1515_Renders` folder when it is closed.
- **Camera shake / jitter: measured, then removed.** The rendered v4 showed jerky frames in S1, S2, S5, S8 and S9; the cause
  was `cam_poses` (Bezier keys at uneven spacing, Euler channels interpolated per axis: speed spikes and sway), plus NOISE
  modifiers (handheld shake) on `WalkCam`, baked into the S7/S9 walk clips.
  - `cam_poses` now keys every frame (LINEAR), re-aims at the look-at target each frame (Z up, no roll), eases each move
    with cosine ramps over the first/last 30% (zero velocity and acceleration at stops, peak 1.43x the average speed),
    supports `'via'` waypoints (Catmull-Rom, no stop) and per-frame `lens`. Waypoints one frame apart are hard cuts.
  - S1: one constant-speed move per cut shot. S5: the 1 s crash zoom into the cup and the pull-back are hard cuts inside
    focus changes; the stage scale follows the lens per frame. S8: the 4 deg/frame orbit is three held shots, cut on the
    caption changes. S2: the far-side orbit is spread over 214 frames (peak 3.1 -> 1.3 deg/frame). S9: reposition inside
    the defocus (20 frames).
  - WalkCam NOISE modifiers removed in the live file (room object, nothing deleted); `build_scene.py` no longer adds them.
    walk3 clips re-rendered (165 s for 3 x 301 frames) through `WalkCamSmooth`, a per-frame copy of WalkCam with position
    and view direction Gaussian-smoothed (sigma 8 frames); WalkCam itself is unchanged because the synthetic results come
    from it. Measured: no shake (acceleration never flips), but the walk's own turn still peaks at 3.3 deg/frame (a real
    turn, not jitter; the clips are shown small). Option if it still reads as fast: play the clips at half speed.
  - Measured after (every section): acceleration never flips frame to frame (shake = 0); peak rotation <= 0.6 deg/frame
    except the S2 orbit (1.3, smooth bell) (numbers from the live-Blender camera check, 2026-12-06).
- **Stock** (Pexels links from the user): `stock_prep.py` cuts every source to its slot from `timing/S1_Motivation.json`
  "stock" (written by the S1 builder): 1920x1080, 30 fps, +2 spare frames. Photos: 16:9 crop, 4x supersampled slow push-in
  (zoompan alone steps whole pixels). The 24 fps Quest clip is frame-blended to 30. Both videos measured steady (Quest
  background frame-difference 0.09 raw vs 0.19 stabilised, robot 0.16 px), so no stabiliser; `"stab": true` is available.
  `overlay_stock.py` lays them over the rendered S1 with hard cuts (frame-exact; `tpad` alignment, verified at every cut);
  `render_prototype.sh` runs it after encoding. Slots (estimates, all >= 2 s): Vision Pro photo 241-300, Quest 301-360,
  ClicBot robot 361-450, phone photo 769-858. Placeholder tags removed. No robot-POV clip: the low room shot does the
  match-cut. Credits on S10: "Stock photos and video: Pexels".
- **Timing audit** (`blender/audit_timing.py`, live Blender, no render): every text span's real on-screen interval from
  fades, pops, ancestors and hide_render; needs max(2 s, chars/15) s. v4 build: 53 spans too short (worst: "1 cm" 0.7 s,
  "Where's my mug?" 0.8 s, S2 object names 0.9-1.4 s, "Averaged: one fused box" 0.9 s, "YOLOE: 12 boxes" 0.7 s).
  v5: 6, all marginal (5 within 0.15 s; S6 "YOLOE" is a colour swap of a label already on screen; S10 credits 3.7 s).
  Rules used: items appear 3 frames before their cue; hold until the next item in the same place replaces them; groups
  (lists, labels, numbers) appear together; a card may hold up to ~0.8 s into the next cue to give its last item 2 s;
  anything still short is merged or cut. Per-section changes are in STYLE_AND_TIMING.md "v5".
- **Missing bar**: S5 "Single-image depth" left DA3-Nested's slot empty (intentional reveal). It now holds a gray outlined
  placeholder with "?" until card D shows the gold 0.162 bar. Also fixed: not-yet-grown bars rendered as a dark sliver
  on the baseline (`bar_grow` keeps them render-hidden until they start); S2's 887 counter no longer counts up.
- **Scene descriptions**: the VISUAL blocks and section times in `script_v2.md` now describe build v5 (VO words unchanged,
  checked by diff; old copy in `archive\script_v2_before_v5.md`).
- Section lengths unchanged: total 8982 frames = 4:59.4.

## v6 (2026-12-06): real VO, user's cut selection, semi-final
- **VO takes:** Ogo for S1–S7 and S9, Rayan for S8 (the only S8 take) = 2 speaker switches, Rayan ~26 s. Rayan's other takes
  were not used: S4 says "0.126" (should be 0.216), S5 says "does **not** need the camera to move" (reverses the finding),
  S1 says "how much of that depth", S2/S6/S7/S9 have garbled terms. Raw WAVs: `C:\AER1515_Video\assets\audio\raw`.
- **VO edit** `video/audio_prep.py [tempo]` -> `assets\audio\vo\<S>.wav`: pauses found from the audio energy (< -48 dBFS),
  not from WhisperX word times (numbers like "0.05 to 0.5" get squeezed timestamps, so word gaps lie); every silent run
  > 0.30 s is cut to 0.30 s at its quietest points with 12 ms equal-power fades; cuts: S7 "That being said,", S9 "and have
  better detection"; then high-pass 70 Hz, 2.5:1 compression, rubberband tempo 1.08 (pitch kept), loudnorm -16 LUFS.
  1.08 is what fits 5:00: tightened speech is 318 s at 1.0. Kept "0.162 IOU" (S5): no gap to cut it cleanly.
- **Retime:** WhisperX on the edited files (words/<S>.json), make_timing.retime with offset = first word, tail = to file end;
  hand-set beats where the take's wording differs (S7 all, S3 10 cm/1 cm, S5 over 40, S2 887, S9 limits/bottleneck).
  Old script-estimate timings archived in `C:\AER1515_Video\archive\timing_v5_script_estimates`. Total 8978 frames = 4:59.3.
- **Mix:** `video/mix_audio.py <video> <out>` places each section's VO at its section start; one sound effect only (first
  0.3 s of the soft UI pop under the S7 0.188 reveal, ~10 dB under the voice). Mix measures -16.3 LUFS.
- **Cuts chosen by the user:** S2 simulated tiles removed, real CA-1M frame changed to scene 47115543 f400 (old frame's
  LiDAR was mostly the view out of a window); S3 four stacked PR curves removed; S6 confidence slider removed, speed card
  removed, paired chart stays to the end with a glowing gold frame on YOLOE's best bar and fps under each name; S7 three
  clips start together; S8 depth-point dots removed; S9 synthetic walk clip replaced by a real CA-1M clip with our per-frame
  boxes (`video/real_extra.py clip ca1m-val-47115543 370 60` -> walk3\real_ours, 10 fps held x3), clip and figure enlarged.
  Kept: S2 class-agnostic card, S5 multi-view card, S9 summary table (its 'bottleneck' caption removed: not in Ogo's take).
- `video/real_extra.py`: real_panels.py reads argv[1] as its output folder; real_extra resets OUT after the exec.
- **Render speed at 1920x1080 (measured):** EEVEE (2K lite) ~2.2 s/frame, Cycles 64 spp + OptiX denoise (full textures)
  ~2.4-3.0 s/frame, both + ~40 s start-up per section. Full Cycles 1080p = ~6-7 h on one job.

## v7 (2026-12-06 evening): natural-speed VO, final render
- User feedback on v6 audio: too fast, quality dropped, pops at every join, number endings clipped. `audio_prep.py` rewritten
  (v1 archived in `C:\AER1515_Video\archive\audio_prep_v1_tempo108.py`): no time-stretch for Ogo, no compressor, 40 ms
  room-tone crossfades, edit points from audio energy, pauses > 0.5 s -> 0.4 s, beat before "Thanks for watching" kept 0.8 s.
- Takes (user): Ogo S1, S3-S6, S9 (+ re-recorded ending `end_redone.mp3`); Rayan S2, S7 (rubberband 1.09, he speaks slower;
  his accent confuses WhisperX, so S2/S7 cues were checked by hand), Rayan S8. 4 speaker switches (user's latest choice).
- Sentence cuts (user, `timing/vo_cuts.json`): S1 "Sensors fail…" (needed for 5:00), S2 class-agnostic, S5 camera motion,
  S6 "no detector beats OWLv2…", S7 "depth alone closes 55%". Their cards were removed from the builders.
  NEVER cut S3 "3D IoU is harsh" (user: very important).
- Total 8993 frames = 4:59.8 (S10 end card 105 frames).
- Final: `video/render_final.sh` - Cycles 1920x1080, full textures, 8 spp + OptiX denoise, compositor on GPU, persistent
  data, resume (use_overwrite False); 0.69 s/frame measured; one job (parallel jobs gave no throughput). Per-section review
  files with audio in `C:\AER1515_Video\review\`, film `C:\AER1515_Video\renders\AER1515_final_v6.mp4`.
- cam_poses now warns when waypoint frames are out of order (a retime put S2's room-map hold after the next waypoint).

## v7 (2026-12-06, final night)
- Post (no render cost), in finish_final.sh: hqdn3d=0:0:6:6 temporal denoise (8 spp OptiX shimmer) + warm S-curve grade +
  PI/7 vignette (timing/grade_filter.txt). S4/S10 (and any section listed in FLASH) also get tmedian=radius=1: their Cycles
  frames had isolated one-frame flashes of the blurred room behind the card (19 in S4, 8 in S10 -> 1 and 0 after).
  fix_flashes.py is the detector (dry run) / per-frame alternative.
- S1: Vision Pro and Quest side by side (half frames) from vision_pro-30 to robots, so each is on screen when named.
- S6 card A: the single test frame replaced by two real CA-1M clips with YOLOE boxes (gold), back to back:
  scene 42897552 (the room-map scene; its densest 30 frames, 25.6 boxes/frame) for frames 1-90, then scene 45663113
  (41.2 boxes/frame) to the card's end. real_extra.py det2d makes them (assets/generated/walk3/det_a, det_b).
  Built into C:\AER1515_Video\blend\Room_sections_v7.blend (the running S2/S7 render read Room_sections.blend).
- Queue lesson: a waiter that pgreps a pattern contained in its own command line never exits (cost 30 min of GPU time).
