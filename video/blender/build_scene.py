# Poly Haven fetch helpers (exec'd by build_scene.py)
import bpy, os, json, urllib.request
CACHE = r"C:\Users\alege\OneDrive\Documents\AER1515_Presentation_Assets\polyhaven"
UA = {"User-Agent": "asset-fetch/1.0"}

def _get(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r, open(dest + ".part", "wb") as f:
        f.write(r.read())
    os.replace(dest + ".part", dest)
    return dest

def _files(aid):
    p = os.path.join(CACHE, "api", aid + ".json")
    if not os.path.exists(p):
        _get("https://api.polyhaven.com/files/" + aid, p)
    return json.load(open(p))

def fetch_model(aid, res="2k"):
    j = _files(aid)
    b = j["blend"].get(res) or j["blend"]["1k"]
    d = os.path.join(CACHE, "models", aid)
    path = _get(b["blend"]["url"], os.path.join(d, os.path.basename(b["blend"]["url"])))
    for rel, info in b["blend"].get("include", {}).items():
        _get(info["url"], os.path.join(d, *rel.split("/")))
    return path

def fetch_tex(aid, res="2k"):
    """returns dict map->path (diff, nor_gl, rough, ao, disp, arm)"""
    j = _files(aid)
    out = {}
    d = os.path.join(CACHE, "textures", aid)
    for key, name, fmt in (("Diffuse", "diff", "jpg"), ("nor_gl", "nor", "png"), ("Rough", "rough", "jpg"), ("AO", "ao", "jpg"), ("Displacement", "disp", "png"), ("arm", "arm", "jpg")):
        if key in j:
            r = j[key].get(res) or j[key].get("1k")
            f = r.get(fmt) or r.get("jpg") or r.get("png") or r.get("exr")
            if f is None:
                continue
            out[name] = _get(f["url"], os.path.join(d, os.path.basename(f["url"])))
    return out

def fetch_hdri(aid, res="2k"):
    j = _files(aid)
    f = j["hdri"][res]
    f = f.get("hdr") or f.get("exr")
    return _get(f["url"], os.path.join(CACHE, "hdri", os.path.basename(f["url"])))

# ============================================================================
# build_scene.py : photoreal open-plan room (kitchen + dining + lounge) for the
# AER1515 Boxer demo. Re-runnable: rebuilds its own collections each time.
# Metres, Z up, floor z=0. Room x 0..6, y 0..4.5, ceiling 2.7.
# ============================================================================
import math, random, bmesh
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

OUT_BLEND = r"C:\Users\alege\OneDrive\Documents\AER1515_Presentation_Assets\Blender_Scene\Room_v1.blend"
scene = bpy.context.scene
W_, D_, H_ = 6.0, 4.5, 2.7           # room size
MY_COLLS = ["Structure", "GT_Objects", "Lighting_Camera", "_tmp_import"]
GT = {}   # gt_id -> object

# ---------------------------------------------------------------- cleanup
def cleanup():
    # rescue tea objects (they are reused, not deleted)
    tea = [o for o in bpy.data.objects if o.name.startswith("tea_")]
    for o in tea:
        m = o.matrix_world.copy(); o.parent = None; o.matrix_world = m
    tc = bpy.data.collections.get("Tea Set") or bpy.data.collections.new("Tea Set")
    if tc.name not in scene.collection.children:
        scene.collection.children.link(tc)
    for o in tea:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        tc.objects.link(o)
    for cn in MY_COLLS:
        c = bpy.data.collections.get(cn)
        if c:
            for o in list(c.all_objects):
                bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.collections.remove(c)
    for n in ("Light", "Camera"):
        o = bpy.data.objects.get(n)
        if o:
            bpy.data.objects.remove(o, do_unlink=True)
    for cam in [c for c in bpy.data.cameras if c.users == 0]:
        bpy.data.cameras.remove(cam)
    for l in [l for l in bpy.data.lights if l.users == 0]:
        bpy.data.lights.remove(l)
    for me in [m for m in bpy.data.meshes if m.users == 0]:
        bpy.data.meshes.remove(me)
    bpy.data.orphans_purge(do_recursive=True)

def new_coll(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c

# ---------------------------------------------------------------- materials
def _img(path, cs):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = cs
    return im

def pbr_material(name, texid, rough_mul=1.0, tint=None, base_color=None):
    t = fetch_tex(texid)
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bs.outputs[0], out.inputs[0])
    uv = nt.nodes.new("ShaderNodeTexCoord")
    def tex(path, cs):
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = _img(path, cs)
        nt.links.new(uv.outputs["UV"], n.inputs[0]); return n
    if base_color is None:
        d = tex(t["diff"], "sRGB"); col = d.outputs[0]
    else:
        rgb = nt.nodes.new("ShaderNodeRGB"); rgb.outputs[0].default_value = base_color; col = rgb.outputs[0]
    if "ao" in t:
        ao = tex(t["ao"], "Non-Color")
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"
        mx.inputs[0].default_value = 0.6
        nt.links.new(col, mx.inputs[6]); nt.links.new(ao.outputs[0], mx.inputs[7]); col = mx.outputs[2]
    if tint:
        mx2 = nt.nodes.new("ShaderNodeMix"); mx2.data_type = "RGBA"; mx2.blend_type = "MULTIPLY"
        mx2.inputs[0].default_value = 1.0; mx2.inputs[7].default_value = tint
        nt.links.new(col, mx2.inputs[6]); col = mx2.outputs[2]
    nt.links.new(col, bs.inputs["Base Color"])
    if "rough" in t:
        r = tex(t["rough"], "Non-Color")
        if rough_mul != 1.0:
            mm = nt.nodes.new("ShaderNodeMath"); mm.operation = "MULTIPLY"; mm.inputs[1].default_value = rough_mul
            nt.links.new(r.outputs[0], mm.inputs[0]); nt.links.new(mm.outputs[0], bs.inputs["Roughness"])
        else:
            nt.links.new(r.outputs[0], bs.inputs["Roughness"])
    if "nor" in t:
        n = tex(t["nor"], "Non-Color")
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(n.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], bs.inputs["Normal"])
    return m

