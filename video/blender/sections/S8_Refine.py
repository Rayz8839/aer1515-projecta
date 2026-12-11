# S8_Refine builder. exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\sections\S8_Refine.py").read())
# chair_01: 120 per-frame DA3-Nested boxes converge to their average (fused); an illustrative "refined" box drifts and inflates.
ROOT = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video"
exec(open(ROOT + r"\blender\sections\_mg.py").read())
exec(open(ROOT + r"\blender\sections\_mg_ext.py").read())
from mathutils import Quaternion, Matrix
import random
T = load_beats('S8_Refine'); B = T['beats']; LEN = T['length']
D = json.load(open(GEN + r"\refine\chair_01_perframe.json"))
SC = make_section_scene('S8_Refine', LEN, viz=False, exposure=-0.4)
cam = add_section_camera(SC, (4.1, 3.9, 1.5), (2.5, 2.4, .55), drift=.0, lens=30)
ST0 = make_stage(cam, dist=1.4, width_frac=.88, drift=0)
AV, RF, LM, TI, SCR, BI, CO, FF, AG, BT = (B[k] for k in ('averaging', 'refinement', 'lm', 'ties', 'scores', 'biased', 'cut_off', 'front_faces', 'averaged', 'better'))
FROST_KEYS = [(1, 0), (AG - 10, 0), (AG + 8, .025)]
_CH = Vector(D['fused']['c'])
def cp(f, pos, dz=.55, off=.55):
    pos = Vector(pos); d = (_CH - pos); d.z = 0; d.normalize(); right = d.cross(Vector((0, 0, 1)))
    return (f, tuple(pos), tuple(_CH + right*off + Vector((0, 0, dz - _CH.z))))
# v5: the orbit (up to 4 deg/frame) is three held shots with slow drifts, cut where the captions change
cam_poses(cam, [cp(1, (4.3, 3.5, 1.75)), cp(RF, (4.1, 3.6, 1.5)), cp(BI - 4, (4.85, 1.05, 1.45)),
                cp(CO - 4, (4.9, .9, 1.45)), cp(CO - 3, (2.05, .55, 1.4)), cp(FF - 4, (1.85, .6, 1.4)),
                cp(FF - 3, (.85, 3.05, 1.4)), cp(AG - 1, (.8, 3.2, 1.4)), cp(AG, (3.9, 3.5, 1.2)), cp(LEN, (4.1, 3.4, 1.3), .5, 0)])

def boxmesh(name, s, q, mt):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    R = Quaternion((q[0], q[1], q[2], q[3])).to_matrix()
    for v in bm.verts: v.co = R @ Vector((v.co.x*s[0], v.co.y*s[1], v.co.z*s[2]))
    me = bpy.data.meshes.new(P+name); bm.to_mesh(me); bm.free(); me.materials.append(mt); return me
def wbox(name, c, s, q, mt, th=.012, f=None):
    ob = bpy.data.objects.new(P+name, boxmesh(name, s, q, mt)); SC.collection.objects.link(ob); bg(ob)
    ob.location = c; w = ob.modifiers.new('wire', 'WIREFRAME'); w.thickness = th; w.use_replace = True; w.use_even_offset = True
    return ob
STAGE = None
m_pf = mat('pf', 'gold', 2.0, alpha=.55); m_fu = mat('fu', 'gold', 3.0); m_rf = mat('rf', 'steel', 3.0); m_gt = mat('gtb', 'white', 2.5)
pf = sorted(D['per_frame'], key=lambda d: d['frame']); N = len(pf)
fu = D['fused']; fc = Vector(fu['c'])
# per-frame boxes: pop in (8..AV), converge to the fused centre (AV..AV+55), then hide
lerp_pref('BEZIER')
for i, d in enumerate(pf):
    ob = wbox('pf%d' % i, d['c'], d['s'], d['q'], m_pf, .010)
    fa = 4 + int(i * (AV - 8) / N)
    ob.hide_render = True; lerp_pref('CONSTANT'); ob.keyframe_insert('hide_render', frame=1)
    ob.hide_render = False; ob.keyframe_insert('hide_render', frame=fa)
    ob.hide_render = True; ob.keyframe_insert('hide_render', frame=AV + 60)
    lerp_pref('BEZIER')
    ob.location = d['c']; ob.keyframe_insert('location', frame=AV + 4 + (i % 12))
    ob.location = fc; ob.keyframe_insert('location', frame=AV + 50)
