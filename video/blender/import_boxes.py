r"""Load Boxer results (and GT) into the live Blender scene as animated 3D box wireframes.

exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\import_boxes.py").read())

Creates collection "Viz_Boxes" (rebuilt on every run) with one object per layer:
  Box_<cfg>_frame   per-frame boxes; each sampled frame's boxes show on [f, f+step-1] of the 30 fps walk
  Box_<cfg>_fused   fused room map (boxer_3dbbs_fused_nms.csv), static
  Box_GT            ground-truth boxes, static
Each object is a point cloud (one point per box: centre, size, rotation, frame window) turned into
constant-thickness tubes by the shared geometry-nodes group "BoxWire" (radius = modifier input "Radius").
Toggle layers with hide_viewport / hide_render; colours come from emission materials "BoxMat_<cfg>".
"""
import bpy, csv, json, os
from mathutils import Quaternion, Matrix

REPO = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project"
SEQ = "ca1m-syn-room"
CONFIGS = {  # name: (results dir, RGB colour)
    "gt2d_perfect": ("gt2d_perfect", (0.05, 0.80, 0.20)),
    "yoloe_perfect": ("yoloe_perfect", (1.00, 0.50, 0.02)),
    "yoloe_da3n": ("yoloe_da3n", (0.05, 0.30, 1.00)),
    "yoloe_nodepth": ("yoloe_nodepth", (1.00, 0.23, 0.23)),
}
GT_COLOUR = (0.95, 0.95, 0.95)
RADIUS = 0.0035


def frame_map():
    p = os.path.join(REPO, "boxer", "sample_data", SEQ, "frames.csv")
    m = {}
    with open(p) as f:
        for r in csv.DictReader(f):
            m[int(r["time_ns"])] = int(r["blender_frame"])
    return m


def read_boxes(path, fmap, step):
    out = []
    with open(path) as f:
        for r in csv.DictReader(f):
            t = int(r["time_ns"])
            q = Quaternion((float(r["qw_world_object"]), float(r["qx_world_object"]),
                            float(r["qy_world_object"]), float(r["qz_world_object"])))
            out.append(dict(c=(float(r["tx_world_object"]), float(r["ty_world_object"]), float(r["tz_world_object"])),
                            s=(float(r["scale_x"]), float(r["scale_y"]), float(r["scale_z"])),
                            e=tuple(q.to_euler("XYZ")),
                            f0=fmap.get(t, -1) if t else -1, f1=(fmap.get(t, -1) + step - 1) if t else -1,
                            p=float(r.get("prob", 1) or 1)))
    return out


def gt_boxes():
    import glob
    p = glob.glob(os.path.join(REPO, "boxer", "sample_data", SEQ, "*", "world.gt", "instances.json"))[0]
    out = []
    for b in json.load(open(p)):
        e = Matrix(b["R"]).to_euler("XYZ")
        out.append(dict(c=tuple(b["position"]), s=tuple(b["scale"]), e=tuple(e), f0=-1, f1=-1, p=1.0, id=b["id"]))
    return out


