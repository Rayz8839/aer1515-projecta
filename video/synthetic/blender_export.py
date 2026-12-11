"""Export a Blender walk as raw data for a CA-1M-style sequence.

Run headless on a SAVED copy of the room (not the live session):
  blender.exe -b Room_v1.blend --python blender_export.py -- --out C:\\AER1515_Video\\assets\\synthetic_raw [--step 3] [--start 1] [--end 600] [--no_rgb]

Writes into --out:
  meta.json                 camera K (RGB + depth res), GT boxes (yaw-only, world), frame list
  rgb/<frame>.png           1024x768 render (scene engine, scene camera)
  raw/<frame>.npz           depth (float32 m, z-depth, 0 = miss) and ids (int16, GT index or -1) at depth res,
                            plus T_world_cam (4x4, OpenCV axes)
Depth and the instance map come from ray casting through each depth pixel centre, so they are exact.
make_sequence.py (WSL) turns this into boxer/sample_data/<seq>/.

Conventions (from build_scene.py): every detectable object is a top-level object in collection
"GT_Objects" with custom props gt_id / gt_category, rotated about Z only. Children belong to their root.
"""
import bpy, bmesh, json, math, os, sys
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(name, default=None, cast=str):
    if name in argv:
        return cast(argv[argv.index(name) + 1])
    return default
OUT = arg("--out", r"C:\AER1515_Video\assets\synthetic_raw")
STEP = arg("--step", 3, int)
START = arg("--start", 1, int)
END = arg("--end", None, int)
NO_RGB = "--no_rgb" in argv
DW, DH = arg("--depth_w", 256, int), arg("--depth_h", 192, int)

sc = bpy.context.scene
cam = sc.camera
END = END or sc.frame_end
os.makedirs(os.path.join(OUT, "rgb"), exist_ok=True)
os.makedirs(os.path.join(OUT, "raw"), exist_ok=True)

# ---- intrinsics (horizontal sensor fit, no shift) ----
W, H = sc.render.resolution_x, sc.render.resolution_y
cd = cam.data
assert abs(cd.shift_x) < 1e-6 and abs(cd.shift_y) < 1e-6, "camera shift not supported"
fx = cd.lens / cd.sensor_width * W if cd.sensor_fit in ("HORIZONTAL", "AUTO") else cd.lens / cd.sensor_height * H
K = [[fx, 0, W / 2], [0, fx, H / 2], [0, 0, 1]]
s = DW / W
assert abs(DH / H - s) < 1e-6, "depth res must keep the RGB aspect"
fxd, cxd, cyd = fx * s, DW / 2, DH / 2

# ---- GT boxes ----
gt_col = bpy.data.collections["GT_Objects"]
roots = [o for o in gt_col.all_objects if o.get("gt_id") is not None and (o.parent is None or o.parent.get("gt_id") is None)]
roots.sort(key=lambda o: o["gt_id"])
name2idx = {}
boxes = []
for i, r in enumerate(roots):
    stack = [r]; members = []
    while stack:
        o = stack.pop(); members.append(o); name2idx[o.name] = i; stack.extend(o.children)
    yaw = r.matrix_world.to_euler("XYZ").z
    Rz = Matrix.Rotation(yaw, 3, "Z")
    Rinv = Rz.transposed()
    pts = []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in members:
        if o.type != "MESH":
            continue
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        mw = o.matrix_world
        for v in me.vertices:
            pts.append(Rinv @ (mw @ v.co))
        oe.to_mesh_clear()
    P = np.array([tuple(p) for p in pts])
    lo, hi = P.min(0), P.max(0)
    c_local = Vector(((lo + hi) / 2).tolist())
    boxes.append(dict(id=str(r["gt_id"]), category=str(r.get("gt_category", "object")),
                      position=list(Rz @ c_local), scale=(hi - lo).tolist(),
                      R=[list(row) for row in Rz], yaw=yaw, name=r.name))
print(f"GT objects: {len(boxes)}")

# ---- per-frame ----
C = Matrix(((1, 0, 0), (0, -1, 0), (0, 0, -1)))  # Blender cam -> OpenCV cam axes
us = (np.arange(DW) + 0.5 - cxd) / fxd
vs = (np.arange(DH) + 0.5 - cyd) / fxd
frames = list(range(START, END + 1, STEP))
meta = dict(W=W, H=H, K=K, depth_W=DW, depth_H=DH, K_depth=[[fxd, 0, cxd], [0, fxd, cyd], [0, 0, 1]],
            fps=sc.render.fps / sc.render.fps_base, step=STEP, frames=frames, boxes=boxes,
            engine=sc.render.engine)
with open(os.path.join(OUT, "meta.json"), "w") as f:
    json.dump(meta, f, indent=1)

for fr in frames:
    sc.frame_set(fr)
    dg = bpy.context.evaluated_depsgraph_get()
    mw = cam.matrix_world.copy()
    R_bl = mw.to_3x3().normalized()
    R_cv = R_bl @ C
    o = mw.translation
    T = np.eye(4); T[:3, :3] = np.array(R_cv); T[:3, 3] = np.array(o)
    fwd = Vector(R_cv.col[2])
    depth = np.zeros((DH, DW), np.float32)
    ids = np.full((DH, DW), -1, np.int16)
    for j, v in enumerate(vs):
        for i, u in enumerate(us):
            d = R_cv @ Vector((u, v, 1.0))
            hit, loc, _n, _fi, ob, _m = sc.ray_cast(dg, o, d.normalized(), distance=50.0)
            if hit:
                depth[j, i] = (loc - o).dot(fwd)
                ids[j, i] = name2idx.get(ob.original.name if ob else "", -1)
    np.savez_compressed(os.path.join(OUT, "raw", f"{fr:05d}.npz"), depth=depth, ids=ids, T_world_cam=T)
    if not NO_RGB:
        sc.render.filepath = os.path.join(OUT, "rgb", f"{fr:05d}.png")
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGB"
        bpy.ops.render.render(write_still=True)
    print(f"frame {fr} done", flush=True)
print("EXPORT DONE")
