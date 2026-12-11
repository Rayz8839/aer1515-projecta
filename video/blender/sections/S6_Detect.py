# S6_Detect builder. Run in live Blender: exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\sections\S6_Detect.py").read())
ROOT = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video"
exec(open(ROOT + r"\blender\sections\_mg.py").read())
exec(open(ROOT + r"\blender\sections\_mg_ext.py").read())
T = load_beats('S6_Detect'); B = T['beats']; LEN = T['length']
SC = make_section_scene('S6_Detect', LEN)
cam = add_section_camera(SC, (5.3, 3.5, 1.5), (3.0, 1.6, .9), drift=.035, push=.05)
ST0 = make_stage(cam, dist=1.35, width_frac=.9)
lerp_pref('BEZIER')
def tx(name, body, size, col, x, z, f, f1=None, parent=None, bold=False, align='CENTER'):
    o = text(name, body, size, col, bold, align, (x, 0, z), parent); pop(o, f, f1, 6); return o

# ---------------- card A: four detectors on a real CA-1M frame
STAGE = ST0
CB = B['cutoff'] + 12   # v5: card A holds 0.4 s into "cutoff" so the YOLOE frame is readable
cA, ctA = panel(ST0, 1, CB, (15.6, 8.8), (0, 0, 0), 'A')
heading(ctA, 'Four 2D detectors', 2)
IMW = 9.0; IMH = IMW*.75; IX, IZ = -2.6, -.15
# v7: two real CA-1M videos (YOLOE boxes, gold), one after the other: the room-map scene, then a busier, different scene
SW = 90   # scene 1's dense stretch is 30 source frames (3 s); scene 2 is busier throughout
im = seq_plane('detA', 'det_a', IMW, IMH, ctA, (IX, 0, IZ), f_start=1, n=90, strength=1.6); pop(im, 3, SW + 1, 6)
im2 = seq_plane('detB', 'det_b', IMW, IMH, ctA, (IX, -.004, IZ), f_start=SW, n=138, strength=1.6); pop(im2, SW - 2, None, 6)
footnote('realA', 'Real CA-1M video, scene 42897552', 6, SW, ctA, (5.3, 0, -3.0))
footnote('realB', 'Real CA-1M video, scene 45663113', SW + 2, None, ctA, (5.3, 0, -3.0))
# v5: box-count labels removed (not in the VO, 0.7 s on screen); the four names appear as one group
names = (('OWLv2-B', B['tested']-3), ('OWLv2-L', B['tested']-3), ('YOLO-World', B['tested']-3), ('YOLOE', B['tested']-3))
for i, (nm, f) in enumerate(names):
    tx('det%d' % i, nm, 'head', 'gold' if nm == 'YOLOE' else 'white', 5.3, 1.8 - 1.2*i, f, None, ctA, True)

# ---------------- card B: confidence cutoff (v6: slider removed, bars and the two statements only)
STAGE = ST0
cB, ctB = panel(ST0, CB, B['adds']+170, (15.6, 8.8), (0, 0, 0), 'B')
heading(ctB, 'Confidence cutoff', CB+2)
BZ, K = -2.6, 9.0
vals = (('Cutoff 0.25', .216, 'grey'), ('Cutoff 0.1', .243, 'steel'), ('True 2D boxes', .450, 'green'))
polyline('bbase', [(-.2, 0, BZ), (7.2, 0, BZ)], 'dim', .03, parent=ctB)
for i, (nm, v, col) in enumerate(vals):
    x = 1.3 + 2.6*i
    f = (CB+6, B['adds']-4, B['twelve']+4)[i]
    b = cube('bb%d' % i, 1.6, 1.6, v*K, col, (x, 0, BZ), ctB, base=True, strength=.55, bevel=.05); bar_grow(b, f, v*K, 14)
    t = live_text('bv%d' % i, 'body', 'white', 3, True, 'CENTER', (x, 0, BZ+v*K+.45), ctB); set_live(t, 1, v); pop(t, f+10, None, 6)
    tx('bl%d' % i, nm, 'body', 'stone', x, BZ-.55, f, None, ctB)
