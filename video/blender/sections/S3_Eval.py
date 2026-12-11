# S3_Eval builder. Run in live Blender: exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\sections\S3_Eval.py").read())
ROOT = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video"
exec(open(ROOT + r"\blender\sections\_mg.py").read())
exec(open(ROOT + r"\blender\sections\_mg_ext.py").read())
T = load_beats('S3_Eval'); B = T['beats']; LEN = T['length']
SC = make_section_scene('S3_Eval', LEN)
# camera spot: standing east of the dining table, looking across it back toward the kitchen wall; the tea set sits blurred behind the card
CAM_POS, CAM_LOOK = (4.9, 0.9, 1.4), (2.75, 1.65, 0.85)
cam = add_section_camera(SC, CAM_POS, CAM_LOOK, focus_distance=1.35, fstop=0.7, drift=.035, push=.04)
make_stage(cam, dist=1.35, width_frac=.9)
card = glass_card(SC); card_content(card)

def sm(t): t = min(max(t, 0), 1); return t*t*(3-2*t)

# ---------------- stage roots
R2 = B['reproduction'] + 14   # v5: the shift shot holds 0.5 s into "Our reproduction" so "1 cm" gets 2 s
Aroot = empty('A_root'); Broot = empty('B_root'); Croot = empty('C_root'); Troot = empty('T_root')
lerp_pref('BEZIER')
# title card
text('title', 'Evaluation, reimplemented', 'title', 'white', True, parent=Troot, loc=(0, 0, 0))
scale_seq(Troot, [(1, 0), (4, 0), (10, 1), (B['predicted_box']-8, 1), (B['predicted_box']-3, 0)])
scale_seq(Aroot, [(1, 0), (B['predicted_box']-1, 0), (B['predicted_box']+9, 1), (B['precision_recall']-2, 1), (B['precision_recall']+6, 0),
                  (B['shift']-1, 0), (B['shift']+9, 1), (R2-2, 1), (R2+6, 0)])
scale_seq(Broot, [(1, 0), (B['precision_recall']+6, 0), (B['precision_recall']+16, 1), (B['shift']-12, 1), (B['shift']-4, 0)])
scale_seq(Croot, [(1, 0), (R2+6, 0), (R2+16, 1)])

SC_root = empty('cap_root')
heading(SC_root, '3D intersection over union', B['predicted_box']+2, B['precision_recall']-4)
heading(SC_root, 'Precision and recall', B['precision_recall']+8, B['averages']-4)
heading(SC_root, 'Averaging over thresholds', B['averages'], B['shift']-10)
heading(SC_root, '3D IoU is harsh', B['shift']+2, R2-4)
heading(SC_root, 'Our reproduction', R2+8)

# ---------------- A: mug + boxes
SZ_ = 2.4
M3 = empty('Mug3D', (-2.2, 0, .3), Aroot)
lerp_pref('BEZIER')
key(M3, 'rotation_euler', B['predicted_box'], (-.38, 0, -.55)); key(M3, 'rotation_euler', B['precision_recall'], (-.32, 0, .25))
key(M3, 'rotation_euler', B['shift'], (-.32, 0, .25)); key(M3, 'rotation_euler', R2+6, (-.38, 0, -.3))
# real tea cup mesh (linked mesh data of the GT object), centred and scaled so its height = 3.0 units (nominal 10 cm)
src = bpy.data.objects['tea_cup_small_01']
mug = bpy.data.objects.new(P+'mug', src.data); link(mug, M3)
bb = [Vector(c) for c in src.bound_box]; cen = sum(bb, Vector()) / 8
hz = max(c.z for c in bb) - min(c.z for c in bb); ks = SZ_ / hz
mug.scale = (ks, ks, ks); mug.location = -cen * ks
SX, SY = (max(c.x for c in bb) - min(c.x for c in bb)) * ks, (max(c.y for c in bb) - min(c.y for c in bb)) * ks
SZ = SZ_
hnd = empty('mug_dummy', parent=M3)
true_b = wirebox('true_box', SX, SY, SZ, 'white', .035, M3, 1.0)
pred_b = wirebox('pred_box', SX, SY, SZ, 'blue', .055, M3, 2.0)
inter = cube('inter', 1, 1, 1, 'teal', parent=M3, strength=3.0, solid=False, alpha=.5)
f0 = B['predicted_box']
for o, d in ((mug, 14), (true_b, 12)): pop(o, f0, None, d, tuple(mug.scale) if o is mug else (1, 1, 1))
pop(pred_b, f0+8, None, 12)
iou_t = live_text('iou_val', 2.3, 'white', 2, True, 'CENTER', (4.4, 0, .15), Aroot)
text('iou_lbl', '3D IoU', 'head', 'stone', True, 'CENTER', (4.4, 0, 1.75), Aroot)
text('iou_frm', 'intersection / union', 'body', 'stone', False, 'CENTER', (4.4, 0, -1.3), Aroot)