def flat_material(name, rgba, rough=0.4, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    bs = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Base Color"].default_value = rgba
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    return m

# ---------------------------------------------------------------- geometry
def uv_project(me, tile):
    """world-axis box UV in metres/tile (mesh coords)."""
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uvl = me.uv_layers.active.data
    for p in me.polygons:
        n = p.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            if ax == 0: uvl[li].uv = (v.y / tile, v.z / tile)
            elif ax == 1: uvl[li].uv = (v.x / tile, v.z / tile)
            else: uvl[li].uv = (v.x / tile, v.y / tile)

class Builder:
    """accumulates axis aligned (optionally bevelled) boxes into one mesh"""
    def __init__(self, mats):
        self.bm = bmesh.new(); self.mats = mats
    def box(self, x0, x1, y0, y1, z0, z1, mat=0, bevel=0.0):
        bm = self.bm
        r = bmesh.ops.create_cube(bm, size=1.0)
        vs = r["verts"]
        for v in vs:
            v.co = Vector(((x0 + x1) / 2 + v.co.x * (x1 - x0), (y0 + y1) / 2 + v.co.y * (y1 - y0), (z0 + z1) / 2 + v.co.z * (z1 - z0)))
        faces = {f for v in vs for f in v.link_faces}
        for f in faces: f.material_index = mat
        if bevel > 0:
            edges = list({e for v in vs for e in v.link_edges})
            bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", profile=0.7)
    def build(self, name, tiles, coll):
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        for m in self.mats: me.materials.append(m)
        uv_project(me, tiles)
        for p in me.polygons: p.use_smooth = False
        ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
        return ob

def bbox_world(o, include_children=True):
    dg = bpy.context.evaluated_depsgraph_get()
    mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
    objs = [o] + (list(o.children_recursive) if include_children else [])
    for ob in objs:
        if ob.type != "MESH": continue
        oe = ob.evaluated_get(dg)
        for c in oe.bound_box:
            w = oe.matrix_world @ Vector(c)
            mn = Vector(min(a, b) for a, b in zip(mn, w)); mx = Vector(max(a, b) for a, b in zip(mx, w))
    return mn, mx

def mesh_bvh(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    verts = []; tris = []
    for o in objs:
        for ob in [o] + list(o.children_recursive):
            if ob.type != "MESH": continue
            oe = ob.evaluated_get(dg); me = oe.to_mesh()
            me.calc_loop_triangles()
            base = len(verts)
            verts += [oe.matrix_world @ v.co for v in me.vertices]
            tris += [tuple(base + i for i in t.vertices) for t in me.loop_triangles]
            oe.to_mesh_clear()
    return BVHTree.FromPolygons(verts, tris)

def support_z(objs, x, y, r=0.0, zmax=3.0):
    bvh = mesh_bvh(objs); best = None
    pts = [(x, y)] if r == 0 else [(x, y)] + [(x + r * math.cos(a), y + r * math.sin(a)) for a in (0, 1.57, 3.14, 4.71)]
    for px, py in pts:
        h = bvh.ray_cast(Vector((px, py, zmax)), Vector((0, 0, -1)))
        if h[0] is not None and (best is None or h[0].z > best): best = h[0].z
    return best

# ---------------------------------------------------------------- GT / import
def register(ob, gid, cat, gtc):
    for c in list(ob.users_collection): c.objects.unlink(ob)
    gtc.objects.link(ob)
    ob["gt_id"] = gid; ob["gt_category"] = cat
    ob.name = gid
    GT[gid] = ob
    return ob

def import_asset(aid, res="2k", tmp=None, scale=1.0, resmooth=None):
    """append all meshes of a Poly Haven .blend, bake rig/modifiers to ONE mesh,
    origin at bottom centre, no rotation. Returns object (not in any collection)."""
    path = fetch_model(aid, res)
    before_img = set(bpy.data.images)
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = list(src.objects)
    objs = [o for o in dst.objects if o]
    for o in objs: tmp.objects.link(o)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    pieces = []
    for o in objs:
        if o.type != "MESH" or o.name.startswith(("wdg_", "hlp_", "Sphere_stash")) or o.hide_render: continue
        if o.display_type in ("WIRE", "BOUNDS") and o.hide_render: continue
        oe = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(oe, depsgraph=dg)
        me.transform(oe.matrix_world)
        n = bpy.data.objects.new(aid, me); tmp.objects.link(n); pieces.append(n)
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()
    if len(pieces) > 1:
        with bpy.context.temp_override(active_object=pieces[0], selected_editable_objects=pieces, selected_objects=pieces):
            bpy.ops.object.join()
    ob = pieces[0]; ob.name = aid
    me = ob.data
    if resmooth or not me.has_custom_normals:   # keep the asset's own split normals unless resmooth given
        bm_ = bmesh.new(); bm_.from_mesh(me)
        if resmooth: bmesh.ops.recalc_face_normals(bm_, faces=bm_.faces)
        for e in bm_.edges:
            e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(resmooth or 45))
        for f_ in bm_.faces: f_.smooth = True
        bm_.to_mesh(me); bm_.free()
    if scale != 1.0: me.transform(Matrix.Scale(scale, 4))
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    off = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)))
    me.transform(Matrix.Translation(-off))
    # fix image paths
    d = os.path.dirname(path)
    for im in set(bpy.data.images) - before_img:
        if im.source == "FILE":
            p = bpy.path.abspath(im.filepath)
            if not os.path.exists(p):
                q = os.path.join(d, "textures", os.path.basename(p))
                if os.path.exists(q): im.filepath = q; im.reload()
    ob.rotation_euler = (0, 0, 0)
    return ob