tx('p02', '+0.02', 'display', 'steel', -3.5, -.9, B['adds'], None, ctB, True)
tx('p12', 'closes only 12% of the gap', 'head', 'red', -3.5, -2.55, B['twelve'], None, ctB, True)

# ---------------- card C: detector chart (LiDAR / DA3-Nested), ceiling
STAGE = ST0
cC, ctC = panel(ST0, B['adds']+160, LEN, (15.6, 8.8), (0, 0, 0), 'C')
f0 = B['adds']+168
heading(ctC, 'Detectors, mAP at cutoff 0.1', f0-4)
lg1 = tx('lg_at', 'LiDAR depth', 'body', 'teal', -.35, 2.85, f0, None, ctC, True, 'RIGHT')
lg2 = tx('lg_bt', 'DA3-Nested depth', 'body', 'gold', .35, 2.85, f0, None, ctC, True, 'LEFT')
DET = (('OWLv2-B', .243, .184), ('OWLv2-L', .235, .180), ('YOLO-World', .213, .162), ('YOLOE', .249, .188))
BZ, K = -2.7, 10.0
polyline('cbase', [(-7.3, 0, BZ), (7.3, 0, BZ)], 'dim', .03, parent=ctC)
for i, (nm, a, b_) in enumerate(DET):
    x = -4.8 + 3.2*i
    for j, (v, col) in enumerate(((a, 'teal'), (b_, 'gold'))):
        f = f0 + 10*i + 3*j
        bx = x + (-.55 if j == 0 else .55)
        b = cube('cb%d%d' % (i, j), 1.0, 1.2, v*K, col, (bx, 0, BZ), ctC, base=True, strength=.55, bevel=.04); bar_grow(b, f, v*K, 14)
        t = live_text('cv%d%d' % (i, j), 'note', 'white', 3, True, 'CENTER', (bx, 0, BZ+v*K+.35), ctC); set_live(t, 1, v); pop(t, f+10, None, 6)
    tx('cl%d' % i, nm, 'body', 'stone', x, BZ-.55, f0+10*i, B['yoloe_match'] if nm == 'YOLOE' else None, ctC, nm == 'YOLOE')
tx('cl3g', 'YOLOE', 'body', 'gold', 4.8, BZ-.55, B['yoloe_match'], None, ctC, True)
cl = polyline('ceil', [(-7.3, 0, BZ+.450*K), (7.3, 0, BZ+.450*K)], 'green', .025, 1.4, parent=ctC); grow(cl, B['ceiling'], B['ceiling']+16)
tx('ceil_t', 'True 2D boxes: 0.450', 'body', 'green', -5.4, BZ+.450*K+.4, B['ceiling']+6, None, ctC, True)
tx('ceil_t2', 'The detector is the ceiling', 'head', 'white', 1.6, BZ+.450*K-.6, B['ceiling']+12, B['fps']-9, ctC, True)

# v6: the speed card is gone; the paired chart stays to the end. YOLOE (the best model) and its best bar get a glowing
# gold frame on "YOLOE matches"; each detector's speed appears under its name on "speed", all together.
YX = -4.8 + 3.2*3 - .55; YV = .249
gfr = rect('ybest', YX-.62, BZ, YX+.62, BZ+YV*K+.75, 'gold', .03, ctC, 2.2); pop(gfr, B['yoloe_match']-3, None, 6)
FPS_ = (17, 8, 40, 48)
for i, fp in enumerate(FPS_):
    tx('fps%d' % i, '%d fps' % fp, 'body', 'gold' if i == 3 else 'stone', -4.8 + 3.2*i, BZ-1.15, B['speed']-3, None, ctC, i == 3)
tx('ceil_x3', 'YOLOE: same accuracy, nearly 3\u00d7 faster', 'head', 'gold', 1.6, BZ+.450*K-.6, B['fps']-3, None, ctC, True)
STAGE = None
restore_scene(); SC.frame_set(1)
print('S6 built', len(SC.objects), 'objects; gt_id', sum(1 for o in bpy.data.objects if 'gt_id' in o.keys()))
