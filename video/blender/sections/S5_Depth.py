# S5_Depth builder. Run in live Blender: exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\sections\S5_Depth.py").read())
ROOT = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video"
exec(open(ROOT + r"\blender\sections\_mg.py").read())
exec(open(ROOT + r"\blender\sections\_mg_ext.py").read())
T = load_beats('S5_Depth'); B = T['beats']; LEN = T['length']
SC = make_section_scene('S5_Depth', LEN)
# frosted card camera: west end of the room, looking east across the dining table
cam = add_section_camera(SC, (.9, 3.4, 1.5), (3.0, 1.2, .9), drift=.03)
ST0 = make_stage(cam, dist=1.35, width_frac=.9)
# sharp shot for "ten centimetres at three metres": 3 m from the tea cup
cup = bpy.data.objects['tea_cup_small_01']; CUP = cup.matrix_world.translation.copy()
dirv = Vector((1.0, -.35, 0)).normalized()
CAMB = CUP + dirv*3.0 + Vector((0, 0, .45))
if CAMB.x > 6.0: CAMB = CUP - dirv*3.0 + Vector((0, 0, .45))
LOOKB = CUP + Vector((0, 0, .05))
cam.data.lens = 40
# v5: the 1 s crash zoom into the cup and the pull-back are hard cuts now (made during the frost change); slow drifts between
TC, MC = B['ten_cm'] - 3, B['multiview'] - 6
cam_poses(cam, [(1, (.9, 3.4, 1.5), (3.0, 1.2, .9)), (TC - 1, (1.0, 3.35, 1.5), (3.0, 1.2, .9)),
                (TC, tuple(CAMB), tuple(LOOKB)), (MC - 1, tuple(CAMB + Vector((0, 0, .08))), tuple(LOOKB)),
                (MC, (1.2, 3.3, 1.55), (3.2, 1.2, .9)), (LEN, (1.8, 3.2, 1.6), (3.2, 1.0, .9))],
          lens=[(1, 40), (TC - 1, 40), (TC, 78), (MC - 1, 78), (MC, 40)])
ST0_S = ST0.scale.x
# v5: lens keys are passed to cam_poses (per-frame, eased); the stage follows the lens every frame so cards keep their size
_lfc = next(fc for fc in _fcurves(cam.data.animation_data) if fc.data_path == 'lens')
for f_ in range(1, LEN + 1):
    ln = _lfc.evaluate(f_); ST0.scale = tuple(v*40/ln for v in (ST0_S, ST0_S, ST0_S)); ST0.keyframe_insert('scale', frame=f_)
for fc in _fcurves(ST0.animation_data):
    if fc.data_path == 'scale':
        for k in fc.keyframe_points: k.interpolation = 'LINEAR'
FROST_KEYS = [(1, .025), (TC-6, .025), (TC+6, 0), (MC-8, 0), (MC+4, .025)]   # each cut sits inside a focus change
lerp_pref('BEZIER')

# ---------------- bar chart (used twice)
BZ, K = -3.0, 19.0
SRC = (('No depth', .100, 'grey'), ('MoGe-2\nViT-S', .072, 'grey2'), ('DA3-Small', .083, 'grey2'), ('DA3-Metric', .101, 'grey2'),
       ('MoGe-3\nViT-G', .116, 'grey2'), ('DA3-Nested\n+ poses', .162, 'gold'), ('LiDAR', .216, 'teal'))
XS = [-6.3 + 2.1*i for i in range(7)]
def chart(ct, tag, items, fs):
    """items: indices into SRC; fs: appear frame for each"""
    bars = {}
    band = cube('band_'+tag, 14.6, .02, (.216-.100)*K, 'red', (0, .05, BZ+.100*K), ct, base=True, strength=1.0, solid=False, alpha=.12)
    l1 = polyline('l1_'+tag, [(-7.3, .03, BZ+.100*K), (7.3, .03, BZ+.100*K)], 'red', .012, 1.0, parent=ct)
    l2 = polyline('l2_'+tag, [(-7.3, .03, BZ+.216*K), (7.3, .03, BZ+.216*K)], 'teal', .012, 1.0, parent=ct)
    base = polyline('base_'+tag, [(-7.3, 0, BZ), (7.3, 0, BZ)], 'dim', .03, parent=ct)
    f_ = min(fs)
    for o in (band, l1, l2, base): pop(o, f_, None, 6)
    for i, f in zip(items, fs):
        nm, v, col = SRC[i]; x = XS[i]
        b = cube('b%d_%s' % (i, tag), 1.45, 1.45, v*K, col, (x, 0, BZ), ct, base=True, strength=.55, bevel=.05)
        bar_grow(b, f, v*K, 14)
        t = live_text('v%d_%s' % (i, tag), 'body', 'white', 3, True, 'CENTER', (x, 0, BZ+v*K+.45), ct)
        lerp_pref('LINEAR'); set_live(t, 1, v); lerp_pref('BEZIER'); pop(t, f+6, None, 6)
        l = text('l%d_%s' % (i, tag), nm, 'body', 'stone', False, 'CENTER', (x, 0, BZ-.65), ct); pop(l, f, None, 6)
        bars[i] = (b, t, l)
    return bars