def node_group():
    name = "BoxWire"
    for ng in [n for n in bpy.data.node_groups if n.name.startswith(name)]:
        bpy.data.node_groups.remove(ng)
    g = bpy.data.node_groups.new(name, "GeometryNodeTree")
    g.is_modifier = True
    iface = g.interface
    iface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    r_in = iface.new_socket("Radius", in_out="INPUT", socket_type="NodeSocketFloat"); r_in.default_value = RADIUS
    iface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = g.nodes, g.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")

    def attr(name, dtype):
        n = N.new("GeometryNodeInputNamedAttribute"); n.data_type = dtype; n.inputs["Name"].default_value = name; return n
    a_size, a_rot = attr("size", "FLOAT_VECTOR"), attr("rot", "FLOAT_VECTOR")
    a_f0, a_f1 = attr("f0", "INT"), attr("f1", "INT")
    t = N.new("GeometryNodeInputSceneTime")
    # visible if f0 < 0 (static) or f0 <= frame <= f1
    ge = N.new("FunctionNodeCompare"); ge.data_type = "FLOAT"; ge.operation = "GREATER_EQUAL"
    le = N.new("FunctionNodeCompare"); le.data_type = "FLOAT"; le.operation = "LESS_EQUAL"
    st = N.new("FunctionNodeCompare"); st.data_type = "FLOAT"; st.operation = "LESS_THAN"; st.inputs[1].default_value = 0.0
    L.new(t.outputs["Frame"], ge.inputs[0]); L.new(a_f0.outputs["Attribute"], ge.inputs[1])
    L.new(t.outputs["Frame"], le.inputs[0]); L.new(a_f1.outputs["Attribute"], le.inputs[1])
    L.new(a_f0.outputs["Attribute"], st.inputs[0])
    b_and = N.new("FunctionNodeBooleanMath"); b_and.operation = "AND"
    b_or = N.new("FunctionNodeBooleanMath"); b_or.operation = "OR"
    L.new(ge.outputs[0], b_and.inputs[0]); L.new(le.outputs[0], b_and.inputs[1])
    L.new(b_and.outputs[0], b_or.inputs[0]); L.new(st.outputs[0], b_or.inputs[1])
    cube = N.new("GeometryNodeMeshCube")  # 1 m cube, so instance scale = box size
    inst = N.new("GeometryNodeInstanceOnPoints")
    L.new(gi.outputs[0], inst.inputs["Points"]); L.new(b_or.outputs[0], inst.inputs["Selection"])
    L.new(cube.outputs["Mesh"], inst.inputs["Instance"])
    L.new(a_rot.outputs["Attribute"], inst.inputs["Rotation"]); L.new(a_size.outputs["Attribute"], inst.inputs["Scale"])
    real = N.new("GeometryNodeRealizeInstances"); L.new(inst.outputs[0], real.inputs[0])
    m2c = N.new("GeometryNodeMeshToCurve"); L.new(real.outputs[0], m2c.inputs["Mesh"])
    circ = N.new("GeometryNodeCurvePrimitiveCircle"); circ.inputs["Resolution"].default_value = 6
    L.new(gi.outputs["Radius"], circ.inputs["Radius"])
    c2m = N.new("GeometryNodeCurveToMesh"); L.new(m2c.outputs[0], c2m.inputs["Curve"]); L.new(circ.outputs["Curve"], c2m.inputs["Profile Curve"])
    sm = N.new("GeometryNodeSetMaterial"); sm.name = "SetMat"
    L.new(c2m.outputs[0], sm.inputs["Geometry"]); L.new(sm.outputs[0], go.inputs[0])
    return g


def material(name, rgb, strength=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*rgb, 1); em.inputs["Strength"].default_value = strength
    out = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(em.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (*rgb, 1)
    return m


def make_layer(name, boxes, mat, group, coll):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(boxes))
    me.vertices.foreach_set("co", [v for b in boxes for v in b["c"]])
    for an, dt, key in (("size", "FLOAT_VECTOR", "s"), ("rot", "FLOAT_VECTOR", "e")):
        a = me.attributes.new(an, dt, "POINT"); a.data.foreach_set("vector", [v for b in boxes for v in b[key]])
    for an, key in (("f0", "f0"), ("f1", "f1")):
        a = me.attributes.new(an, "INT", "POINT"); a.data.foreach_set("value", [b[key] for b in boxes])
    a = me.attributes.new("prob", "FLOAT", "POINT"); a.data.foreach_set("value", [b["p"] for b in boxes])
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    g = group.copy(); g.name = f"BoxWire_{name}"
    g.nodes["SetMat"].inputs["Material"].default_value = mat
    mod = ob.modifiers.new("BoxWire", "NODES"); mod.node_group = g
    me.materials.append(mat)
    return ob


def build():
    coll = bpy.data.collections.get("Viz_Boxes")
    if coll:
        for o in list(coll.objects):
            me = o.data; bpy.data.objects.remove(o)
            if me and me.users == 0: bpy.data.meshes.remove(me)
    else:
        coll = bpy.data.collections.new("Viz_Boxes"); bpy.context.scene.collection.children.link(coll)
    group = node_group()
    fmap = frame_map()
    step = sorted(fmap.values())[1] - sorted(fmap.values())[0]
    report = {}
    gt = gt_boxes()
    make_layer("Box_GT", gt, material("BoxMat_GT", GT_COLOUR, 1.0), group, coll); report["GT"] = len(gt)
    for cfg, (d, rgb) in CONFIGS.items():
        mat = material(f"BoxMat_{cfg}", rgb)
        base = os.path.join(REPO, "results", "synthetic", d, SEQ)
        pf = read_boxes(os.path.join(base, "boxer_3dbbs.csv"), fmap, step)
        fu = read_boxes(os.path.join(base, "boxer_3dbbs_fused_nms.csv"), fmap, step)
        for b in fu: b["f0"] = b["f1"] = -1
        make_layer(f"Box_{cfg}_frame", pf, mat, group, coll)
        ob = make_layer(f"Box_{cfg}_fused", fu, mat, group, coll)
        ob.hide_viewport = ob.hide_render = True
        report[cfg] = (len(pf), len(fu))
    print("Viz_Boxes:", report)


build()
