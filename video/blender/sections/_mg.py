# shared motion-graphics helpers (exec'd by section builders). Idempotent helpers, Blender 5.x
"""
LOOK v2 API (floating glass cards in front of the blurred room). Content is authored in a 16 x 9 unit frame
(x right, z up, y=0 plane facing the viewer) and is scaled onto the card by the stage.
  make_section_scene(name, length, viz=False, exposure=-0.7) -> scene   (clears/rebuilds scene `name`; P='S3_' prefix; links room collections)
  add_section_camera(sc, location, look_at, focus_distance=1.4, fstop=0.7, drift=0.03, push=0.0, lens=40) -> cam
  make_stage(cam, dist=1.4, width_frac=0.88, drift=0.3) -> stage empty, child of cam; scales the 16x9 frame to width_frac of the view.
        Afterwards link()/text()/cube()/polyline()... parent to the stage (or card content) by default.
  glass_card(sc, size=(15.6, 8.8), loc=(0, .35, 0), radius=.6, alpha=.93, name='card', f_in=1) -> card (rounded dark glass slab + rim, slides/fades in)
  card_content(card, name='content') -> empty on the card's front plane; becomes the default parent for subsequently created objects
  card_text(card, body, size, col, bold, align, loc) -> text object parented to card content;  card_chart_root(card, name) -> empty to hang charts on
  use_card(card) = card_content alias.   Other helpers unchanged: text, live_text/set_live, cube, wirebox, polyline, pop, scale_seq, bar_grow, key, lin, load_beats.
  FROSTED look: make_section_scene(..., frosted=True) uses 2 view layers (BG room / FG content) + compositor blur; set FROST_KEYS=[(f, frac)] before restore_scene() to animate blur (0 = sharp room, 0.025 default); frosted=False = plain single-layer render with DoF.
  Section pattern:  T=load_beats(n); B=T['beats']; sc=make_section_scene(n,T['length']); cam=add_section_camera(...); make_stage(cam); card=glass_card(sc); card_content(card); ...build...
  Text emission default strength 1.6 (exposure is -0.7).  finish() restores bpy.context.window.scene to 'Scene' via restore_scene().
"""
import bpy, bmesh, math, json
from mathutils import Vector
ROOT = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video"
FONTD = r"C:\Users\alege\OneDrive\Documents\AER1515_Presentation_Assets\fonts" + "\\"
FONT, FONT_B = FONTD + "Roboto-Regular.ttf", FONTD + "Roboto-Medium.ttf"            # v3: Roboto for words
NUM, NUM_B = r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\seguisb.ttf"   # Segoe kept for numbers
import re as _re
_NUMRE = _re.compile(r"^[\s0-9.,%+\-\u2212\u2192\u00d7x/:=~\u2248()cmk]*[0-9][\s0-9.,%+\-\u2212\u2192\u00d7x/:=~\u2248()cmk]*$")
# v3 palette: gray + gold (schemecolor 'Gray and Gold': 8C8C8C 696969 CFCFC5 BEA042 B28D34 A07A28) with fixed semantic colours.
# gold = OURS / the one thing to look at; white = ground truth; green = true 2D (oracle); teal = LiDAR; steel = detector boxes / comparison;
# grey = no depth / baseline; light grey = other depth models; red = gap / failure.
HEX = dict(white='F2F2F2', gold='C9A646', gold2='B28D34', gold3='A07A28', green='5DBB63', steel='7FA3C7', steel2='A9C1DA',
           teal='3FB8AF', red='E05A4F', grey='8C8C8C', grey2='B8B8AE', stone='CFCFC5', dim='3D3D3D', bg='111111',
           orange='7FA3C7', blue='C9A646')   # legacy names: orange -> steel, blue -> gold
REMAP = {'F2F2F2': 'F2F2F2', '0DCC33': '5DBB63', 'FF8005': '7FA3C7', '0D4DFF': 'C9A646', '14C8B4': '3FB8AF', 'FF3B3B': 'E05A4F',
         '8A93A0': '8C8C8C', '8A8F98': '8C8C8C', '3A424D': '3D3D3D', '0E1116': '111111', 'C9D2DD': 'CFCFC5', 'AEB8C6': 'A8A89F',
         'C9D6E8': '8C8C8C', '1B2330': '151515', '8FB4FF': 'B8B8AE', 'FFB066': 'A9C1DA', 'D060FF': 'CFCFC5'}
P = 'X_'; SC = None; STAGE = None
def lin(h):
    h = HEX.get(h, h); h = REMAP.get(h.upper(), h)
    f = lambda c: (c/12.92) if c <= .04045 else ((c+.055)/1.055)**2.4
    return tuple(f(int(h[i:i+2], 16)/255) for i in (0, 2, 4))
def load_beats(name):
    return json.load(open(ROOT + r"\timing\%s.json" % name))