# ---------------- card A: single-image depth barely helped
STAGE = ST0
cA, ctA = panel(ST0, 1, B['ten_cm']-16, (15.6, 8.8), (0, 0, 0), 'A')
heading(ctA, 'Single-image depth', 4)
bA = chart(ctA, 'A', [0, 6, 1, 2, 3, 4], [4, 12, B['single_image']+30, B['single_image']+38, B['da3_metric']+4, B['moge']+4])
# v5: DA3-Nested's slot is not left empty. A gray translucent placeholder with "?" holds it until card D reveals the bar.
# an outlined gray slot (base to the LiDAR line) with a faint fill: "how far up will this one go?"
phr = rect('ph5o', XS[5]-.725, BZ, XS[5]+.725, BZ+.216*K, 'grey2', .03, ctA, 1.0, 'xz', -.75); pop(phr, 12, None, 6)
phf = plate('ph5f', 1.45, .216*K, (XS[5], -.74, BZ+.216*K/2), ctA, alpha=.35); pop(phf, 12, None, 6)
pop(text('phq', '?', 'title', 'grey2', True, 'CENTER', (XS[5], -.8, BZ+.216*K/2), ctA), 12, None, 6)
pop(text('phl', SRC[5][0], 'body', 'stone', False, 'CENTER', (XS[5], 0, BZ-.65), ctA), 12, None, 6)
def callout(name, txt, col, loc, f0, f1=None, size='body', parent=None):
    o = text(name, txt, size, col, True, 'CENTER', loc, parent); pop(o, f0, f1, 6); return o
callout('gap_t', 'Depth gap', 'red', (-5.2, 0, BZ+.158*K), B['single_image']+8, None, 'body', ctA)
callout('c_u9', '8.7% error', 'white', (XS[3], 0, BZ+.216*K+.45), B['under9']-6, B['one_pct']-1, 'body', ctA)
callout('c_1', 'closes 1%', 'red', (XS[3], 0, BZ+.216*K+.45), B['one_pct'], None, 'body', ctA)
callout('c_m7', '7.0% error', 'white', (XS[4], 0, BZ+.216*K+.45), B['moge']-3, B['fourteen']-1, 'body', ctA)
callout('c_14', 'closes 14%', 'red', (XS[4], 0, BZ+.216*K+.45), B['fourteen'], None, 'body', ctA)
STAGE = ST0

# ---------------- room shot: ghost cup, 10 cm at 3 m
STAGE = None
ghost = bpy.data.objects.new(P+'ghost', cup.data); SC.collection.objects.link(ghost); bg(ghost)
rgt = (LOOKB - CAMB).cross(Vector((0, 0, 1))).normalized()
ghost.matrix_world = cup.matrix_world.copy(); ghost.location = ghost.location + rgt*0.10
ghm = mat('ghostm', 'red', 1.4, alpha=.75)
for sl in range(len(ghost.material_slots)): ghost.material_slots[sl].link = 'OBJECT'; ghost.material_slots[sl].material = ghm
pop_s = ghost.scale.copy()
scale_seq(ghost, [(1, 0), (B['ten_cm']+10, 0), (B['ten_cm']+16, 1), (B['multiview']-12, 1), (B['multiview']-8, 0)], tuple(pop_s))
STAGE = ST0
caption('cB', 'A few % error at 3 m = 10 cm', B['ten_cm']+8, B['multiview']-10, 'white', 'head', parent=ST0)

