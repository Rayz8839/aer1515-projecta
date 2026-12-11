# S1_Motivation builder. Run in live Blender: exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\sections\S1_Motivation.py").read())
# Stock shots (real clips/photos) are written to timing/S1_Motivation.json "stock"; video/stock_prep.py cuts them, the edit overlays them.
ROOT = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video"
exec(open(ROOT + r"\blender\sections\_mg.py").read())
exec(open(ROOT + r"\blender\sections\_mg_ext.py").read())
import math, random, json
T = load_beats('S1_Motivation'); B = T['beats']; LEN = T['length']
# ---- stock (v5): real clips/photos, overlaid in the edit (ffmpeg for previews, the EDIT scene for the final), so their
# colours stay untouched by AgX/frost. Every stock shot is at least 2 s; the product shots lead their cue by up to 1.6 s
# because "Vision Pro, Meta Quest, and robots" is only 2.4 s of VO. video/stock_prep.py cuts the sources to these lengths.
STK = r"C:\AER1515_Video\assets\stock" + "\\"
VP_AT = B['vision_pro'] - 30; QS_AT = VP_AT; RB_AT = B['robots']; RB_END = min(RB_AT + 66, B['mug'] - 6)   # v7: Vision Pro + Quest side by side from just before 'Vision Pro' to 'robots' (in sync with the VO)
stock = [dict(slot='s1_01_visionpro', file=STK + r"cut\s1_01_visionpro.mp4", at=VP_AT, len=RB_AT - VP_AT, half='L',
              src=STK + r"raw\p_30172648.jpg", kind='photo', crop=[0, 2589, 4163, 2342], zoom=[1.0, 1.06]),
         dict(slot='s1_02_quest', file=STK + r"cut\s1_02_quest.mp4", at=QS_AT, len=RB_AT - QS_AT, half='R',
              src=STK + r"raw\v_7236941.mp4", kind='video', crop=[120, 330, 1200, 675], t_in=3.0),   # tripod shot: measured steady, no stabiliser
         dict(slot='s1_03_robot_home', file=STK + r"cut\s1_03_robot_home.mp4", at=RB_AT, len=RB_END - RB_AT,
              src=STK + r"raw\v_9029382.mp4", kind='video', crop=[0, 0, 3840, 2160], t_in=0.5),
         dict(slot='s1_06_phone_ar', file=STK + r"cut\s1_06_phone_ar.mp4", at=B['cheap'], len=90,
              src=STK + r"raw\p_30332467.jpg", kind='photo', crop=[0, 156, 3000, 1688], zoom=[1.0, 1.05])]
if T.get('stock') != stock:
    T['stock'] = stock; json.dump(T, open(ROOT + r"\timing\S1_Motivation.json", 'w'), indent=1, ensure_ascii=False)

SC = make_section_scene('S1_Motivation', LEN, viz=False, exposure=-0.4)
cam = add_section_camera(SC, (5.6, .5, 1.5), (2.6, 1.8, 1.0), drift=.0, lens=32)
ST0 = make_stage(cam, dist=1.4, width_frac=.88, drift=.0)
Q = B['question']
FROST_KEYS = [(1, 0), (Q - 14, 0), (Q + 4, .025)]

# ---- camera: cuts between shots, smooth push-in for "where's my mug" (no handheld shake)
poses = []
def shot(f0, f1, l0, l1, t0, t1, amp=0.0):
    # v5: no shake (amp ignored); one constant-speed move per cut shot, sampled per frame by cam_poses
    poses.append((f0, tuple(l0), tuple(t0))); poses.append((f1, tuple(l1), tuple(t1)))