def reset(name):
    global P, SC, STAGE
    STAGE = None
    P = name.split('_')[0] + '_'
    old = bpy.data.scenes.get(name)
    if old:
        w = bpy.context.window
        if w and w.scene == old:
            w.scene = next(s for s in bpy.data.scenes if s != old)
        for c in list(old.collection.children): old.collection.children.unlink(c)   # never delete shared room objects
        for o in list(old.objects):
            if o.name.startswith(P): bpy.data.objects.remove(o)
        bpy.data.scenes.remove(old)
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.curves, bpy.data.materials,
                 bpy.data.node_groups, bpy.data.cameras, bpy.data.lights, bpy.data.worlds, bpy.data.actions):
        for d in list(coll):
            if d.name.startswith(P): coll.remove(d)
    for d in list(bpy.data.collections):
        if d.name.startswith(P): bpy.data.collections.remove(d)   # only the section's own Content collection
    for d in list(bpy.data.node_groups):
        if d.name.startswith(P): bpy.data.node_groups.remove(d)
    SC = bpy.data.scenes.new(name)
    return SC
def link(o, parent=None, loc=None):
    SC.collection.objects.link(o)
    if parent is None and STAGE is not None: parent = STAGE   # Look v2: content defaults to the stage/card
    if parent: o.parent = parent
    if loc is not None: o.location = loc
    return o
def empty(name, loc=(0,0,0), parent=None):
    o = bpy.data.objects.new(P+name, None); o['flat'] = 1   # groups fade as a whole (v4)
    return link(o, parent, loc)
def mat(name, col, strength=1.0, alpha=1.0, solid=False, wipe=None):
    m = bpy.data.materials.new(P+name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); N = nt.nodes; L = nt.links
    out = N.new('ShaderNodeOutputMaterial')
    c = lin(col)
    if solid:
        sh = N.new('ShaderNodeBsdfPrincipled')
        sh.inputs['Base Color'].default_value = (*c, 1); sh.inputs['Roughness'].default_value = .3
        sh.inputs['Emission Color'].default_value = (*c, 1); sh.inputs['Emission Strength'].default_value = strength
    else:
        sh = N.new('ShaderNodeEmission'); sh.inputs['Color'].default_value = (*c, 1); sh.inputs['Strength'].default_value = strength
    if alpha < 1 or wipe is not None:
        tr = N.new('ShaderNodeBsdfTransparent'); mix = N.new('ShaderNodeMixShader')
        mix.inputs[0].default_value = alpha
        L.new(tr.outputs[0], mix.inputs[1]); L.new(sh.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], out.inputs[0])
        if wipe is not None:   # object-space X wipe: visible where x < threshold
            tc = N.new('ShaderNodeTexCoord'); sp = N.new('ShaderNodeSeparateXYZ'); gt = N.new('ShaderNodeMath')
            gt.operation = 'GREATER_THAN'; gt.name = 'wipe'; gt.inputs[0].default_value = wipe
            mu = N.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = alpha
            L.new(tc.outputs['Object'], sp.inputs[0]); L.new(sp.outputs['X'], gt.inputs[1])
            L.new(gt.outputs[0], mu.inputs[0]); L.new(mu.outputs[0], mix.inputs[0])
        try: m.surface_render_method = 'BLENDED'
        except Exception: pass
        try: m.use_transparency_overlap = False
        except Exception: pass
    else:
        L.new(sh.outputs[0], out.inputs[0])
        try: m.surface_render_method = 'DITHERED'
        except Exception: pass
    return m
def font(bold=False, num=False):
    f = (NUM_B if bold else NUM) if num else (FONT_B if bold else FONT)
    return bpy.data.fonts.load(f, check_existing=True)
# v4 type scale (stage units): every text size snaps to one of these
NUM_K = .748/.556
TS = dict(display=2.2, title=.95, head=.6, body=.42, note=.28)
def _isnum(body): return bool(_NUMRE.match(body)) or body.strip() == '\u2192'   # Roboto has no arrow glyph
def tsize(size):
    if isinstance(size, str): return TS[size]
    return min(TS.values(), key=lambda v: abs(v - size))
GLOW_COLS = ('gold',)   # v4: only gold (ours / the thing to look at) glows; other text stays under the bloom threshold
def tstrength(col, strength=None):
    return strength if strength is not None else (2.4 if col in GLOW_COLS or HEX.get(col) == HEX['gold'] else 1.35)
def text(name, body, size=.5, col='white', bold=False, align='CENTER', loc=(0,0,0), parent=None, strength=None):
    size = tsize(size); strength = tstrength(col, strength)
    cu = bpy.data.curves.new(P+name, 'FONT'); cu.body = body; cu.size = size
    num = _isnum(body)
    if num: cu.size = size*NUM_K   # Segoe draws ~25% smaller than Roboto at the same size: match them
    cu.align_x = align; cu.align_y = 'CENTER'; cu.font = font(bold, num); cu.extrude = 0.0
    cu.materials.append(mat('t_'+name, col, strength))
    o = bpy.data.objects.new(P+name, cu); o.rotation_euler = (math.pi/2, 0, 0); o['flat'] = 1
    return link(o, parent, loc)
