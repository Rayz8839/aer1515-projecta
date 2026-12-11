# extra helpers for S2/S5/S6 (exec'd after _mg.py, same namespace)
"""
  cam_poses(cam, [(frame, loc, look_at), ...], ease=True, lens=None)  per-frame LINEAR keys, eased between poses (no jitter)
  panel(root, f0, f1, size, loc=(0,0,0), name='p', alpha=.93) -> (card, content); content is the default parent afterwards
  img_plane(name, path, w, h, parent, loc)                emissive image plane (xz plane, like text)
  rect(name, x0, z0, x1, z1, col, depth, parent, plane='xz') cyclic rectangle polyline
  bg(o)                                                    keep object in the room (BG) layer; world-space objects must be created with STAGE=None
  walk_boxes(name, src, wf_keys, accum=False, col=None, radius=.006, f_in=None) -> object in world space showing Viz_Boxes layer `src`
        at the walk frame given by keys [(section_frame, walk_frame)]; accum=True shows all boxes up to that walk frame (stacking)
  chip(name, body, col, w, h, loc, parent) rounded label (dark pill + text)
  bar3(...) etc: see S5/S6
"""
GEN = r"C:\AER1515_Video\assets\generated"
FIGD = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\results\report\final"

EASE_R = .3
def _ease(u, ease):
    """v5 move profile: cosine ramps over the first and last 30% of a move, constant speed between. Zero velocity and
    acceleration at each stop, peak speed 1.43x the average (smootherstep peaked at 1.88x and strobed on long moves)."""
    if not ease: return u
    r = EASE_R; vm = 1/(1 - r)
    def head(x): return vm*(x/2 - r/(2*math.pi)*math.sin(math.pi*x/r))
    if u <= 0: return 0.0
    if u >= 1: return 1.0
    if u < r: return head(u)
    if u > 1 - r: return 1 - head(1 - u)
    return vm*(r/2 + u - r)
def _cr(p0, p1, p2, p3, s):
    return tuple(.5*((2*b) + (-a + c)*s + (2*a - 5*b + 4*c - d)*s*s + (-a + 3*b - 3*c + d)*s*s*s) for a, b, c, d in zip(p0, p1, p2, p3))
def cam_poses(cam, poses, ease=True, lens=None):
    """v5, no jitter: one LINEAR key per frame, sampled from the waypoints (frame, loc, look_at[, 'via']).
    The camera eases to a stop at every plain waypoint (zero velocity and acceleration: smootherstep); 'via' waypoints
    are passed through without stopping, on a Catmull-Rom curve. ease=False: constant speed (S1's cut shots).
    Rotation is re-aimed at the look-at target every frame with Z up: no roll, no per-axis Euler blending.
    Waypoints one frame apart are hard cuts. lens: optional [(frame, mm), ...], eased between its keys."""
    _fr = [p[0] for p in poses]
    if any(b <= a for a, b in zip(_fr, _fr[1:])): print('WARNING cam_poses: waypoint frames out of order', _fr)
    cam.animation_data_clear()
    if cam.data.animation_data: cam.data.animation_data_clear()
    W = sorted(poses, key=lambda p: p[0])
    stops = [i for i, p in enumerate(W) if len(p) < 4 or p[3] != 'via' or i in (0, len(W) - 1)]
    def pose(f):
        if f <= W[0][0]: return W[0][1], W[0][2]
        if f >= W[-1][0]: return W[-1][1], W[-1][2]
        for i0, i1 in zip(stops, stops[1:]):
            fa, fb = W[i0][0], W[i1][0]
            if fa <= f <= fb: break
        u = _ease((f - fa) / max(fb - fa, 1e-6), ease); t = fa + (fb - fa)*u   # eased time inside the move
        seg = W[i0:i1 + 1]
        for j in range(len(seg) - 1):
            if seg[j][0] <= t <= seg[j + 1][0]: break
        s_ = (t - seg[j][0]) / max(seg[j + 1][0] - seg[j][0], 1e-6)
        out = []
        for k in (1, 2):
            P = [tuple(q[k]) for q in seg]
            p1, p2 = P[j], P[j + 1]
            if len(P) == 2: out.append(tuple(a + (b - a)*s_ for a, b in zip(p1, p2))); continue
            p0 = P[j - 1] if j > 0 else tuple(2*a - b for a, b in zip(p1, p2))
            p3 = P[j + 2] if j + 2 < len(P) else tuple(2*b - a for a, b in zip(p1, p2))
            out.append(_cr(p0, p1, p2, p3, s_))
        return out
    def lens_at(f):
        L = lens
        if f <= L[0][0]: return L[0][1]
        for (a, va), (b, vb) in zip(L, L[1:]):
            if a <= f <= b: return va + (vb - va)*_ease((f - a)/max(b - a, 1e-6), True)
        return L[-1][1]
    prev = None
    for f in range(SC.frame_start, SC.frame_end + 1):
        l, t = pose(f)
        q = (Vector(t) - Vector(l)).to_track_quat('-Z', 'Y')
        e = q.to_euler('XYZ', prev) if prev is not None else q.to_euler('XYZ')
        cam.location = l; cam.rotation_euler = e; prev = e
        cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f)
        if lens:
            cam.data.lens = lens_at(f); cam.data.keyframe_insert('lens', frame=f)
    for ad in (cam.animation_data, cam.data.animation_data):
        if ad and ad.action:
            for fc in _fcurves(ad):
                for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'