# fused box (average)
fb = wbox('fused', fu['c'], fu['s'], fu['q'], m_fu, .018)
lerp_pref('CONSTANT'); fb.hide_render = True; fb.keyframe_insert('hide_render', frame=1); fb.hide_render = False; fb.keyframe_insert('hide_render', frame=AV + 40); lerp_pref('BEZIER')
# GT box faint
gt = D['gt']; Rg = Matrix(gt['R']).to_quaternion()
gb = wbox('gt', gt['position'], gt['scale'], tuple(Rg), m_gt, .006)
lerp_pref('CONSTANT'); gb.hide_render = True; gb.keyframe_insert('hide_render', frame=1); gb.hide_render = False; gb.keyframe_insert('hide_render', frame=AV + 20); lerp_pref('BEZIER')
# refined box: fits well (ties), then drifts onto wall/floor and inflates (illustrative)
rb = wbox('refined', fu['c'], [x*1.04 for x in fu['s']], fu['q'], m_rf, .018)
rb.hide_render = True; lerp_pref('CONSTANT'); rb.keyframe_insert('hide_render', frame=1); rb.hide_render = False; rb.keyframe_insert('hide_render', frame=LM); rb.hide_render = True; rb.keyframe_insert('hide_render', frame=AG + 6); lerp_pref('BEZIER')
rb.location = fc; rb.keyframe_insert('location', frame=LM + 20); rb.keyframe_insert('location', frame=BI)
rb.scale = (1, 1, 1); rb.keyframe_insert('scale', frame=LM + 20); rb.keyframe_insert('scale', frame=BI)
rb.location = fc + Vector((.45, .20, -.28)); rb.scale = (1.9, 1.5, 1.45)
rb.keyframe_insert('location', frame=BI + 100); rb.keyframe_insert('scale', frame=BI + 100)
# depth points (front faces + clutter) while the refinement "fits the evidence"
random.seed(3); R = Quaternion(fu['q']).to_matrix(); s = fu['s']
def dot(name, p, col, f0, f1):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=5, radius=.017)
    me = bpy.data.meshes.new(P+name); bm.to_mesh(me); bm.free(); me.materials.append(mat('dm_'+name, col, 4.0))
    o = bpy.data.objects.new(P+name, me); SC.collection.objects.link(o); bg(o); o.location = p; pop(o, f0, f1, 5, (1, 1, 1)); return o
# v6: the depth-point dots are removed (they were illustrative and inaccurate); the refined box alone shows the drift

# ---------- UI (v4): one caption at a time, each on its VO phrase
STAGE = ST0
# v5: t1+t2 merged (t2 was 0.9 s); "The evidence is biased" sits on top while its two reasons follow below
caption('t1', '%d per-frame boxes, averaged into one' % N, 6, RF - 4)
caption('t3', 'Refinement: fit to 2D boxes and depth points', RF, TI - 4, 'steel')
caption('t4', 'At best it ties: 0.175 vs 0.173 per scene', TI, BI - 4)
caption('t5', 'The evidence is biased', BI - 3, AG - 10, 'white', 'title', z=3.55)
caption('t6', '2D boxes often cut objects off', CO - 3, FF - 4)
caption('t7', 'Depth sees only front faces and clutter', FF - 3, AG - 10, 'teal')
tk = text('tk', "BoxerNet\u2019s averaged guesses win", 'title', 'white', True, 'CENTER', (0, 0, 0), ST0); pop(tk, AG + 6, None, 6)
STAGE = None
restore_scene(); SC.frame_set(1)
print('S8 built', len(SC.objects), 'gt_id', sum(1 for o in bpy.data.objects if 'gt_id' in o.keys()))