def text_w(body, size, bold=False):
    """rendered width of a single line in stage units (blf measures the same font file)"""
    import blf
    num = _isnum(body); fid = blf.load(font_path(bold, num)); blf.size(fid, 100)
    k = .556*NUM_K if num else .748   # blf px -> Blender text units (measured against evaluated text dimensions, 2026-12-05)
    return max(blf.dimensions(fid, ln)[0] for ln in body.split('\n')) / 100 * tsize(size) * k
def font_path(bold=False, num=False):
    return (NUM_B if bold else NUM) if num else (FONT_B if bold else FONT)
def live_text(name, size=.5, col='white', decimals=2, bold=True, align='CENTER', loc=(0,0,0), parent=None):
    """Geometry-Nodes String-to-Curves readout. Drive with set_live(o, frame, value)."""
    me = bpy.data.meshes.new(P+name)
    o = bpy.data.objects.new(P+name, me); o.rotation_euler = (math.pi/2, 0, 0)
    ng = bpy.data.node_groups.new(P+name+'_GN', 'GeometryNodeTree')
    I = ng.interface
    I.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    I.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links
    gi = N.new('NodeGroupInput'); go = N.new('NodeGroupOutput')
    v2s = N.new('FunctionNodeValueToString'); v2s.inputs['Decimals'].default_value = decimals
    stc = N.new('GeometryNodeStringToCurves'); stc.inputs['Font'].default_value = font(bold, True); stc.inputs['Align X'].default_value = align.capitalize(); stc.inputs['Align Y'].default_value = 'Middle'
    stc.inputs['Size'].default_value = tsize(size)*NUM_K
    ri = N.new('GeometryNodeRealizeInstances'); fc = N.new('GeometryNodeFillCurve'); sm = N.new('GeometryNodeSetMaterial')
    sm.inputs['Material'].default_value = mat('t_'+name, col, tstrength(col))
    vn = N.new('ShaderNodeValue'); vn.name = 'val'; L.new(vn.outputs[0], v2s.inputs['Value']); L.new(v2s.outputs['String'], stc.inputs['String'])
    L.new(stc.outputs['Curve Instances'], ri.inputs[0]); L.new(ri.outputs[0], fc.inputs['Curve'])
    L.new(fc.outputs['Mesh'], sm.inputs['Geometry']); L.new(sm.outputs[0], go.inputs[0])
    md = o.modifiers.new('GN', 'NODES'); md.node_group = ng
    o['_ng'] = ng.name; o['flat'] = 1
    link(o, parent, loc); return o
def set_live(o, f, v):
    ng = bpy.data.node_groups[o['_ng']]; sk = ng.nodes['val'].outputs[0]
    sk.default_value = float(v); sk.keyframe_insert('default_value', frame=f)
def lerp_pref(kind):
    bpy.context.preferences.edit.keyframe_new_interpolation_type = kind
def key(o, path, f, v):
    setattr(o, path, v); o.keyframe_insert(path, frame=f)
FAST_IN, FAST_OUT = 4, 3   # v3.1: snappy pops (user: "more cuts and fast fading"); transitions start on their cue
FADE_IN, FADE_OUT = 6, 5   # v4: flat content (text, lines, images, groups) fades instead of scaling
def _fast(seq, fi=None, fo=None):
    fi = FAST_IN if fi is None else fi; fo = FAST_OUT if fo is None else fo
    seq = sorted(seq, key=lambda x: x[0]); out = [seq[0]]
    for f, v in seq[1:]:
        pf, pv = out[-1]
        if v > pv + .4 and f - pf > fi: f = pf + fi        # appear: starts on its cue, done in fi frames
        elif v < pv - .4 and f - pf > fo: f = pf + fo      # exit: starts on its cue, done in fo frames
        if f <= pf: f = pf + 1
        out.append((f, v))
    return out
FADES = {}   # object name -> [(frame, alpha)], applied to materials by apply_fades() in restore_scene()
def scale_seq(o, seq, base=(1,1,1)):
    """seq: [(frame, factor)]; factor 0 -> hidden. 3D objects scale (pop, compressed by _fast);
    flat objects (o['flat']) fade instead, over FADE_IN/FADE_OUT frames; values are clipped to 0..1 (no pulses)."""
    if o.get('flat'):
        FADES[o.name] = _fast([(f, min(max(v, 0.0), 1.0)) for f, v in seq], FADE_IN, FADE_OUT); return
    for f, s in _fast(seq):
        s = max(s, .001); o.scale = tuple(b*s for b in base); o.keyframe_insert('scale', frame=f)