F_ = B['iou_falls']
W = [(1,0,0,0), (B['iou']+10,0,0,0), (B['iou']+45,.9,.2,0), (B['threshold']-10,.3,.1,.05), (B['precision_recall']+10,.3,.1,.05),
     (B['shift']-12,0,0,0), (B['shift'],0,0,0), (F_-75,.1,0,0), (F_-40,.1,.1,0), (F_-6,.1,.1,.1), (LEN,.1,.1,.1)]
def dfrac(f):
    for a, b in zip(W, W[1:]):
        if a[0] <= f <= b[0]:
            t = sm((f-a[0])/(b[0]-a[0])); return [a[i]+(b[i]-a[i])*t for i in (1, 2, 3)]
    return list(W[-1][1:])
lerp_pref('LINEAR')
vis0 = B['iou']-12
for f in list(range(f0, R2+8, 2)):
    d = dfrac(f); S = (SX, SY, SZ)
    pred_b.location = tuple(d[i]*S[i] for i in range(3)); pred_b.keyframe_insert('location', frame=f)
    ov = [max(1-abs(d[i]), 0) for i in range(3)]
    I = ov[0]*ov[1]*ov[2]; iou = I/(2-I)
    g = sm((f-vis0)/10)
    inter.location = tuple(d[i]*S[i]/2 for i in range(3)); inter.keyframe_insert('location', frame=f)
    inter.scale = tuple(max(S[i]*ov[i]*g, .001) for i in range(3)); inter.keyframe_insert('scale', frame=f)
    set_live(iou_t, f, iou)
lerp_pref('BEZIER')
# threshold slider (inside A)
TX0, TX1, TZ = -5.2, 5.2, -3.2
cube('trk', TX1-TX0, .04, .05, 'dim', ((TX0+TX1)/2, 0, TZ), Aroot, strength=.3)
trk = bpy.data.objects[P+'trk']
tl = text('thr_lbl', 'IoU threshold', 'body', 'stone', False, 'CENTER', ((TX0+TX1)/2, 0, TZ-.6), Aroot)
text('thr_a', '0.05', .32, 'grey', False, 'CENTER', (TX0, 0, TZ+.45), Aroot); text('thr_b', '0.5', .32, 'grey', False, 'CENTER', (TX1, 0, TZ+.45), Aroot)
mk = empty('thr_mk', (TX0, 0, TZ), Aroot)
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=.2)
me = bpy.data.meshes.new(P+'mk'); bm.to_mesh(me); bm.free(); me.materials.append(mat('mk', 'white', 2.0))
ball = bpy.data.objects.new(P+'mk_ball', me); link(ball, mk)
thr_t = live_text('thr_val', 'head', 'white', 2, True, 'CENTER', (0, 0, .75), mk)
for o in (trk, tl, mk) + tuple(bpy.data.objects[P+n] for n in ('thr_a', 'thr_b')): pop(o, B['threshold']-6, B['precision_recall']-2, 10)
tf = B['threshold']; tend = B['precision_recall']-6
lerp_pref('LINEAR')
for i in range(0, 17):
    f = tf + (tend-tf)*i/16; t = sm(i/16)
    mk.location = (TX0+(TX1-TX0)*t, 0, TZ); mk.keyframe_insert('location', frame=round(f))
    set_live(thr_t, round(f), .05+.45*t)
set_live(thr_t, 1, .05)
lerp_pref('BEZIER')
# dimension callouts
def dimline(name, x, z0, z1, col, lbl, f, side=-1, size=.5):
    L = polyline(name, [(x, 0, z0), (x, 0, z1)], col, .03, parent=Aroot)
    t1 = polyline(name+'_a', [(x-.15, 0, z0), (x+.15, 0, z0)], col, .03, parent=Aroot)
    t2 = polyline(name+'_b', [(x-.15, 0, z1), (x+.15, 0, z1)], col, .03, parent=Aroot)
    tx = text(name+'_t', lbl, size, col, True, 'RIGHT' if side < 0 else 'LEFT', (x+side*.35, 0, (z0+z1)/2), Aroot)
    for o in (L, t1, t2, tx): pop(o, f, None, 10)
zt = .3 + SZ/2
dimline('dim10', -6.2, .3-SZ/2, zt, 'white', '10 cm', B['ten_centimetre'] - 3)
dimline('dim1', 1.4, zt-.1*SZ, zt, 'teal', '1 cm', B['ten_centimetre'] + 12, side=1)   # v5: was 0.7 s on screen

# ---------------- B: PR curve
X0, Z0, Wd, Ht = -6.0, -2.6, 8.6, 4.8
axes = [polyline('ax_x', [(X0, 0, Z0), (X0+Wd+.3, 0, Z0)], 'grey', .03, parent=Broot),
        polyline('ax_z', [(X0, 0, Z0), (X0, 0, Z0+Ht+.3)], 'grey', .03, parent=Broot),
        text('lab_r', 'Recall', .38, 'grey', False, 'RIGHT', (X0+Wd, 0, Z0-.45), Broot),
        text('lab_p', 'Precision', .38, 'grey', False, 'LEFT', (X0+.15, 0, Z0+Ht+.35), Broot)]