# ---------------- card C: multi-view, sixteen frames + poses
STAGE = ST0
cC, ctC = panel(ST0, B['multiview'], B['halves']-6, (15.6, 8.8), (0, 0, 0), 'C')
heading(ctC, 'Multi-view depth: DA3-Nested', B['multiview']+2)
imgs = ['00094', '00208', '00304', '00400', '00520']
tw, th = 1.72, 1.29
def fpos(i): return (-6.4 + 1.83*(i % 8), 0, 2.35 - 1.5*(i//8))
for i in range(16):
    t = img_plane('fr%d' % i, GEN + r"\depth\%s_rgb.png" % imgs[i % 5], tw, th, ctC, fpos(i), 1.4)
    pop(t, B['da3n'] + 2*i, None, 6)
PZ = -1.35
def ppos(u): return (-6.3 + 12.6*u, 0, PZ + .4*math.sin(u*5.5))
path = polyline('path', [ppos(i/60) for i in range(61)], 'gold', .03, 2.0, parent=ctC); grow(path, B['poses'], B['poses']+30)
for i in range(16):
    c_ = cube('pose%d' % i, .22, .22, .22, 'gold', ppos(i/15), ctC, strength=2.0, solid=False); pop(c_, B['poses'] + 2*i, None, 6)
o = text('m3', 'Poses give metric scale', 'head', 'gold', True, 'CENTER', (0, 0, -2.9), ctC); pop(o, B['poses']+20, None, 6)
# stepping highlight: frame outline + pose marker walk through the 16 frames together
hl = rect('hl', -tw/2, -th/2, tw/2, th/2, 'white', .035, ctC, 2.0, 'xz', -.02)
mk = cube('mk', .36, .36, .36, 'white', (0, 0, 0), ctC, strength=2.0, solid=False)
lerp_pref('CONSTANT')
for i in range(16):
    f = B['poses'] + 34 + 7*i
    hl.location = fpos(i); hl.keyframe_insert('location', frame=f)
    mk.location = ppos(i/15); mk.keyframe_insert('location', frame=f)
lerp_pref('BEZIER')
scale_seq(hl, [(1, 0), (B['poses']+32, 0), (B['poses']+34, 1), (B['halves']-12, 1), (B['halves']-8, 0)])
scale_seq(mk, [(1, 0), (B['poses']+32, 0), (B['poses']+34, 1), (B['halves']-12, 1), (B['halves']-8, 0)])

# ---------------- card E (v5): LiDAR vs our depth map, error 8.7% -> 4.3%. One group, held into "reaches 0.162".
STAGE = ST0
EH = B['halves'] - 3; EX = B['reaches'] + 24
cE, ctE = panel(ST0, B['halves']-6, EX, (15.6, 8.8), (0, 0, 0), 'E')
heading(ctE, 'Depth maps: LiDAR vs ours', EH)
footnote('realE', 'Real CA-1M test frame', EH, None, ctE)
th = 4.2; tw = th*.75   # real CA-1M frame (portrait)
for i, (nm, fn, lbl, col) in enumerate((('perf', 'lidar', 'LiDAR', 'teal'), ('da3n', 'da3nested', 'DA3-Nested (ours)', 'gold'))):
    x = -2.6 + 5.2*i
    t = img_plane('dm_'+nm, REAL + "depth_real_%s.png" % fn, tw, th, ctE, (x, 0, .85), 1.5); pop(t, EH, None, 6)
    l = text('dml_'+nm, lbl, 'body', col, True, 'CENTER', (x, 0, .85 - th/2 - .4), ctE); pop(l, EH, None, 6)
eZ = -2.55
w1, w2, w3 = text_w('8.7%', 'title', True), text_w('\u2192', 'title'), text_w('4.3%', 'title', True)
x0 = -(w1 + w2 + w3 + .7)/2
e1 = text('e1', '8.7%', 'title', 'grey2', True, 'LEFT', (x0, 0, eZ), ctE)
e2 = text('e2', '\u2192', 'title', 'stone', False, 'LEFT', (x0 + w1 + .35, 0, eZ), ctE)
e3 = text('e3', '4.3%', 'title', 'gold', True, 'LEFT', (x0 + w1 + w2 + .7, 0, eZ), ctE)
el = text('e4', 'depth error', 'body', 'stone', False, 'CENTER', (0, 0, eZ - .75), ctE)
for o in (e1, e2, e3, el): pop(o, EH, None, 6)

# ---------------- card D: 0.162, 54% of the gap
STAGE = ST0
cD, ctD = panel(ST0, EX, LEN, (15.6, 8.8), (0, 0, 0), 'D')
bD = chart(ctD, 'D', [0, 1, 2, 3, 4, 6, 5], [EX+2]*6 + [EX+8])   # the same chart, now with the gold DA3-Nested bar
big = text('big54', '54%', 'display', 'gold', True, 'CENTER', (-3.2, 0, 2.6), ctD); pop(big, B['fifty4']-14, None, 6)
o = text('big54s', 'of the depth gap closed', 'head', 'white', False, 'LEFT', (-3.2 + text_w('54%', 'display', True)/2 + .4, 0, 2.45), ctD); pop(o, B['fifty4']-12, None, 6)

# v6: camera-motion card removed with its VO sentence
STAGE = None
restore_scene(); SC.frame_set(1)
print('S5 built', len(SC.objects), 'objects; gt_id', sum(1 for o in bpy.data.objects if 'gt_id' in o.keys()))