def panel(root, f0, f1, size, loc=(0, 0, 0), name='p', alpha=.93):
    global STAGE
    STAGE = root
    r = empty(name+'_root', (0, 0, 0), root)
    STAGE = r
    card = glass_card(SC, size, (loc[0], .35, loc[2]), name=name, f_in=f0, alpha=alpha)
    content = card_content(card)
    lerp_pref('BEZIER')
    scale_seq(r, [(f0-1, 0), (f0+1, 1), (f1, 1), (f1+8, 0)])
    return card, content

def img_mat(name, path, strength=1.5):
    m = bpy.data.materials.new(P+name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(path, check_existing=True)
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = strength
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(tx.outputs['Color'], em.inputs['Color']); nt.links.new(em.outputs[0], out.inputs[0])
    return m

def img_plane(name, path, w, h=None, parent=None, loc=(0, 0, 0), strength=1.5, rot=(math.pi/2, 0, 0)):
    h = h or w*.75
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('uv')
    vs = [bm.verts.new(c) for c in ((-w/2, -h/2, 0), (w/2, -h/2, 0), (w/2, h/2, 0), (-w/2, h/2, 0))]
    f = bm.faces.new(vs)
    for l, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l[uv].uv = c
    me = bpy.data.meshes.new(P+name); bm.to_mesh(me); bm.free()
    me.materials.append(img_mat('im_'+name, path, strength))
    o = bpy.data.objects.new(P+name, me); o.rotation_euler = rot; o['flat'] = 1
    return link(o, parent, loc)

def rect(name, x0, z0, x1, z1, col, depth=.03, parent=None, strength=2.0, plane='xz', off=0.0):
    pts = [(x0, off, z0), (x1, off, z0), (x1, off, z1), (x0, off, z1)] if plane == 'xz' else [(x0, z0, off), (x1, z0, off), (x1, z1, off), (x0, z1, off)]
    return polyline(name, pts, col, depth, strength, parent=parent, cyclic=True)

def bg(o):
    o['bg'] = 1; return o

def grow(o, f0, f1):
    """polyline draws itself"""
    o.data.bevel_factor_end = 0.0; o.data.keyframe_insert('bevel_factor_end', frame=f0)
    o.data.bevel_factor_end = 1.0; o.data.keyframe_insert('bevel_factor_end', frame=f1)

def walk_boxes(name, src, wf_keys, accum=False, col=None, radius=.006, f_in=None, f_out=None):
    srcob = bpy.data.objects[src]
    ob = bpy.data.objects.new(P+name, srcob.data); SC.collection.objects.link(ob); bg(ob)
    g = srcob.modifiers[0].node_group.copy(); g.name = P+'bw_'+name
    nodes, L = g.nodes, g.links
    t = next(n for n in nodes if n.bl_idname == 'GeometryNodeInputSceneTime')
    wf = nodes.new('ShaderNodeValue'); wf.name = 'wf'
    fl = nodes.new('ShaderNodeMath'); fl.operation = 'FLOOR'; L.new(wf.outputs[0], fl.inputs[0])   # boxes cover integer walk frames [f0,f1]; fractional keys fall in gaps
    le = next(n for n in nodes if n.bl_idname == 'FunctionNodeCompare' and n.operation == 'LESS_EQUAL')
    for lk in list(L):
        if lk.from_node == t:
            if accum and lk.to_node == le: L.remove(lk)
            else: L.new(fl.outputs[0], lk.to_socket)   # replaces the old link
    if accum: le.inputs[0].default_value = 0.0
    for f, v in wf_keys:
        wf.outputs[0].default_value = float(v); wf.outputs[0].keyframe_insert('default_value', frame=f)
    if col is not None:
        g.nodes['SetMat'].inputs['Material'].default_value = mat('bx_'+name, col, 3.0)
    rad = nodes.new('ShaderNodeValue'); rad.name = 'rad'
    circ = next(n for n in nodes if n.bl_idname == 'GeometryNodeCurvePrimitiveCircle')
    for lk in list(L):
        if lk.to_node == circ and lk.to_socket.name == 'Radius': L.remove(lk)
    L.new(rad.outputs[0], circ.inputs['Radius'])
    mod = ob.modifiers.new('BoxWire', 'NODES'); mod.node_group = g
    ob['_ng'] = g.name
    lerp_pref('BEZIER')
    def rk(f, v): rad.outputs[0].default_value = v; rad.outputs[0].keyframe_insert('default_value', frame=f)
    if f_in is not None:
        rk(f_in-1, 0.0); rk(f_in+8, radius)
        if f_out is not None: rk(f_out, radius); rk(f_out+8, 0.0)
    else: rk(1, radius)
    if f_in is not None:   # degenerate zero-radius tubes can still leave artifacts: also hide the object outside its window
        ob.hide_render = True; ob.keyframe_insert('hide_render', frame=1)
        ob.hide_render = False; ob.keyframe_insert('hide_render', frame=max(f_in-1, 2))
        if f_out is not None: ob.hide_render = True; ob.keyframe_insert('hide_render', frame=f_out+9)
    rad.outputs[0].default_value = 0.0 if f_in is not None else radius   # stored value = frame-1 state
    wf.outputs[0].default_value = float(wf_keys[0][1])
    return ob

def chip(name, body, col='white', w=3.0, h=.8, loc=(0, 0, 0), parent=None, size=.42, tint='0A0A0A', strength=None, back=True):
    """v4 label: text centred on a flat dark plate fitted to it. No outline, no accent bar; colour lives in the text.
    With body='' it is just a plate of w x h (a quiet backing / highlight row)."""
    r = empty('chip_'+name, loc, parent)
    if body:
        size = tsize(size); w = text_w(body, size, True) + 1.6*size; h = 2.0*size
        text('chipt_'+name, body, size, col, True, 'CENTER', (0, -.02, 0), r)
    if back: plate('chipf_'+name, w, h, (0, .01, 0), r)
    return r

def pill_label(name, body, col, loc, parent, size=.45):
    return chip(name, body, col, 0, 0, loc, parent, size)

def heading(ct, body, f0, f1=None, z=3.55, col='stone'):
    """v4 section heading: sentence case, HEAD size, centred at the top of its card. No underline."""
    o = text('hd_'+body[:10], body, 'head', col, True, 'CENTER', (0, 0, z), ct); pop(o, f0, f1, 8); return o

def caption(name, body, f0, f1, col='white', size='head', z=-3.55, x=0.0, parent=None, back=True):
    """v4 lower-third for sharp room shots: one centred line on a fitted dark plate. One at a time."""
    c = chip(name, body, col, 0, 0, (x, 0, z), parent or STAGE, size, back=back)
    scale_seq(c, [(1, 0), (f0-1, 0), (f0+6, 1), (f1, 1), (f1+5, 0)]); return c

def hide_keys(o, spans):
    """spans: [(f0, f1)] visible windows via scale pop"""
    lerp_pref('BEZIER')
    seq = [(1, 0)]
    for a, b in spans: seq += [(a-1, 0), (a+8, 1), (b, 1), (b+6, 0)]
    scale_seq(o, seq, tuple(o.scale))

def grow2(o, a, b, c, d):
    """polyline draws on a..b, undraws c..d"""
    lerp_pref('LINEAR')
    for f, v in ((a, 0.0), (b, 1.0), (c, 1.0), (d, 0.0)):
        o.data.bevel_factor_end = v; o.data.keyframe_insert('bevel_factor_end', frame=f)
    lerp_pref('BEZIER')

WALK3 = GEN + r"\walk3"
def seq_plane(name, folder, w, h=None, parent=None, loc=(0, 0, 0), f_start=1, first=250, n=301, strength=1.3, cyclic=False):
    """emissive plane playing a PNG sequence (files ####.png, first number `first`) starting at section frame f_start"""
    h = h or w*.75
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('uv')
    vs = [bm.verts.new(c) for c in ((-w/2, -h/2, 0), (w/2, -h/2, 0), (w/2, h/2, 0), (-w/2, h/2, 0))]
    f = bm.faces.new(vs)
    for l, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l[uv].uv = c
    me = bpy.data.meshes.new(P+name); bm.to_mesh(me); bm.free()
    m = bpy.data.materials.new(P+'seq_'+name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    tx = nt.nodes.new('ShaderNodeTexImage')
    im = bpy.data.images.load(WALK3 + "\\" + folder + "\\%04d.png" % first, check_existing=True)
    im.source = 'SEQUENCE'; tx.image = im
    iu = tx.image_user; iu.frame_duration = n; iu.frame_start = f_start; iu.frame_offset = first - 1
    iu.use_cyclic = cyclic; iu.use_auto_refresh = True
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = strength
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(tx.outputs['Color'], em.inputs['Color']); nt.links.new(em.outputs[0], out.inputs[0])
    me.materials.append(m)
    o = bpy.data.objects.new(P+name, me); o.rotation_euler = (math.pi/2, 0, 0); o['flat'] = 1
    return link(o, parent, loc)

REAL = r"C:\AER1515_Video\assets\generated\real" + "\\"
def footnote(name, body, f0, f1, parent, loc=(0, 0, -4.1), align='CENTER', size=.28, back=False):
    """v3/v4 disclaimer: small stone line with a gold asterisk, shown briefly, centred at the bottom by default.
    back=True puts a fitted dark plate behind it (sharp-room shots)."""
    r = empty('fn_'+name, loc, parent)
    size = tsize(size); tw_ = text_w(body, size)
    x0 = {'CENTER': -tw_/2, 'LEFT': 0.0, 'RIGHT': -tw_}[align]
    text('fna_'+name, '*', size*1.3, 'gold', True, 'RIGHT', (x0 - .06, 0, .02), r)
    text('fnt_'+name, body, size, 'stone', False, align, (0, 0, 0), r)
    if back: plate('fnb_'+name, tw_ + .9, size*2.4, (x0 + tw_/2 - .1, .03, 0), r)
    pop(r, f0, f1, 8); return r

def real_tiles(name, files, xs, z, h, parent, f0, f1=None, aspect=.75, frame_col='dim', stagger=6):
    """Real CA-1M tiles (portrait if aspect<1: w = h*aspect). Returns list of planes."""
    out = []
    w = h*aspect
    for i, (fn, x) in enumerate(zip(files, xs)):
        t = img_plane('%s%d' % (name, i), REAL + fn, w, h, parent, (x, 0, z), 1.5); pop(t, f0 + stagger*i, f1, 12)
        r_ = rect('%sf%d' % (name, i), x-w/2, z-h/2, x+w/2, z+h/2, frame_col, .02, parent, 1.0, 'xz', -.01); pop(r_, f0 + stagger*i, f1, 12)
        out.append(t)
    return out