for o in axes: pop(o, B['precision_recall']+12, None, 10)
def pr(a, n=60): return [(X0+Wd*i/(n-1), 0, Z0+Ht*.97*(1-(i/(n-1))**a)) for i in range(n)]
def drawn(name, a, col, st, f0, f1, depth=.05):
    c = polyline(name, pr(a), col, depth, st, parent=Broot)
    c.data.bevel_factor_end = 0.0; c.data.keyframe_insert('bevel_factor_end', frame=f0)
    c.data.bevel_factor_end = 1.0; c.data.keyframe_insert('bevel_factor_end', frame=f1)
    return c
drawn('pr_main', 2.6, 'blue', 2.5, B['precision_recall']+14, B['area_under']-6, .06)
# AP fill with wipe
pts = pr(2.6); bm = bmesh.new()
vs = [bm.verts.new((p[0]-X0, 0, p[2]-Z0)) for p in pts] + [bm.verts.new((Wd, 0, 0)), bm.verts.new((0, 0, 0))]
bm.faces.new(vs); me = bpy.data.meshes.new(P+'ap_fill'); bm.to_mesh(me); bm.free()
fm = mat('ap_fill', 'blue', .6, .22, wipe=0.0); me.materials.append(fm)
fill = bpy.data.objects.new(P+'ap_fill', me); link(fill, Broot, (X0, 0.02, Z0))
gt = fm.node_tree.nodes['wipe']; lerp_pref('LINEAR')
gt.inputs[0].default_value = 0.0; gt.inputs[0].keyframe_insert('default_value', frame=B['area_under'])
gt.inputs[0].default_value = Wd+.1; gt.inputs[0].keyframe_insert('default_value', frame=B['area_under']+55)
lerp_pref('BEZIER')
ap = text('ap_t', 'AP', 1.3, 'blue', True, 'LEFT', (4.2, 0, 1.4), Broot); pop(ap, B['area_under']-3, B['averages']-1, 12)
ap2 = text('ap_t2', 'area under the\nprecision-recall curve', 'body', 'stone', False, 'LEFT', (4.2, 0, .2), Broot); pop(ap2, B['area_under']-3, B['averages']-1, 12)
# v6: the four stacked grey curves are gone: one PR curve, its AP fill, then the mAP line
mp = text('map_t', 'mAP: mean AP over IoU 0.05 to 0.5', 'head', 'white', True, 'CENTER', (0, 0, -3.65), Broot)
pop(mp, B['iou_range'], None, 12)
mp2 = text('map_t2', 'mAP', 1.3, 'blue', True, 'LEFT', (4.2, 0, 1.4), Broot); pop(mp2, B['averages']+4, None, 12)

# ---------------- C: reproduction bars
BZ = -2.0; K = 15.0
def bar(name, x, v, col, f, lbl_col, cap=None):
    b = cube(name, 1.5, 1.3, v*K, col, (x, 0, BZ), Croot, base=True, strength=.5, bevel=.05)
    bar_grow(b, f, v*K, 16)
    t = live_text(name+'_v', .55, 'white', 3, True, 'CENTER', (x, 0, BZ+v*K+.55), Croot)
    set_live(t, 1, v); pop(t, f+10, None, 6); return b
bar('ours_l', -3.85, .216, 'gold', B['with_lidar'], 'gold'); bar('ours_n', 2.15, .100, 'gold', B['without'], 'gold')
bar('paper_l', -2.15, .204, 'grey', B['paper'], 'grey'); bar('paper_n', 3.85, .081, 'grey', B['paper']+8, 'grey')
polyline('base', [(-7, 0, BZ), (7, 0, BZ)], 'dim', .03, parent=Croot)
for x, s_ in ((-3.0, 'with LiDAR'), (3.0, 'without depth')):
    t = text('gc_'+s_[:4], s_, 'head', 'white', False, 'CENTER', (x, 0, BZ-.6), Croot); pop(t, R2+10, None, 6)
lg1 = text('lg1t', 'Ours', 'head', 'gold', True, 'RIGHT', (-.35, 0, 2.7), Croot); lg2 = text('lg2t', 'Paper', 'head', 'grey2', True, 'LEFT', (.35, 0, 2.7), Croot)
for o in (lg1, lg2): pop(o, R2+10, None, 6)
vt = text('valid_t', 'Validated: same ranking as the paper', 'head', 'green', True, 'CENTER', (.45, 0, -3.65), Croot)
chk = polyline('check', [(-.28, 0, 0), (-.08, 0, -.22), (.3, 0, .27)], 'green', .05, 1.4, Croot, (-text_w('Validated: same ranking as the paper', 'head', True)/2 - .2, 0, -3.62))
for o in (chk, vt): pop(o, B['validated']-6, None, 6)
restore_scene(); SC.frame_set(1)
print('S3 built', len(SC.objects), 'objects')