def split_mesh(ob, group_fn):
    """split ob's mesh by loose islands; group_fn(list of island verts) -> group key. returns {key: new mesh}"""
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table()
    seen = set(); vg = {}
    for v in bm.verts:
        if v.index in seen: continue
        st = [v]; seen.add(v.index); comp = []
        while st:
            a = st.pop(); comp.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b.index not in seen: seen.add(b.index); st.append(b)
        k = group_fn(comp)
        for c in comp: vg[c.index] = k
    bm.free(); out = {}
    for k in set(vg.values()):
        bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if vg[v.index] != k], context="VERTS")
        me = bpy.data.meshes.new(ob.name + "_part"); bm.to_mesh(me); bm.free()
        for m in ob.data.materials: me.materials.append(m)
        out[k] = me
    return out

def mk(me, name, loc, yaw, coll):
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob); put(ob, *loc, yaw); return ob

def dims(ob):
    mn, mx = bbox_world(ob); return mx - mn, mn, mx

# ============================================================== BUILD START
cleanup()
C_STR = new_coll("Structure"); C_GT = new_coll("GT_Objects"); C_LC = new_coll("Lighting_Camera"); C_TMP = new_coll("_tmp_import")
C_TMP.hide_viewport = False

mat_floor = pbr_material("room_floor", "laminate_floor_02")
mat_wall = pbr_material("room_wall", "painted_plaster_wall", tint=(1.15, 1.09, 1.0, 1))
mat_ceil = pbr_material("room_ceiling", "painted_plaster_wall", tint=(1.3, 1.3, 1.3, 1))
mat_marble = pbr_material("room_butcher_block", "oak_veneer_01")
mat_tile = pbr_material("room_backsplash", "interior_tiles")
mat_glass = None
mat_kwood = pbr_material("room_kitchen_wood", "kitchen_wood")
mat_frame = flat_material("room_frame", (0.9, 0.9, 0.88, 1), 0.5)
mat_handle = flat_material("room_handle", (0.75, 0.62, 0.35, 1), 0.3, 1.0)
mat_dark = flat_material("room_plinth", (0.05, 0.05, 0.05, 1), 0.6)
mat_shelf = flat_material("room_shelf_wood", (0.45, 0.30, 0.17, 1), 0.5)

T = 0.12   # wall thickness
def structure(name, cat, mats, tile, boxes):
    b = Builder(mats)
    for bx in boxes: b.box(*bx)
    ob = b.build(name, tile, C_STR); ob["gt_category"] = cat
    return ob

# door: west wall y 0.8..1.8, h 2.05 ; window: south wall x 1.7..3.5, z 0.9..2.1
DY0, DY1, DH = 0.8, 1.8, 2.05
WX0, WX1, WZ0, WZ1 = 1.7, 3.5, 0.9, 2.1
structure("Floor", "floor", [mat_floor], 1.2, [(-T, W_ + T, -T, D_ + T, -0.1, 0.0, 0)])
structure("Ceiling", "ceiling", [mat_ceil], 2.0, [(-T, W_ + T, -T, D_ + T, H_, H_ + 0.1, 0)])
structure("Wall_North", "wall", [mat_wall], 2.0, [(-T, W_ + T, D_, D_ + T, 0, H_, 0)])
structure("Wall_East", "wall", [mat_wall], 2.0, [(W_, W_ + T, 0, D_, 0, H_, 0)])
structure("Wall_South", "wall", [mat_wall], 2.0, [
    (-T, WX0, -T, 0, 0, H_, 0), (WX1, W_ + T, -T, 0, 0, H_, 0),
    (WX0, WX1, -T, 0, 0, WZ0, 0), (WX0, WX1, -T, 0, WZ1, H_, 0)])
