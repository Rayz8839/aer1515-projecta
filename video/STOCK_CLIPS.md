# Stock clips to source

**Status (2026-12-06):** four Pexels items are in use (links in `C:\AER1515_Video\assets\stock\SOURCES.txt`, files in `raw\`):
`s1_01_visionpro` (photo, Vision Pro on a stand, cropped 16:9 + slow push-in), `s1_02_quest` (video, person in a Quest
headset, cropped from portrait), `s1_03_robot_home` (video, ClicBot kitchen robot), `s1_06_phone_ar` (photo, phone filming
a kitchen). `python3 video/stock_prep.py` cuts them to their slots; the slots, crops and in-points live in the S1 builder.
Not sourced (covered by our own room): `s1_04_robot_pov` (the low room shot makes the match-cut), `s1_05_mug`, `s1_07_prerecorded`,
and all optional S2/S9/S10 clips. To add one: drop it in `raw\`, add its URL to SOURCES.txt, add an entry to `stock` in
`S1_Motivation.py`, rebuild S1, run stock_prep.py.

Save into `C:\AER1515_Video\assets\stock\` using the file names below. A few candidates per slot is fine (`s1_02_quest_a.mp4`, `_b`, …); I'll pick by sampling frames.

**Specs:** 1080p or higher; 24, 25 or 30 fps (I'll conform everything to 30); 4–10 s long (we use 2–4 s of each); no burnt-in watermark or text; landscape.
**Sources:** Pexels, Pixabay, Mixkit and Coverr are free with no attribution needed. For branded Apple/Meta footage, use clips marked "editorial", or the companies' own press/newsroom b-roll.
**Credits:** keep each clip's page URL in `stock/SOURCES.txt` (one line per file); they go in the end card.

## S1: motivation (0:00–0:45), the essential set

| File | What to search | Used for | Notes |
|---|---|---|---|
| `s1_01_visionpro` | "Apple Vision Pro", "mixed reality headset woman living room" | "Apple's Vision Pro" | Ideally a person using it at home with hand gestures. Generic MR footage works if no branded clip is available. |
| `s1_02_quest` | "Meta Quest 3", "VR headset passthrough", "person VR headset home" | "Meta Quest" | A wearer reaching for or interacting with something in a room is best. |
| `s1_03_robot_home` | "home robot", "service robot kitchen", "robot vacuum living room", "humanoid robot household" | "robots that map a room" | Robot moving through a home, roughly eye-level or low camera. |
| `s1_04_robot_pov` | "first person walking through apartment", "POV walking into kitchen", "gimbal walk living room" | match-cut into our Blender room | Slow, smooth forward walk into a kitchen or dining room, camera ~1.5 m high. This one matters most, because the match-cut depends on matching the motion. |
| `s1_05_mug` | "hand picking up mug kitchen counter", "coffee mug on table close up" | "where's my mug?" | Optional; our tea-set close-up can stand in. |
| `s1_06_phone_ar` | "AR app phone scanning room", "phone camera pointing at furniture" | "Cheap devices don't have one" | A phone or cheap device filming a room: shows the camera-only setting. |
| `s1_07_prerecorded` | "home video handheld footage living room" | "pre-recorded video has none" | Optional. Grainy/handheld is good; it signals "just a video". |

## Optional (use if found, otherwise Blender covers it)

| File | Search | Used in |
|---|---|---|
| `s2_01_ipad_lidar` | "iPad Pro LiDAR scanning room", "3D scan app iPad" | S2, CA-1M card ("iPad video … LiDAR") |
| `s2_02_laser_scanner` | "terrestrial laser scanner tripod indoor", "FARO scanner" | S2, "3D boxes annotated on a laser scan" |
| `s9_01_robot_explore` | "robot navigating home hallway", "mobile robot approaches table" | S9, "as it explores and gets closer" |
| `s10_01_bg` | "abstract dark particles loop" | end-card background (or I render one) |

## Not needed from stock (we render these)
The room, the tea set, all 3D boxes, depth maps, the pipeline diagram, IoU/PR animations and charts.