V = B['vision_pro']; QU = B['quest']; RB = B['robots']; MG = B['mug']; DS = B['depth_sensor']; RD = B['remove_depth']
shot(1, 96, (5.6, .5, 1.5), (4.6, .8, 1.45), (2.6, 1.8, 1.0), (2.7, 1.8, 1.0))
shot(97, 192, (1.3, 2.6, 1.4), (1.9, 3.0, 1.45), (2.0, 4.2, 1.0), (2.4, 4.2, 1.1))
shot(193, V - 1, (3.8, 3.7, 1.3), (4.5, 3.4, 1.3), (5.6, 2.0, .8), (5.6, 1.9, .9))
shot(V, QU - 1, (4.6, 2.6, 1.5), (4.1, 2.5, 1.5), (5.6, 1.9, .7), (5.6, 1.9, .8), .004)
shot(QU, RB - 1, (1.6, 3.2, 1.5), (2.1, 3.3, 1.5), (2.0, 4.2, .9), (2.4, 4.2, .9), .004)
shot(RB, MG - 1, (5.4, .7, .45), (3.7, 1.2, .5), (2.9, 1.8, .6), (2.8, 1.8, .6))
shot(MG, MG + 150, (4.8, 3.1, 1.5), (3.5, 2.4, 1.2), (2.8, 1.8, .85), (2.8, 1.8, .85), .012)   # push-in to the table
shot(MG + 151, DS - 1, (3.5, 2.4, 1.2), (3.0, 2.9, 1.2), (2.8, 1.8, .85), (2.6, 1.8, .9), .006)
shot(DS, RD - 1, (1.0, 3.6, 1.5), (3.0, 3.4, 1.5), (3.0, 1.5, .9), (4.5, 1.8, .9))
shot(RD, Q - 1, (4.6, 2.8, 1.5), (4.0, 2.7, 1.45), (2.7, 1.8, .85), (2.7, 1.8, .85), .003)
shot(Q, LEN, (4.6, 2.8, 1.5), (4.2, 2.6, 1.45), (2.7, 1.8, .85), (2.7, 1.8, .85))
cam_poses(cam, poses, ease=False)

# ---- world-space boxes (BG layer)
STAGE = None
gtb = walk_boxes('gt', 'Box_GT', [(1, 1), (MG + 4, 1), (MG + 110, 600)], accum=True, col='white', radius=.006, f_in=MG, f_out=Q + 24)
# per-frame (not accumulated) no-depth guesses: a few wrong boxes per frame next to the white GT, instead of 3.8k boxes swamping the shot
red = walk_boxes('nodepth', 'Box_yoloe_nodepth_frame', [(1, 280), (RD, 280), (Q, 400)], accum=False, col='red', radius=.007, f_in=RD, f_out=Q + 24)
# depth-sensor sweep: thin translucent teal plane passing through the room
sw = cube('sweep', 6.0, .02, 2.6, 'teal', (3.0, .2, 1.3), None, strength=2.5, solid=False, alpha=.28); bg(sw)
lerp_pref('LINEAR')
for f, y in ((DS - 1, .1), (B['cheap'] + 4, 4.3)): sw.location = (3.0, y, 1.3); sw.keyframe_insert('location', frame=f)
lerp_pref('BEZIER')
scale_seq(sw, [(1, 0), (DS - 1, 0), (DS + 4, 1), (B['cheap'], 1), (B['cheap'] + 4, 0)])   # one pass; the phone photo covers the cut
STAGE = ST0

# ---- UI (v4): one centred lower-third at a time, key phrases only
footnote('syn', 'Synthetic Blender scene. Results are real CA-1M data unless marked.', 10, VP_AT - 6, ST0, back=True)
# v5 timing: each caption appears 3 frames before its cue and holds until the next one replaces it (>= 2 s each)
caption('m1', "\u201cWhere\u2019s my mug?\u201d", MG - 3, B['lifts'] - 9, 'white', 'title')
caption('b1', 'Boxer lifts 2D detections into metric 3D boxes', B['lifts'] - 3, DS - 9)
caption('d1', 'Depth sensor', DS - 3, B['cheap'] - 1, 'white')   # white: teal-on-teal over the sweep was unreadable
caption('r1', 'No depth: accuracy drops by more than half', RD - 3, Q - 8, 'red')
# ---- the question, straight on the frosted room
card, ct = panel(ST0, Q, LEN, (15.0, 5.4), (0, 0, .4), 'q')
lab = text('qlab', 'Camera + IMU only', 'head', 'gold', True, 'CENTER', (0, 0, 1.9), ct); pop(lab, B['camera_imu'] - 4, None, 6)
t1 = text('q1', 'How much of the gap can we close,', 'title', 'white', True, 'CENTER', (0, 0, .55), ct); pop(t1, B['camera_imu'] + 20, None, 6)
t2 = text('q2', 'and which component closes it?', 'title', 'white', True, 'CENTER', (0, 0, -.75), ct); pop(t2, B['component'] - 6, None, 6)
cr = text('course', 'Course link: lectures 10\u201311 (2D/3D detection), depth, multi-view geometry, evaluation metrics', 'note', 'stone', False, 'CENTER', (0, 0, -4.1), ST0)
pop(cr, B['camera_imu'] + 40, None, 8)
STAGE = None
restore_scene(); SC.frame_set(1)
print('S1 built', len(SC.objects), 'objs; gt_id', sum(1 for o in bpy.data.objects if 'gt_id' in o.keys()))