structure("Wall_West", "wall", [mat_wall], 2.0, [
    (-T, 0, 0, DY0, 0, H_, 0), (-T, 0, DY1, D_, 0, H_, 0), (-T, 0, DY0, DY1, DH, H_, 0)])
f = 0.05
structure("Window_Frame", "wall", [mat_frame], 1.0, [
    (WX0, WX1, -T, 0.0, WZ0, WZ0 + f, 0, 0.003), (WX0, WX1, -T, 0.0, WZ1 - f, WZ1, 0, 0.003),
    (WX0, WX0 + f, -T, 0.0, WZ0, WZ1, 0, 0.003), (WX1 - f, WX1, -T, 0.0, WZ0, WZ1, 0, 0.003),
    ((WX0 + WX1) / 2 - 0.02, (WX0 + WX1) / 2 + 0.02, -0.08, -0.02, WZ0, WZ1, 0, 0.002),
    (WX0 - 0.04, WX1 + 0.04, 0.0, 0.07, WZ0 - 0.03, WZ0 + 0.01, 0, 0.004)])
structure("Door_Frame", "wall", [mat_frame], 1.0, [
    (-T, 0.0, DY0, DY0 + f, 0, DH, 0, 0.003), (-T, 0.0, DY1 - f, DY1, 0, DH, 0, 0.003),
    (-T, 0.0, DY0, DY1, DH - f, DH, 0, 0.003)])
# rug (fabric look via flat colour) goes to Structure (excluded from GT)
rug = structure("Rug", "floor", [pbr_material("room_rug", "wool_boucle")], 1.0, [(4.2, 5.75, 1.05, 2.75, 0.0, 0.012, 0, 0.004)])

# window glass (thin, alpha-blended so it works in EEVEE and Cycles)
mat_glass = flat_material("room_glass", (0.9, 0.95, 1.0, 1), 0.03)
_bs = next(n for n in mat_glass.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
_bs.inputs["Alpha"].default_value = 0.12
try: _bs.inputs["IOR"].default_value = 1.45
except Exception: pass
try: mat_glass.surface_render_method = "BLENDED"
except Exception: pass
structure("Window_Glass", "wall", [mat_glass], 1.0, [(WX0 + f, WX1 - f, -0.06, -0.055, WZ0 + f, WZ1 - f, 0)])
# tiled backsplash behind the counter (0.5 m, z 0.90..1.40) on the north wall
_bsp = structure("Backsplash", "wall", [mat_tile], 0.6, [(0.0, 4.0, D_ - 0.012, D_, 0.90, 1.40, 0)])
for _l in _bsp.data.uv_layers.active.data:   # rotate UVs 45 deg so the tile grid is square, not diamond
    u, v = _l.uv; c_, s_ = math.cos(math.pi / 4), math.sin(math.pi / 4); _l.uv = (u * c_ - v * s_, u * s_ + v * c_)

# ---- world light
tex_path = fetch_hdri("studio_country_hall")
world = scene.world or bpy.data.worlds.new("World"); scene.world = world; world.use_nodes = True
nt = world.node_tree; nt.nodes.clear()
wo = nt.nodes.new("ShaderNodeOutputWorld"); bg = nt.nodes.new("ShaderNodeBackground")
env = nt.nodes.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(tex_path, check_existing=True)
bg.inputs["Strength"].default_value = 1.0
nt.links.new(env.outputs[0], bg.inputs[0]); nt.links.new(bg.outputs[0], wo.inputs[0])

def area(name, loc, rot, size, energy, color=(1, 1, 1), sy=None):
    l = bpy.data.lights.new(name, "AREA"); l.energy = energy; l.size = size
    if sy: l.shape = "RECTANGLE"; l.size_y = sy
    l.color = color
    o = bpy.data.objects.new(name, l); o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]
    C_LC.objects.link(o); return o
area("Light_Window", (2.6, 0.15, 1.5), (90, 0, 0), 1.7, 450, (1.0, 0.97, 0.92), sy=1.1)
for i, (x, y) in enumerate([(1.4, 1.5), (4.6, 1.5), (1.4, 3.3), (4.6, 3.3), (3.0, 2.4)]):
    area("Light_Ceiling_%d" % (i + 1), (x, y, H_ - 0.02), (0, 0, 0), 0.7, 55, (1.0, 0.92, 0.82))

