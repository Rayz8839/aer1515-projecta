# S2_Method builder. Run in live Blender: exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\sections\S2_Method.py").read())
ROOT = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video"
exec(open(ROOT + r"\blender\sections\_mg.py").read())
exec(open(ROOT + r"\blender\sections\_mg_ext.py").read())
import random
T = load_beats('S2_Method'); B = T['beats']; LEN = T['length']
SC = make_section_scene('S2_Method', LEN)
cam = add_section_camera(SC, (2.2, 1.7, 1.5), (3.0, 4.2, 1.0), drift=.03)
ST0 = make_stage(cam, dist=1.35, width_frac=.9)

# ---------------- walk-frame geometry (frame 208 of the walk: kitchen counter)
WF = 208
wsc = bpy.data.scenes['Scene']; _cur = wsc.frame_current
wsc.frame_set(WF); WM = wsc.matrix_world if False else bpy.data.objects['WalkCam'].matrix_world.copy(); wsc.frame_set(_cur)
Q = WM.to_quaternion(); G = WM.translation.copy()
D = Q @ Vector((0, 0, -1)); RGT = Q @ Vector((1, 0, 0)); UP = Vector((0, 0, 1))
WMi = WM.inverted()
det = json.load(open(GEN + r"\det2d\00208_yoloe.json")); IW, IH = det['W'], det['H']
FPX = 30.01 / 36.0 * IW                         # focal length in pixels
PD = .30; PW = PD * IW / FPX; PH = PW * IH / IW  # image plane distance / size in the walk-camera frame
def pl(u, v): return ((u/IW - .5)*PW, (.5 - v/IH)*PH)

# ---------------- camera path (v5: one even orbit A1 -> far side; it was 134 deg in 76 frames)
def shot(f, pos, look): return (f, tuple(pos), tuple(look))
A1 = (G - D*1.15 + RGT*.5 + UP*.12, G + D*1.2)
A2 = (G - D*.6 + RGT*.85 + UP*.05, G + D*1.4)
C1 = (Vector((3.0, 4.2, .95)) + RGT*(-1.7) - D*.5 + UP*.25, Vector((3.1, 4.2, .95)))
C2 = (Vector((3.0, 4.2, .95)) + RGT*(-1.2) - D*1.3 + UP*.45, Vector((3.1, 4.2, .95)))
W1 = (Vector((.9, .9, 2.2)), Vector((3.2, 3.3, .8)))
W2 = (Vector((1.7, .6, 2.3)), Vector((3.2, 3.4, .8)))
cam_poses(cam, [shot(1, (2.2, 1.7, 1.5), (3.0, 4.2, 1.0)), shot(B['boxernet']-24, (2.0, 1.8, 1.5), (3.1, 4.1, 1.0)) + ('via',),
                shot(B['boxernet']+18, *A1), shot(B['seven_dof'], *A1), shot(B['seven_dof']+40, *A2) + ('via',),
                shot(B['far_side']+70, *C1), shot(B['fused']-8, *C2), shot(B['fused']+50, *W1), shot(B['class_agnostic']-6, *W1),   # v6: hold the wide room map (W2 framed the pendant lamp)
                shot(B['class_agnostic']+30, (2.4, 1.3, 1.6), (3.4, 4.0, 1.0)) + ('via',), shot(LEN, (2.8, 1.4, 1.6), (3.2, 4.0, 1.0))])
SH0, SH1 = B['boxernet']+4, B['class_agnostic']-8    # sharp-room interval
FROST_KEYS = [(1, .025), (SH0, .025), (SH0+16, 0), (SH1, 0), (SH1+16, .025)]

# ---------------- world-space gizmo: camera + image plane + 2D boxes + rays (BG layer)
STAGE = None
wc = empty('walkcam', (0, 0, 0)); wc.matrix_world = WM; bg(wc)
body = cube('cambody', .11, .06, .07, 'C9D2DD', (0, 0, .045), wc, strength=2.0, bevel=.008); bg(body)
lens_ = cube('camlens', .05, .05, .04, 'white', (0, 0, -.01), wc, strength=3.0, bevel=.005); bg(lens_)
plane = img_plane('frame208', GEN + r"\depth\00208_rgb.png", PW, PH, wc, (0, 0, -PD), 1.7, rot=(0, 0, 0)); bg(plane)
fr = [polyline('fr%d' % i, [(0, 0, 0), (sx*PW/2, sy*PH/2, -PD)], 'grey', .0025, 1.0, wc) for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)))]
fr.append(rect('frframe', -PW/2, -PH/2, PW/2, PH/2, 'white', .003, wc, 1.5, 'xy', -PD))
for o in fr: bg(o)
f_in = B['boxernet'] + 10
for o in [body, lens_, plane] : pop(o, f_in, B['fused']-20, 10)
for o in fr: pop(o, f_in, B['fused']-20, 8)
# 2D boxes (all) on the plane, and rays through the key ones
KEY = {0: 1237, 1: 1238, 2: 1239, 4: 1241}
me3 = bpy.data.objects['Box_yoloe_perfect_frame'].data
rb = []
for i, b in enumerate(det['boxes']):
    x0, z0 = pl(b['box'][0], b['box'][1]); x1, z1 = pl(b['box'][2], b['box'][3])
    r_ = rect('b2d%d' % i, x0, z1, x1, z0, 'orange', .0022, wc, 3.0, 'xy', -PD+.002); bg(r_)
    grow2(r_, B['owlv2']+5+3*i, B['owlv2']+13+3*i, B['fused']-24, B['fused']-14); rb.append(r_)