def pop(o, f0, f1=None, d=10, base=(1,1,1)):
    seq = [(1, 0), (max(f0-1, 1), 0), (f0+d, 1)] if f0 > 2 else [(max(f0-1, 0), 0), (f0+d, 1)]
    if f1 is not None: seq += [(f1, 1), (f1+8, 0)]
    scale_seq(o, seq, base)
def cube(name, sx, sy, sz, col, loc=(0,0,0), parent=None, base=False, strength=.5, bevel=.0, solid=True, alpha=1.0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = (v.co.x*sx, v.co.y*sy, v.co.z*sz + (sz/2 if base else 0))
    me = bpy.data.meshes.new(P+name); bm.to_mesh(me); bm.free()
    me.materials.append(mat('m_'+name, col, strength, alpha, solid=solid))
    o = bpy.data.objects.new(P+name, me)
    if bevel:
        b = o.modifiers.new('bev', 'BEVEL'); b.width = bevel; b.segments = 3
        try: b.harden_normals = False
        except Exception: pass
    for p in me.polygons: p.use_smooth = bool(bevel)
    return link(o, parent, loc)
def wirebox(name, sx, sy, sz, col, th=.04, parent=None, strength=1.0):
    o = cube(name, sx, sy, sz, col, parent=parent, strength=strength, solid=False)
    w = o.modifiers.new('wire', 'WIREFRAME'); w.thickness = th; w.use_replace = True; w.use_even_offset = True
    return o
def polyline(name, pts, col, depth=.05, strength=1.0, parent=None, loc=(0,0,0), cyclic=False):
    cu = bpy.data.curves.new(P+name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = depth; cu.bevel_resolution = 3
    cu.use_fill_caps = True
    sp = cu.splines.new('POLY'); sp.points.add(len(pts)-1)
    for p, c in zip(sp.points, pts): p.co = (c[0], c[1], c[2], 1)
    sp.use_cyclic_u = cyclic
    cu.materials.append(mat('m_'+name, col, strength))
    o = bpy.data.objects.new(P+name, cu); o['flat'] = 1   # 2D lines fade instead of scaling from the card centre
    return link(o, parent, loc)
def bar_grow(o, f0, h, d=14, base_h=None):
    """bar mesh has origin at base; scale z 0->1. v5: render-hidden until it starts growing (a flat, not-yet-grown bar
    rendered as a dark sliver on the baseline)."""
    o.scale = (1, 1, .001); o.keyframe_insert('scale', frame=max(f0-1, 0))
    o.scale = (1, 1, 1); o.keyframe_insert('scale', frame=f0+d)
    if f0 > 2:
        o.hide_render = True; o.keyframe_insert('hide_render', frame=1)
        o.hide_render = False; o.keyframe_insert('hide_render', frame=f0)
        for fc in _fcurves(o.animation_data):
            if fc.data_path == 'hide_render':
                for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
    o.hide_render = False
def setup_scene(length, cam_drift=True, name='cam'):
    sc = SC
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 100
    sc.render.fps = 30; sc.frame_start = 1; sc.frame_end = length
    for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try: sc.render.engine = e; break
        except TypeError: pass
    try: sc.view_settings.view_transform = 'AgX'
    except Exception: pass
    w = bpy.data.worlds.new(P+'world'); w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (*lin('bg'), 1); bg.inputs['Strength'].default_value = 1.0
    sc.world = w
    cd = bpy.data.cameras.new(P+'cam'); cd.lens = 50; cd.sensor_width = 36
    cam = bpy.data.objects.new(P+'cam', cd); link(cam); sc.camera = cam
    cam.rotation_euler = (math.pi/2, 0, 0)
    lerp_pref('BEZIER')
    if cam_drift:
        key(cam, 'location', 1, (-.3, -22.6, .12)); key(cam, 'location', length, (.3, -21.4, -.12))
    else: cam.location = (0, -22.2, 0)
    ld = bpy.data.lights.new(P+'sun', 'SUN'); ld.energy = 3.0
    sun = bpy.data.objects.new(P+'sun', ld); link(sun, loc=(0, -5, 8)); sun.rotation_euler = (math.radians(55), 0, math.radians(25))
    ld2 = bpy.data.lights.new(P+'fill', 'AREA'); ld2.energy = 1500; ld2.size = 8; ld2.color = lin('blue')
    f = bpy.data.objects.new(P+'fill', ld2); link(f, loc=(-6, -8, 5)); f.rotation_euler = (math.radians(60), 0, math.radians(-25))
    return cam
def finish():
    bpy.context.window.scene = SC
def _interp(seq, f):
    if f <= seq[0][0]: return seq[0][1]
    for (a, va), (b, vb) in zip(seq, seq[1:]):
        if a <= f <= b: return va + (vb - va)*(f - a)/max(b - a, 1e-6)
    return seq[-1][1]
def _obj_mats(o):
    """(owner, index, material) for every material the object renders with (slots, or GN Set Material nodes)"""
    out = []
    for i, sl in enumerate(o.material_slots):
        if sl.material: out.append(('slot', i, sl.material))
    for md in o.modifiers:
        if md.type == 'NODES' and md.node_group:
            for n in md.node_group.nodes:
                if n.bl_idname == 'GeometryNodeSetMaterial' and n.inputs['Material'].default_value:
                    out.append((n, 0, n.inputs['Material'].default_value))
    return out
def _wrap_fade(m, seq):
    nt = m.node_tree; N, L = nt.nodes, nt.links
    out = next(n for n in N if n.type == 'OUTPUT_MATERIAL' and n.is_active_output) if any(n.type == 'OUTPUT_MATERIAL' and n.is_active_output for n in N) else next(n for n in N if n.type == 'OUTPUT_MATERIAL')
    lk = next((l for l in L if l.to_socket == out.inputs['Surface']), None)
    if lk is None: return
    src = lk.from_socket; L.remove(lk)
    tr = N.new('ShaderNodeBsdfTransparent'); mx = N.new('ShaderNodeMixShader'); mx.name = 'v4fade'
    L.new(tr.outputs[0], mx.inputs[1]); L.new(src, mx.inputs[2]); L.new(mx.outputs[0], out.inputs['Surface'])
    fac = mx.inputs[0]
    for f, v in seq:
        fac.default_value = v; fac.keyframe_insert('default_value', frame=f)
    fac.default_value = seq[0][1]
    if getattr(m, 'surface_render_method', 'DITHERED') != 'BLENDED':
        try: m.surface_render_method = 'DITHERED'   # depth-correct; fades resolve over the TAA samples
        except Exception: pass
def _fcurves(ad):
    if ad is None or ad.action is None: return []
    try:
        from bpy_extras import anim_utils
        cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
        return list(cb.fcurves) if cb else []
    except Exception:
        return list(getattr(ad.action, 'fcurves', []))
def apply_fades():
    """Combine each object's own fade with its ancestors' (min) and key a transparency mix on its materials.
    Room materials are never edited: P-objects using them get a P-prefixed copy (object-linked slot)."""
    done = {}
    for o in [o for o in SC.objects if o.name.startswith(P)]:
        seqs = []; a = o
        while a is not None:
            if a.name in FADES: seqs.append(FADES[a.name])
            a = a.parent
        if not seqs or o.type in ('EMPTY', 'CAMERA', 'LIGHT'): continue
        frames = sorted({f for s in seqs for f, _ in s})
        comb = [(f, min(_interp(s, f) for s in seqs)) for f in frames]
        comb = [c for i, c in enumerate(comb) if i in (0, len(comb)-1) or not (comb[i-1][1] == c[1] == comb[i+1][1])]
        if all(v >= .999 for _, v in comb): continue
        key_ = tuple(comb)
        # fully faded out -> also hidden from render (cheaper, and invisible blended surfaces never occlude anything)
        ad = o.animation_data
        if not (ad and ad.action and any('hide_render' in str(getattr(s_, 'data_path', '')) for s_ in _fcurves(ad))):
            for i, (f, v) in enumerate(comb):
                nxt = comb[i+1][1] if i + 1 < len(comb) else v
                o.hide_render = (v <= .001 and nxt <= .001); o.keyframe_insert('hide_render', frame=f)
            for fc in _fcurves(o.animation_data):
                if fc.data_path == 'hide_render':
                    for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
            o.hide_render = comb[0][1] <= .001
        for owner, i, m in _obj_mats(o):
            if not m.use_nodes: continue
            if m.name.startswith(P) and done.get(m.name) in (None, key_) and m.users <= 1 + (1 if owner != 'slot' else 0):
                m2 = m
            else:
                m2 = m.copy(); m2.name = P + 'f_' + m.name[:40]
                if owner == 'slot':
                    o.material_slots[i].link = 'OBJECT'; o.material_slots[i].material = m2
                else:
                    owner.inputs['Material'].default_value = m2
            if m2.name in done: continue
            _wrap_fade(m2, list(key_)); done[m2.name] = key_
def restore_scene():
    if SC is not None: apply_fades(); FADES.clear()
    if FROSTED and SC is not None: setup_frost(SC)
    bpy.context.window.scene = bpy.data.scenes['Scene']

def frost(sc, keys=None, frac=None):
    """Animate frost amount (fraction of image width; 0 = room fully sharp). keys=[(frame, frac)] or None for constant."""
    nt = sc.compositing_node_group; bl = nt.nodes.get('frost_blur')
    if bl is None: return
    keys = keys or [(1, FROST_FRAC if frac is None else frac)]
    W = sc.render.resolution_x
    for f, v in keys:
        bl.inputs['Size'].default_value = (v*W, v*W); bl.inputs['Size'].keyframe_insert('default_value', frame=f)
        ex = nt.nodes['frost_exp'].inputs['Exposure']      # sharp room shots are not darkened as much
        ex.default_value = FROST_EXP + (-0.15 - FROST_EXP)*(1 - min(v/FROST_FRAC, 1)); ex.keyframe_insert('default_value', frame=f)   # sharp room: -0.15
        dm = nt.nodes.get('frost_dim')
        if dm is not None:
            fs = next(x for x in dm.inputs if x.identifier == 'Factor_Float')
            fs.default_value = FROST_DIM*min(v/FROST_FRAC, 1); fs.keyframe_insert('default_value', frame=f)
        cp = nt.nodes.get('frost_cap')
        if cp is not None:
            fs = next(x for x in cp.inputs if x.identifier == 'Factor_Float')
            fs.default_value = min(v/FROST_FRAC, 1); fs.keyframe_insert('default_value', frame=f)

def setup_frost(sc):
    """Two view layers: BG = room (+Viz_Boxes), FG = section content (cards, text, charts). Compositor: BG -> blur -> darken -> FG alpha over.
    Called by restore_scene() once the builder has finished, so all P-prefixed objects can be moved to the Content collection."""
    cn = P + 'Content'
    content = bpy.data.collections.get(cn) or bpy.data.collections.new(cn)
    if content.name not in sc.collection.children: sc.collection.children.link(content)
    bgfx = bpy.data.collections.get(P + 'BGFX') or bpy.data.collections.new(P + 'BGFX')
    if bgfx.name not in sc.collection.children: sc.collection.children.link(bgfx)
    for o in list(sc.collection.objects):
        if o.name.startswith(P) and o.type not in ('LIGHT', 'CAMERA'):
            sc.collection.objects.unlink(o)    # o['bg']=1 -> room-space helper (BG layer only), else content (FG layer only)
            dst = bgfx if o.get('bg') else content
            if o.name not in dst.objects: dst.objects.link(o)
    sc.render.film_transparent = True
    bg = sc.view_layers[0]; bg.name = 'BG'
    fg = sc.view_layers.get('FG') or sc.view_layers.new('FG')
    bpy.context.window.scene = sc; bpy.context.view_layer.update()   # layer collections sync lazily
    def lc(vl, name):
        def walk(l):
            if l is None: return None
            if l.name == name: return l
            for c in l.children:
                r = walk(c)
                if r: return r
        return walk(vl.layer_collection)
    lc(bg, cn).exclude = True
    lc(fg, P + 'BGFX').exclude = True
    for rn in list(ROOM_COLLS) + ['Viz_Boxes']:
        l = lc(fg, rn)
        if l: l.exclude = True
    nt = bpy.data.node_groups.get(P+'frost') or bpy.data.node_groups.new(P+'frost', 'CompositorNodeTree')
    nt.nodes.clear(); nt.interface.clear()
    nt.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    N, L = nt.nodes, nt.links
    rb = N.new('CompositorNodeRLayers'); rb.scene = sc; rb.layer = 'BG'
    rf = N.new('CompositorNodeRLayers'); rf.scene = sc; rf.layer = 'FG'
    bl = N.new('CompositorNodeBlur'); bl.name = 'frost_blur'
    try: bl.inputs['Type'].default_value = 'Gaussian'
    except Exception: pass
    ex = N.new('CompositorNodeExposure'); ex.name = 'frost_exp'; ex.inputs['Exposure'].default_value = FROST_EXP
    ao = N.new('CompositorNodeAlphaOver'); go = N.new('NodeGroupOutput')
    ab = N.new('CompositorNodeAlphaOver')            # room over a dark warm backdrop (no transparent holes where the room has no walls)
    bk = N.new('CompositorNodeRGB'); bk.outputs[0].default_value = (.014, .011, .010, 1)
    L.new(rb.outputs['Image'], bl.inputs['Image']); L.new(bl.outputs['Image'], ex.inputs['Image'])
    # v4: flatten the frosted room toward a dark warm tone, so bright blobs (windows) never sit behind text at full strength
    dm = N.new('ShaderNodeMix'); dm.name = 'frost_dim'; dm.data_type = 'RGBA'; dm.blend_type = 'MIX'
    _sd = lambda ident: next(x for x in dm.inputs if x.identifier == ident)
    _sd('Factor_Float').default_value = FROST_DIM; _sd('B_Color').default_value = (.010, .008, .007, 1)
    L.new(ex.outputs['Image'], _sd('A_Color'))
    # v4: cap the frosted room's highlights (a blurred white vase behind a card washed text out)
    cp = N.new('ShaderNodeMix'); cp.name = 'frost_cap'; cp.data_type = 'RGBA'; cp.blend_type = 'DARKEN'
    _sc = lambda ident: next(x for x in cp.inputs if x.identifier == ident)
    _sc('Factor_Float').default_value = 1.0; _sc('B_Color').default_value = (*FROST_CAP, 1)
    L.new(next(x for x in dm.outputs if x.identifier == 'Result_Color'), _sc('A_Color'))
    L.new(bk.outputs[0], ab.inputs['Background']); L.new(next(x for x in cp.outputs if x.identifier == 'Result_Color'), ab.inputs['Foreground'])
    L.new(ab.outputs['Image'], ao.inputs['Background']); L.new(rf.outputs['Image'], ao.inputs['Foreground'])
    # v3 soft glow: bloom of the FG content only (room never blooms), added on top
    gl = N.new('CompositorNodeGlare'); gl.name = 'glow'
    for k, v in (('Type', 'Bloom'), ('Quality', 'High'), ('Threshold', GLOW[0]), ('Smoothness', .6), ('Size', GLOW[1]), ('Strength', GLOW[2])):
        try: gl.inputs[k].default_value = v
        except Exception as e: print('glare', k, e)
    add = N.new('ShaderNodeMix'); add.data_type = 'RGBA'; add.blend_type = 'ADD'; _si = lambda n, ident: next(x for x in n.inputs if x.identifier == ident); _si(add, 'Factor_Float').default_value = 1.0
    L.new(rf.outputs['Image'], gl.inputs['Image'])
    L.new(ao.outputs['Image'], _si(add, 'A_Color')); L.new(gl.outputs['Glare'], _si(add, 'B_Color'))
    L.new(next(x for x in add.outputs if x.identifier == 'Result_Color'), go.inputs[0])
    sc.compositing_node_group = nt
    sc.render.use_compositing = True
    frost(sc, FROST_KEYS, FROST_FRAC)


# ======================= Look v2 helpers =======================
SC_VIZ = [False]
ROOM_COLLS = ('Structure', 'GT_Objects', 'Tea Set', 't', 'Lighting_Camera')
FROSTED = True; FROST_FRAC = 0.025; FROST_KEYS = None
FROST_DIM = .35
FROST_CAP = (.075, .062, .052)   # linear; frosted room never brighter than this (warm dark grey)
FROST_EXP = -1.7   # v4: no glass slab any more, so the frosted room is darkened a little more for contrast
GLOW = (1.6, .55, .45)   # bloom threshold (scene-linear), size, strength; text/emission > threshold glows softly   # set FROST_KEYS=[(frame, frac)] before restore_scene() to animate the blur (0 = sharp room)
def make_section_scene(name, length, viz=False, exposure=-0.7, frosted=True):
    global STAGE, FROSTED, FROST_KEYS
    FROSTED = frosted; FROST_KEYS = None
    sc = reset(name); STAGE = None
    base = bpy.data.scenes['Scene']
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 100
    sc.render.fps = 30; sc.frame_start = 1; sc.frame_end = length
    for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try: sc.render.engine = e; break
        except TypeError: pass
    for a in ('use_raytracing', 'ray_tracing_method', 'use_shadows', 'use_fast_gi', 'fast_gi_method', 'shadow_ray_count',
              'shadow_step_count', 'fast_gi_ray_count', 'fast_gi_step_count', 'fast_gi_distance', 'taa_render_samples', 'light_threshold',
              'shadow_resolution_scale', 'use_volumetric_shadows'):
        try: setattr(sc.eevee, a, getattr(base.eevee, a))
        except Exception: pass
    try: sc.eevee.use_raytracing = True
    except Exception: pass
    try: sc.eevee.taa_render_samples = 96
    except Exception: pass
    sc.view_settings.view_transform = 'AgX'
    try: sc.view_settings.look = base.view_settings.look
    except Exception: pass
    sc.view_settings.exposure = exposure + 0.4   # v3.1: fewer lights, so the old -0.4..-0.7 compensation is mostly undone
    sc.world = base.world
    names = list(ROOM_COLLS) + (['Viz_Boxes'] if viz else [])
    for cn in names:
        c = bpy.data.collections.get(cn)
        if c and c.name not in sc.collection.children: sc.collection.children.link(c)
    SC_VIZ[0] = viz
    # section-only warm practicals (room lights are untouched)
    def plight(nm, typ, loc, energy, col, size=None, rot=None):
        ld = bpy.data.lights.new(P+nm, typ); ld.energy = energy; ld.color = col
        if size and typ == 'AREA': ld.size = size
        if typ == 'POINT': ld.shadow_soft_size = 0.25
        o = bpy.data.objects.new(P+nm, ld); sc.collection.objects.link(o); o.location = loc
        if rot: o.rotation_euler = rot
        return o
    lamp = bpy.data.objects.get('modern_ceiling_lamp_01')
    lp = (lamp.matrix_world.translation.x, lamp.matrix_world.translation.y, lamp.matrix_world.translation.z - 0.35) if lamp else (3, 2.4, 2.2)
    plight('lamp_warm', 'POINT', lp, 220, (1.0, .66, .36))   # v3.1 sparse lighting: window light + sky + this one practical
    for nm in ('Light_Ceiling_1', 'Light_Ceiling_2', 'Light_Ceiling_3', 'Light_Ceiling_4', 'Light_Ceiling_5'):
        o = bpy.data.objects.get(nm)
        if o: o.hide_render = True   # ceiling panels off (they overblew the room and doubled the shadow cost)
    return sc

def add_section_camera(sc, location, look_at, focus_distance=1.4, fstop=0.7, drift=0.03, push=0.0, lens=40):
    cd = bpy.data.cameras.new(P+'cam'); cd.lens = lens; cd.sensor_width = 36
    cd.dof.use_dof = not FROSTED; cd.dof.focus_distance = focus_distance; cd.dof.aperture_fstop = fstop
    cd.clip_start = 0.05
    cam = bpy.data.objects.new(P+'cam', cd); sc.collection.objects.link(cam); sc.camera = cam
    loc = Vector(location); d = (Vector(look_at) - loc).normalized()
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); cam.location = loc
    R = cam.rotation_euler.to_matrix(); right, up, fwd = R @ Vector((1, 0, 0)), R @ Vector((0, 1, 0)), -(R @ Vector((0, 0, 1)))
    lerp_pref('BEZIER')
    cam.keyframe_insert('location', frame=1)
    cam.location = loc + right*drift + up*drift*.4 + fwd*push
    cam.keyframe_insert('location', frame=sc.frame_end)
    cam.location = loc
    return cam

def make_stage(cam, dist=1.4, width_frac=0.88, drift=0.3):
    """Empty child of the camera, `dist` m ahead; maps the 16-unit-wide authoring frame to width_frac of the view."""
    global STAGE
    st = bpy.data.objects.new(P+'stage', None); SC.collection.objects.link(st); st.parent = cam
    s = width_frac * (cam.data.sensor_width / cam.data.lens * dist) / 16.0
    st.rotation_euler = (-math.pi/2, 0, 0); st.scale = (s, s, s); st.location = (0, 0, -dist)
    lerp_pref('BEZIER')
    st.keyframe_insert('location', frame=1)
    st.location = (drift*s*.5, drift*s*.25, -dist); st.keyframe_insert('location', frame=SC.frame_end)
    STAGE = st
    return st

SHARP = True  # v3.1: plain sharp corners on every card / chip (user: no rounding, no chamfer)
BEVEL_N = 1
def _rrect(w, h, r, n=None):
    if SHARP or r <= 0:
        return [(w/2, h/2), (-w/2, h/2), (-w/2, -h/2), (w/2, -h/2)]
    n = BEVEL_N if n is None else n
    pts = []
    for cx, cz, a0 in ((w/2-r, h/2-r, 0), (-w/2+r, h/2-r, 90), (-w/2+r, -h/2+r, 180), (w/2-r, -h/2+r, 270)):
        for i in range(n+1):
            a = math.radians(a0 + 90*i/n); pts.append((cx + r*math.cos(a), cz + r*math.sin(a)))
    return pts

def glass_card(sc, size=(15.6, 8.8), loc=(0, .35, 0), radius=.16, alpha=.93, name='card', f_in=1):
    """v4: no slab, no rim, no slide or drift. The frosted room is the only backdrop; this is an invisible anchor
    (kept so the section code that hangs content on cards still works). Content fades in with its own pops."""
    o = bpy.data.objects.new(P+name, None); link(o, STAGE, loc)
    o['size'] = size
    return o

def plate(name, w, h, loc=(0, 0, 0), parent=None, alpha=.9):
    """v4 backing for text over a SHARP room shot: flat dark rectangle, sharp corners, no rim, no accent."""
    bm = bmesh.new(); vs = [bm.verts.new((x, 0, z)) for x, z in _rrect(w, h, 0)]; bm.faces.new(vs[::-1])
    m = mat('pl_'+name, '0A0A0A', 1.0, alpha)
    try: m.use_transparency_overlap = True   # no depth prepass: hidden plates at the same spot must not occlude this one
    except Exception: pass
    me = bpy.data.meshes.new(P+name); bm.to_mesh(me); bm.free(); me.materials.append(m)
    o = bpy.data.objects.new(P+name, me); o['flat'] = 1
    return link(o, parent, loc)

def card_content(card, name='content'):
    """Empty on the card's front plane (stage plane y=0). Becomes the default parent for new objects."""
    global STAGE
    e = bpy.data.objects.new(P+name, None); SC.collection.objects.link(e)
    e.parent = card; e.location = (0, -card.location.y, 0)
    STAGE = e
    return e
use_card = card_content
def card_chart_root(card, name='chart'):
    e = bpy.data.objects.new(P+name, None); SC.collection.objects.link(e); e.parent = card
    e.location = (0, -card.location.y, 0); return e
def card_text(card, body, size=.5, col='white', bold=False, align='CENTER', loc=(0, 0, 0)):
    return text('ct_'+body[:10], body, size, col, bold, align, loc, card_chart_root(card, 'ctr_'+body[:6]))