# ============================================================== KITCHEN
def cabinet(gid, x0, x1):
    Wd = x1 - x0; b = Builder([mat_kwood, mat_marble, mat_handle, mat_dark])
    hw = Wd / 2
    b.box(-hw, hw, -0.25, 0.30, 0.0, 0.10, 3)                       # plinth
    b.box(-hw, hw, -0.28, 0.30, 0.10, 0.86, 0, 0.002)              # carcass
    b.box(-hw, hw, -0.325, 0.30, 0.86, 0.90, 1, 0.003)             # marble top (25 mm overhang)
    n = max(1, round(Wd / 0.6)); wm = Wd / n; g = 0.004; ft = 0.018
    for i in range(n):
        a = -hw + i * wm + g; c = -hw + (i + 1) * wm - g; xm = (a + c) / 2
        if i % 2 == 0:   # door
            b.box(a, c, -0.28 - ft, -0.28, 0.115, 0.855, 0, 0.003)
            hx = c - 0.05 if i % 4 == 0 else a + 0.05
            b.box(hx - 0.006, hx + 0.006, -0.28 - ft - 0.024, -0.28 - ft, 0.66, 0.80, 2, 0.002)
        else:            # two drawers
            for z0, z1 in ((0.115, 0.48), (0.485, 0.855)):
                b.box(a, c, -0.28 - ft, -0.28, z0, z1, 0, 0.003)
                zc = (z0 + z1) / 2
                b.box(xm - 0.07, xm + 0.07, -0.28 - ft - 0.024, -0.28 - ft, zc - 0.006, zc + 0.006, 2, 0.002)
    ob = b.build(gid, 0.8, C_TMP)
    for p in ob.data.polygons: p.use_smooth = False
    ob.location = ((x0 + x1) / 2, D_ - 0.30, 0)
    return register(ob, gid, "cabinet", C_GT)

cabinet("cabinet_01", 0.05, 0.90); cabinet("cabinet_02", 0.90, 1.75); cabinet("cabinet_03", 2.30, 4.00)

# wall shelf
b = Builder([mat_shelf]); b.box(-0.60, 0.60, -0.125, 0.125, 0.0, 0.03, 0, 0.003)
for sx in (-0.45, 0.45): b.box(sx - 0.01, sx + 0.01, 0.0, 0.125, -0.12, 0.0, 0, 0.002)  # brackets (under board, to wall)
shelf = b.build("shelf_01", 1.0, C_TMP)
# bracket verts below z=0 -> shift so bottom is origin
shelf.data.transform(Matrix.Translation((0, 0, 0.12))); shelf.location = (3.25, D_ - 0.125, 1.38)
register(shelf, "shelf_01", "shelf", C_GT)

def put(ob, x, y, z=0.0, yaw=0.0):
    ob.location = (x, y, z); ob.rotation_euler = (0, 0, math.radians(yaw))

def asset(aid, gid, cat, res="2k", scale=1.0, resmooth=None):
    ob = import_asset(aid, res, C_TMP, scale, resmooth); return register(ob, gid, cat, C_GT)

def rest(ob, x, y, supports, yaw=0.0, r=None, dz=0.0):
    """put ob (origin = bottom centre) at x,y on the highest support under its footprint"""
    d, _, _ = dims(ob)
    rr = (min(d.x, d.y) / 2 * 0.6) if r is None else r
    z = support_z(supports, x, y, rr)
    put(ob, x, y, z + dz, yaw); bpy.context.view_layer.update()
    return ob

stove = asset("electric_stove", "stove_01", "stove")
d, _, _ = dims(stove); put(stove, 2.025, D_ - d.y / 2 - 0.005, 0, 0)
sup_counter = [GT["cabinet_01"], GT["cabinet_02"], GT["cabinet_03"], stove]
bpy.context.view_layer.update()
pot = asset("pot_enamel_01", "pot_01", "pot"); rest(pot, 1.95, D_ - 0.40, [stove], 0)
pan = asset("brass_pan_01", "pan_01", "pan"); rest(pan, 1.30, D_ - 0.33, [GT["cabinet_02"]], 90)
jug = asset("jug_01", "jug_01", "jug"); rest(jug, 0.45, D_ - 0.20, [GT["cabinet_01"]], 25)
board = asset("wooden_cutting_board", "cutting_board_01", "cutting board"); rest(board, 3.00, D_ - 0.32, [GT["cabinet_03"]], 4)
for i, (ax, ay) in enumerate([(2.93, D_ - 0.30), (3.12, D_ - 0.34)]):
    ap = asset("food_apple_01", "apple_%02d" % (i + 1), "apple", res="1k"); rest(ap, ax, ay, [board], 40 * i, r=0)
kettle = asset("vintage_electric_kettle", "kettle_01", "kettle"); rest(kettle, 3.65, D_ - 0.22, [GT["cabinet_03"]], -20)
planter = asset("planter_pot_clay", "plant_01", "plant"); rest(planter, 3.0, D_ - 0.12, [shelf], 0)

# ============================================================== DINING
TC = Vector((2.6, 1.7))   # table centre
table = asset("round_wooden_table_01", "table_01", "table", scale=0.76)   # catalogue table is 1.0 m high (bar height): scaled to a 0.76 m dining table
put(table, TC.x, TC.y, 0, 0); bpy.context.view_layer.update()
for i, (ang, jit) in enumerate([(100, 8), (190, -10), (250, 6)]):
    ch = asset("dining_chair_02", "chair_%02d" % (i + 1), "chair")
    a = math.radians(ang); r = 0.70
    put(ch, TC.x + r * math.cos(a), TC.y + r * math.sin(a), 0, ang - 90 + jit)