random.seed(4)
SUP = B['rays']
for k, (bi, vi) in enumerate(KEY.items()):
    b = det['boxes'][bi]
    cw = WMi @ me3.vertices[vi].co
    L_ = cw.length * 1.1
    for j, (u, v) in enumerate(((b['box'][0], b['box'][1]), (b['box'][2], b['box'][1]), (b['box'][2], b['box'][3]), (b['box'][0], b['box'][3]))):
        x, y = pl(u, v); d_ = Vector((x, y, -PD)).normalized()
        ray = polyline('ray%d_%d' % (k, j), [(0, 0, 0), tuple(d_*L_)], 'FFB066', .0032, 2.2, wc); bg(ray)
        grow(ray, B['rays'] + k*5 + j, B['rays'] + k*5 + j + 14)
        ray.hide_render = False
        lerp_pref('CONSTANT'); ray.hide_render = True; ray.keyframe_insert('hide_render', frame=max(f_in-2, 1))
        ray.hide_render = False; ray.keyframe_insert('hide_render', frame=B['rays']); lerp_pref('BEZIER')
        ray.hide_render = True; ray.keyframe_insert('hide_render', frame=B['fused']-20)
    # sparse depth dots (teal) on the 3D box surface
    sz = bpy.data.objects['Box_yoloe_perfect_frame'].data.attributes['size'].data[vi].vector
    for n in range(6):
        p = cw + Vector((random.uniform(-.5, .5)*sz[0], random.uniform(-.5, .5)*sz[1], random.uniform(-.5, .5)*sz[2]))
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=.011)
        m_ = bpy.data.meshes.new(P+'dot'); bm.to_mesh(m_); bm.free(); m_.materials.append(mat('dot', 'teal', 5.0))
        dt = bpy.data.objects.new(P+'dot%d_%d' % (k, n), m_); link(dt, wc, tuple(p)); bg(dt)
        pop(dt, B['sparse_depth'] + 3*(k*6+n)//3, B['seven_dof']+20, 6)
# 3D boxes appear (frame 208, Boxer with LiDAR depth), then accumulate over the walk, then fuse
b208 = walk_boxes('boxes208', 'Box_yoloe_perfect_frame', [(1, WF)], col='orange', radius=.004, f_in=B['seven_dof'], f_out=B['fused']-2)
acc = walk_boxes('boxes_acc', 'Box_yoloe_perfect_frame', [(1, 94), (B['fused']+10, 94), (B['room_map']-14, 520)], accum=True, col='orange', radius=.002, f_in=B['fused'], f_out=B['room_map']+12)
fus = walk_boxes('boxes_fused', 'Box_yoloe_perfect_fused', [(1, 0)], col='FFB066', radius=.008, f_in=B['room_map']-4, f_out=B['class_agnostic']-6)
GTb = None

# ---------------- UI (v4): one caption at a time over the sharp room
STAGE = ST0
# v5: "BoxerNet" alone was on screen 1.3 s; one caption now names it with its inputs
caption('bin', 'BoxerNet: DINOv3 features, camera rays, sparse depth', B['boxernet']+10, B['seven_dof']-6)
caption('b7', '7-DoF box: centre, size, heading', B['seven_dof'], B['far_side']-6)
caption('bfs', 'Full size, even the far side', B['far_side'], B['fused']-6)
caption('bfu', 'Fused across frames into one room map', B['fused'], B['class_agnostic']-8)

# ---------------- pipeline card (used again for "Our change")
XS3 = (-5.4, 0, 5.4)
def pipeline(f0, f1, name, title=None):
    global STAGE
    STAGE = ST0
    card, ct = panel(ST0, f0, f1, (15.6, 8.8), (0, 0, 0), name)
    if title: heading(ct, title, f0+2)
    for i, ttl in enumerate(('2D detector', 'BoxerNet', 'Fusion')):
        t = text('bt%d_%s' % (i, name), ttl, 'title', 'white', True, 'CENTER', (XS3[i], 0, .7), ct); pop(t, f0+4, None, 6)   # v5: one group
    hw = [text_w(t_, 'title', True)/2 + .45 for t_ in ('2D detector', 'BoxerNet', 'Fusion')]
    for i in range(2):
        ar = polyline('arr%d_%s' % (i, name), [(XS3[i]+hw[i], 0, .7), (XS3[i+1]-hw[i+1], 0, .7)], 'grey', .025, 1.2, parent=ct)
        grow(ar, f0+6, f0+14)
    return ct
def sub(name, body, col, i, ct, f0, f1=None, z=-.45):
    o = text(name, body, 'head', col, False, 'CENTER', (XS3[i], 0, z), ct); pop(o, f0, f1, 6); return o
DT = B['detector'] + 8   # v5: the opening strip holds 0.3 s into "A 2D detector" (2 s on screen)
ct1 = pipeline(1, DT - 2, 'p1')   # v5: three words only; each stage gets its own beat next

# ---------------- card 2: the walk frame with the detector's 2D boxes
STAGE = ST0
card2, c2 = panel(ST0, DT, B['boxernet']+12, (15.6, 8.8), (0, 0, 0), 'img')
IMW = 9.6; IMH = IMW*.75; IX = -2.4
im = img_plane('rgb208', GEN + r"\depth\00208_rgb.png", IMW, IMH, c2, (IX, 0, 0), 1.7); pop(im, DT+2, None, 6)
for i, b in enumerate(det['boxes']):
    x0 = (b['box'][0]/IW - .5)*IMW + IX; x1 = (b['box'][2]/IW - .5)*IMW + IX
    z0 = (.5 - b['box'][1]/IH)*IMH; z1 = (.5 - b['box'][3]/IH)*IMH
    r_ = rect('d2_%d' % i, x0, z1, x1, z0, 'steel', .03, c2, 3.0, 'xz', -.01)
    grow(r_, B['owlv2'] + 3*i, B['owlv2'] + 3*i + 8)
RX = 5.2
o = text('r0', '2D detector', 'head', 'stone', True, 'CENTER', (RX, 0, 1.1), c2); pop(o, DT+2, None, 6)
o = text('r1', 'OWLv2', 'title', 'steel', True, 'CENTER', (RX, 0, .1), c2); pop(o, B['owlv2'], None, 6)
o = text('r2', 'one 2D box per object', 'body', 'stone', False, 'CENTER', (RX, 0, -.85), c2); pop(o, B['owlv2']+24, None, 6)
footnote('ill', 'Illustration: YOLOE boxes, synthetic room', B['owlv2']+3, B['boxernet']+10, c2)

# ---------------- card 3: class-agnostic: six boxes, "?" until "naming can come later"
STAGE = ST0
OC = B['our_change'] + 10; CA = B['ca1m'] + 10   # v5: each card holds ~1/3 s into the next cue, so its last item gets >= 2 s
# v6: class-agnostic card removed with its VO sentence

# ---------------- card 4: our change (same pipeline, two plain swaps)
ct4 = pipeline(OC, CA - 2, 'p4', 'Our change')
sub('s4a', 'OWLv2', 'steel', 0, ct4, OC+2, B['swap_detector']-2)
sub('s4a2', 'YOLOE', 'gold', 0, ct4, B['swap_detector']+2)
sub('s4b', 'LiDAR depth', 'teal', 1, ct4, OC+2, B['video_depth']-2)
sub('s4b2', 'depth from video', 'gold', 1, ct4, B['video_depth']+2)
sub('s4c', 'unchanged', 'grey', 2, ct4, OC+12)

# ---------------- card 5: CA-1M
STAGE = ST0
card5, c5 = panel(ST0, CA, LEN, (15.6, 8.8), (0, 0, 0), 'ca1m')
o = text('c1', 'CA-1M (Apple)', 'title', 'white', True, 'CENTER', (0, 0, 3.4), c5); pop(o, CA+2, None, 6)
TZ = .75; th = 4.3   # v6: real CA-1M tiles only (portrait iPad frames), each label on its words
xs = (-4.0, 0, 4.0)
real_tiles('rt', ('data_sample_rgb.png', 'data_sample_lidar.png', 'data_sample_gt3d.png'), xs, TZ, th, c5, B['ipad']-3, None, .75, 'dim', 0)
for i, (lbl, f) in enumerate((('iPad video + camera poses', B['ipad']-3), ('LiDAR depth', B['ipad']-3), ('3D boxes from a laser scan', B['ipad']-3))):
    pop(text('tl%d' % i, lbl, 'body', 'stone', False, 'CENTER', (xs[i], 0, TZ - th/2 - .4), c5), f, None, 6)
footnote('real', 'Real CA-1M frame (scene 47115543)', B['ipad'], None, c5)
cnt1 = live_text('n_rooms', 'title', 'gold', 0, True, 'RIGHT', (-1.0, 0, -2.75), c5)
cnt2 = live_text('n_obj', 'title', 'gold', 0, True, 'RIGHT', (3.3, 0, -2.75), c5)
tr = text('lr', 'rooms', 'head', 'white', False, 'LEFT', (-.75, 0, -2.75), c5); to = text('lo', 'objects', 'head', 'white', False, 'LEFT', (3.55, 0, -2.75), c5)
for o_ in (cnt1, tr, cnt2, to): pop(o_, B['rooms']-3, None, 6)   # v5: both numbers together, static (no counting)
set_live(cnt1, 1, 10); set_live(cnt2, 1, 887)

STAGE = None
restore_scene(); SC.frame_set(1)
print('S2 built', len(SC.objects), 'objects; gt_id', sum(1 for o in bpy.data.objects if 'gt_id' in o.keys()))
