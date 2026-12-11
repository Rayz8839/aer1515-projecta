"""Image/data assets for the section builders (WSL, .venv). Writes to
C:\\AER1515_Video\\assets\\generated\\ (Blender loads them from there).

  .venv/bin/python video/synthetic/make_assets.py

- depth/<frame>_{rgb,perfect,da3n,err}.png   S5: RGB, perfect depth, DA3-Nested depth (same turbo colour map,
                                              0.5-4.5 m), abs error map (0-15 cm, magma) at a few walk frames
- det2d/<frame>_yoloe.png                     S2/S6: RGB with YOLOE 2D boxes drawn (orange), and _yoloe.json boxes
                                              in RGB pixels with labels/probs
- refine/<gt_id>_perframe.json                S8: per-frame yoloe_da3n boxes matched to one object + its fused box + GT
- summary.json                                synthetic metrics of all configs
"""
import csv, glob, json, os
import numpy as np, cv2

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SEQ = "ca1m-syn-room"
OUT = "/mnt/c/AER1515_Video/assets/generated"
data = glob.glob(f"{ROOT}/boxer/sample_data/{SEQ}/*/world.gt")[0][:-9]
frames = {int(r["blender_frame"]): r["time_ns"] for r in csv.DictReader(open(f"{ROOT}/boxer/sample_data/{SEQ}/frames.csv"))}
for d in ("depth", "det2d", "refine"):
    os.makedirs(f"{OUT}/{d}", exist_ok=True)

def cmap(d, lo, hi, cm):
    x = np.clip((d - lo) / (hi - lo), 0, 1)
    im = cv2.applyColorMap((x * 255).astype(np.uint8), cm)
    im[d <= 0] = 0
    return im

PICK = [94, 208, 304, 400, 520]
for fr in PICK:
    t = frames[fr]
    rgb = cv2.imread(f"{data}/{t}.wide/image.png")
    gt = cv2.imread(f"{data}/{t}.wide/depth.png", -1).astype(np.float32) / 1000
    da = cv2.imread(f"{ROOT}/results/depth/da3nested_syn/{SEQ}/{t}.png", -1).astype(np.float32) / 1000
    H, W = rgb.shape[:2]
    up = lambda a: cv2.resize(a, (W, H), interpolation=cv2.INTER_NEAREST)
    da = cv2.resize(da, (gt.shape[1], gt.shape[0]), interpolation=cv2.INTER_NEAREST) if da.shape != gt.shape else da
    cv2.imwrite(f"{OUT}/depth/{fr:05d}_rgb.png", rgb)
    cv2.imwrite(f"{OUT}/depth/{fr:05d}_perfect.png", cmap(up(gt), 0.5, 4.5, cv2.COLORMAP_TURBO))
    cv2.imwrite(f"{OUT}/depth/{fr:05d}_da3n.png", cmap(up(da), 0.5, 4.5, cv2.COLORMAP_TURBO))
    err = np.where(gt > 0, np.abs(da - gt), 0)
    cv2.imwrite(f"{OUT}/depth/{fr:05d}_err.png", cmap(up(err), 0.0, 0.15, cv2.COLORMAP_MAGMA))

# YOLOE 2D boxes (stored in the 960x960 stretched frame)
rows = list(csv.DictReader(open(f"{ROOT}/results/det2d/yoloe_syn/{SEQ}/owl_2dbbs.csv")))
for fr in PICK:
    t = frames[fr]
    rgb = cv2.imread(f"{data}/{t}.wide/image.png"); H, W = rgb.shape[:2]
    bx = []
    for r in rows:
        if abs(int(r["time_ns"]) - int(t)) > 1000:
            continue
        sx, sy = W / float(r["img_width"]), H / float(r["img_height"])
        b = [float(r["x1"]) * sx, float(r["y1"]) * sy, float(r["x2"]) * sx, float(r["y2"]) * sy]
        bx.append(dict(box=[round(v, 1) for v in b], name=r["name"], prob=round(float(r["prob"]), 3)))
        cv2.rectangle(rgb, (int(b[0]), int(b[1])), (int(b[2]), int(b[3])), (5, 128, 255), 2)
    cv2.imwrite(f"{OUT}/det2d/{fr:05d}_yoloe.png", rgb)
    json.dump(dict(frame=fr, W=W, H=H, boxes=bx), open(f"{OUT}/det2d/{fr:05d}_yoloe.json", "w"), indent=1)

# S8: per-frame boxes of one object (nearest centre to its GT, within 0.35 m)
world = {b["id"]: b for b in json.load(open(f"{data}/world.gt/instances.json"))}
def rd(p):
    return list(csv.DictReader(open(p)))
pf = rd(f"{ROOT}/results/synthetic/yoloe_da3n/{SEQ}/boxer_3dbbs.csv")
fu = rd(f"{ROOT}/results/synthetic/yoloe_da3n/{SEQ}/boxer_3dbbs_fused_nms.csv")
inv = {v: k for k, v in frames.items()}
def box(r):
    return dict(c=[float(r[f"t{a}_world_object"]) for a in "xyz"], q=[float(r[f"q{a}_world_object"]) for a in "wxyz"],
                s=[float(r[f"scale_{a}"]) for a in "xyz"], prob=float(r["prob"]))
for gid in ("chair_01", "teapot_01", "sofa_01"):
    g = world[gid]; c = np.array(g["position"])
    near = [dict(frame=inv.get(r["time_ns"], -1), **box(r)) for r in pf
            if np.linalg.norm(np.array([float(r[f"t{a}_world_object"]) for a in "xyz"]) - c) < 0.35]
    fz = min(fu, key=lambda r: np.linalg.norm(np.array([float(r[f"t{a}_world_object"]) for a in "xyz"]) - c))
    json.dump(dict(gt=g, per_frame=near, fused=box(fz)), open(f"{OUT}/refine/{gid}_perframe.json", "w"), indent=1)
    print(gid, "per-frame boxes:", len(near))

summ = {}
for m in glob.glob(f"{ROOT}/results/synthetic/*/metrics.json"):
    summ[os.path.basename(os.path.dirname(m))] = json.load(open(m))
json.dump(summ, open(f"{OUT}/summary.json", "w"), indent=1)
print("assets ->", OUT)