ztab = support_z([table], TC.x, TC.y + 0.0, 0.0) if False else None
def table_top_z():
    return max(support_z([table], TC.x + dx, TC.y + dy) or 0 for dx, dy in [(0.3, 0.3), (-0.3, 0.3), (0.3, -0.3), (-0.3, -0.3)])
ZT = table_top_z()

def place_group(objs, target, yaw_deg, zbase):
    for o in objs:
        m = o.matrix_world.copy(); o.parent = None; o.matrix_world = m
    bpy.context.view_layer.update()
    mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
    for o in objs:
        a, b_ = bbox_world(o, False); mn = Vector(map(min, mn, a)); mx = Vector(map(max, mx, b_))
    cxy = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, 0))
    dyaw = math.radians(yaw_deg) - objs[0].rotation_euler.z
    M = Matrix.Translation((target[0], target[1], zbase - mn.z)) @ Matrix.Rotation(dyaw, 4, "Z") @ Matrix.Translation(-cxy)
    for o in objs: o.matrix_world = M @ o.matrix_world
    bpy.context.view_layer.update()

def tea(name, gid, cat, objs, off, yaw, lid=None):
    place_group(objs, (TC.x + off[0], TC.y + off[1]), yaw, ZT)
    return objs

def T_(n): return bpy.data.objects["tea_" + n]
tea_layout = [  # (gid, cat, group object names, offset from table centre, yaw)
    ("teapot_01", "teapot", ["teapot", "teapot_lid"], (0.23, 0.16), 200),
    ("sugar_cup_01", "cup", ["sugar_cup", "sugar_cup_lid"], (0.02, 0.31), 100),
    ("saucer_01", "saucer", ["saucer_01", "cup_small_01"], (0.30, -0.12), 20),
    ("saucer_02", "saucer", ["saucer_02", "cup_small_02"], (0.14, -0.33), 330),
    ("plate_01", "plate", ["plate_square"], (-0.28, -0.12), 10),
    ("plate_02", "plate", ["plate_circular"], (-0.12, -0.33), 0)]
for gid, cat, names, off, yaw in tea_layout:
    objs = [T_(n) for n in names]
    if len(objs) == 2 and objs[1].name.endswith("lid"):
        place_group(objs, (TC.x + off[0], TC.y + off[1]), yaw, ZT)
        objs[1].parent = objs[0]; objs[1].matrix_parent_inverse = objs[0].matrix_world.inverted()
    else:
        place_group(objs, (TC.x + off[0], TC.y + off[1]), yaw, ZT)
# register tea GT (cups are separate GT objects, lids ride with body)
def reg_tea(o, gid, cat):
    for c in list(o.users_collection): c.objects.unlink(o)
    C_GT.objects.link(o); o["gt_id"] = gid; o["gt_category"] = cat; o.name = "tea_" + gid if False else o.name; GT[gid] = o
reg_tea(T_("teapot"), "teapot_01", "teapot"); reg_tea(T_("teapot_lid"), "teapot_lid_01", "lid")
reg_tea(T_("sugar_cup"), "sugar_cup_01", "cup"); reg_tea(T_("sugar_cup_lid"), "sugar_cup_lid_01", "lid")
reg_tea(T_("saucer_01"), "saucer_01", "saucer"); reg_tea(T_("cup_small_01"), "cup_01", "cup")
reg_tea(T_("saucer_02"), "saucer_02", "saucer"); reg_tea(T_("cup_small_02"), "cup_02", "cup")
reg_tea(T_("plate_square"), "plate_01", "plate"); reg_tea(T_("plate_circular"), "plate_02", "plate")
# lids are children -> not top-level GT objects: clear their gt props
for lid in ("teapot_lid_01", "sugar_cup_lid_01"):
    o = GT.pop(lid); del o["gt_id"]; del o["gt_category"]

vase = asset("ceramic_vase_02", "vase_01", "vase"); rest(vase, TC.x - 0.02, TC.y - 0.0, [table], 0, r=0.08)
bowl = asset("wooden_bowl_01", "bowl_01", "bowl"); rest(bowl, TC.x - 0.20, TC.y + 0.17, [table], 15, r=0.1)
for i, (ax, ay) in enumerate([(-0.23, 0.15), (-0.15, 0.20)]):
    ap = asset("food_apple_01", "apple_%02d" % (i + 3), "apple", res="1k")
    rest(ap, TC.x + ax, TC.y + ay, [bowl], 70 * i, r=0)

# ============================================================== LOUNGE
sofa = asset("sofa_02", "sofa_01", "sofa", resmooth=85); d = dims(sofa)[0]
put(sofa, W_ - d.y / 2 - 0.02, 1.9, 0, -90)
side = asset("gallinera_table", "side_table_01", "table"); d = dims(side)[0]
put(side, W_ - d.y / 2 - 0.02, 3.3, 0, -90); bpy.context.view_layer.update()
lamp = asset("desk_lamp_arm_01", "lamp_01", "lamp"); rest(lamp, W_ - 0.34, 3.3, [side], -100, r=0.1)
shelfb = asset("wooden_bookshelf_worn", "bookshelf_01", "bookshelf"); d = dims(shelfb)[0]
put(shelfb, 5.2, D_ - d.y / 2 - 0.02, 0, 0)
plant = asset("potted_plant_02", "plant_02", "plant"); put(plant, 5.45, 0.55, 0, 30)
basket = asset("wicker_basket_01", "basket_01", "basket"); put(basket, 4.85, 3.5, 0, 20)
bpy.context.view_layer.update()

# ============================================================== DECOR (Poly Haven models)
bpy.context.view_layer.update()
# bookshelf shelf-board heights (ray cast down through the shelf interior)
_bvh = mesh_bvh([shelfb]); _zs = []; _o = Vector((5.2, D_ - 0.25, 2.2))
while True:
    h = _bvh.ray_cast(_o, Vector((0, 0, -1)))
    if h[0] is None: break
    _zs.append(round(h[0].z, 3)); _o = Vector((_o.x, _o.y, h[0].z - 0.01))
print("bookshelf surfaces z:", _zs)
SHELF_Z = [z for z in _zs if 0.3 < z < 1.9]

lamp2 = asset("modern_ceiling_lamp_01", "ceiling_lamp_01", "lamp")
put(lamp2, TC.x, TC.y, H_ - dims(lamp2)[0].z + 0.003, 0); bpy.context.view_layer.update()
_lz = lamp2.location.copy()
# GT box = shade (+bulb/socket) only; cord + canopy become a separate Structure object
_parts = split_mesh(lamp2, lambda comp: "cord" if sum(c.co.z for c in comp) / len(comp) > 0.43 else "shade")
_old = lamp2.data; lamp2.data = _parts["shade"]; bpy.data.meshes.remove(_old)
_cord = mk(_parts["cord"], "Ceiling_Lamp_Cord", _lz, 0, C_STR); _cord["gt_category"] = "ceiling"
_cord.location.z = _lz.z
def on_wall(aid, gid, cat, wall, along, zc, res="2k"):
    ob = asset(aid, gid, cat, res); d = dims(ob)[0]; e = 0.004
    if wall == "E": put(ob, W_ - d.y / 2 - e, along, zc - d.z / 2, -90)
    elif wall == "S": put(ob, along, d.y / 2 + e, zc - d.z / 2, 180)
    elif wall == "W": put(ob, d.y / 2 + e, along, zc - d.z / 2, 90)
    else: put(ob, along, D_ - d.y / 2 - e, zc - d.z / 2, 0)
    return ob
on_wall("hanging_picture_frame_01", "picture_frame_01", "picture frame", "E", 1.9, 1.45)
on_wall("hanging_picture_frame_02", "picture_frame_02", "picture frame", "S", 4.7, 1.5)
on_wall("wall_clock", "clock_01", "clock", "N", 1.15, 1.85)


# pictures: Poly Haven asset thumbnails as the artwork (the frames ship with blank art)
for _fid, _aid in (("picture_frame_01", "kloofendal_48d_partly_cloudy_puresky"), ("picture_frame_02", "studio_country_hall")):
    try:
        _p = _get("https://cdn.polyhaven.com/asset_img/thumbs/%s.png?width=512&height=512" % _aid, os.path.join(CACHE, "thumbs", _aid + ".png"))
        _im = bpy.data.images.load(_p, check_existing=True)
        for _m in GT[_fid].data.materials:
            for _n in _m.node_tree.nodes:
                if _n.type == "TEX_IMAGE" and _n.image and "artwork_diff" in _n.image.name: _n.image = _im
    except Exception as _e:
        print("picture art skipped:", _e)

spoon = asset("wooden_spoon", "spoon_01", "spoon"); rest(spoon, 0.74, D_ - 0.45, [GT["cabinet_01"]], 35)
wine = asset("wine_bottles_01", "bottles_tmp", "bottle"); rest(wine, 3.48, D_ - 0.14, [shelf], 0)
_w0 = wine.location.copy()
# find the bottle centres from the large body islands, then assign every island to the nearest centre
_bm = bmesh.new(); _bm.from_mesh(wine.data); _bm.verts.ensure_lookup_table(); _seen = set(); _centres = []
for v in _bm.verts:
    if v.index in _seen: continue
    st = [v]; _seen.add(v.index); comp = []
    while st:
        a_ = st.pop(); comp.append(a_)
        for e in a_.link_edges:
            b_ = e.other_vert(a_)
            if b_.index not in _seen: _seen.add(b_.index); st.append(b_)
    if len(comp) > 1000: _centres.append((min(c.co.x for c in comp) + max(c.co.x for c in comp)) / 2)
_bm.free(); _centres.sort()
def _near(comp):
    x = (min(c.co.x for c in comp) + max(c.co.x for c in comp)) / 2
    return min(range(len(_centres)), key=lambda i: abs(_centres[i] - x))
_bp = split_mesh(wine, _near)
for i in sorted(_bp):
    me = _bp[i]; xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    off = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs))); me.transform(Matrix.Translation(-off))
    bo = mk(me, "bottle_%02d" % (i + 1), _w0 + off, 0, C_GT); bo["gt_id"] = bo.name; bo["gt_category"] = "bottle"; GT[bo.name] = bo
bpy.data.objects.remove(wine, do_unlink=True); GT.pop("bottles_tmp", None)
books = asset("book_encyclopedia_set_01", "books_01", "books"); put(books, 4.88, D_ - 0.30, 1.277, 0)
books2 = asset("book_encyclopedia_set_01", "books_02", "books"); put(books2, 5.50, D_ - 0.30, 1.663, 0)
print("books dims", [round(x, 3) for x in dims(books)[0]])
bpy.context.view_layer.update()

# ============================================================== WALK CAMERA
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1024, 768, 100
scene.render.fps = 30; scene.frame_start, scene.frame_end = 1, 600
cd = bpy.data.cameras.new("WalkCam"); cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36.0; cd.lens = 30.01
cd.clip_start = 0.05; cd.clip_end = 60
cam = bpy.data.objects.new("WalkCam", cd); C_LC.objects.link(cam); scene.camera = cam
cam.rotation_mode = "XYZ"

# (frame, camera position, look-at target)
PATH = [
    (1,   (0.25, 1.30, 1.50), (3.0, 1.9, 1.2)),
    (50,  (0.80, 1.80, 1.50), (1.4, 4.2, 1.0)),
    (110, (1.10, 3.00, 1.50), (1.6, 4.4, 0.9)),
    (170, (1.85, 3.10, 1.50), (2.1, 4.4, 0.9)),
    (230, (2.75, 3.10, 1.50), (3.4, 4.4, 0.95)),
    (280, (3.30, 2.85, 1.50), (3.0, 4.3, 1.0)),
    (320, (3.55, 2.30, 1.45), (2.7, 1.8, 0.78)),
    (370, (3.66, 1.70, 1.46), (2.7, 1.7, 0.78)),
    (420, (3.52, 1.05, 1.46), (2.7, 1.6, 0.78)),
    (465, (3.65, 0.65, 1.50), (2.9, 1.0, 0.85)),
    (510, (3.95, 0.90, 1.50), (5.2, 3.9, 1.1)),
    (560, (4.05, 1.40, 1.50), (5.7, 1.9, 0.6)),
    (600, (4.15, 1.75, 1.50), (5.8, 1.9, 0.5)),
]
prev = None
for fr, p, t in PATH:
    cam.location = p
    q = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y")
    e = q.to_euler("XYZ", prev or Euler((math.radians(90), 0, 0)))
    cam.rotation_euler = e; prev = e
    cam.keyframe_insert("location", frame=fr); cam.keyframe_insert("rotation_euler", frame=fr)
random.seed(7)
def _fcurves(ad):
    act = ad.action
    if hasattr(act, "fcurves"): return list(act.fcurves)
    out = []
    for ly in act.layers:
        for st in ly.strips:
            for cb in st.channelbags: out += list(cb.fcurves)
    return out
for fc in _fcurves(cam.animation_data):
    for kp in fc.keyframe_points: kp.interpolation = "BEZIER"
    pass   # v5: no handheld NOISE modifiers on the walk camera (user: eliminate all camera shake)

# ============================================================== IMAGE PATHS (absolute, none missing)
ASSET_ROOT = os.path.dirname(CACHE)
_index = {}
for _dp, _dn, _fn in os.walk(ASSET_ROOT):
    for _f in _fn:
        if _f.lower().endswith((".png", ".jpg", ".jpeg", ".exr", ".hdr", ".tif", ".tiff")): _index.setdefault(_f.lower(), os.path.join(_dp, _f))
_missing = []
for _im in bpy.data.images:
    if _im.source != "FILE" or _im.packed_file or not _im.filepath: continue
    _ap = os.path.normpath(bpy.path.abspath(_im.filepath))
    if not os.path.exists(_ap):
        _q = _index.get(os.path.basename(_ap).lower())
        if _q: _ap = _q
    if os.path.exists(_ap):
        if _im.filepath != _ap: _im.filepath = _ap
        try: _im.reload()
        except Exception: pass
    else:
        _missing.append(_im.name)
print("images with missing files:", len(_missing), _missing)

# ============================================================== RENDER SETUP
try:
    scene.render.engine = "BLENDER_EEVEE"
except TypeError as e:
    print("engine:", e)
for attr, val in (("use_raytracing", True), ("use_shadows", True), ("taa_render_samples", 64)):
    try: setattr(scene.eevee, attr, val)
    except Exception as e: print("eevee", attr, "n/a")
try:
    scene.view_settings.view_transform = "AgX"
except TypeError as e:
    print("view", e); scene.view_settings.view_transform = "Filmic"
try: scene.view_settings.look = "AgX - Base Contrast"
except Exception: pass
scene.view_settings.exposure = 0.0
try: bpy.data.collections["_tmp_import"].hide_viewport = False
except Exception: pass
for cn in ("_tmp_import",):
    c = bpy.data.collections.get(cn)
    if c and not c.objects: bpy.data.collections.remove(c)
bpy.data.orphans_purge(do_recursive=True)
scene.frame_set(1)
