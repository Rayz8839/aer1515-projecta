"""Turn blender_export.py output into a CA-1M-style sequence Boxer and eval_map.py can read.

  .venv/bin/python video/synthetic/make_sequence.py --raw /mnt/c/AER1515_Video/assets/synthetic_raw --seq ca1m-syn-room

Writes boxer/sample_data/<seq>/<seq>/ (layout in video/synthetic/BOXER_INPUT_SPEC.md):
  world.gt/instances.json, <tag>.wide/{image.png, image/K.json, depth.png, instances.json}, <tag>.gt/RT.json
plus <seq>/frames.csv (blender frame -> tag) for putting results back into Blender.
Visibility: an object is listed in a frame if it covers at least --min_px depth pixels (ray-cast instance map).
"""
import argparse, json, os, shutil, csv
import numpy as np
import cv2

ap = argparse.ArgumentParser()
ap.add_argument("--raw", required=True)
ap.add_argument("--seq", default="ca1m-syn-room")
ap.add_argument("--root", default=os.path.join(os.path.dirname(__file__), "..", "..", "boxer", "sample_data"))
ap.add_argument("--min_px", type=int, default=10, help="min visible depth pixels (of 256x192) to list an object")
a = ap.parse_args()

meta = json.load(open(os.path.join(a.raw, "meta.json")))
seq_dir = os.path.join(os.path.abspath(a.root), a.seq)
data = os.path.join(seq_dir, a.seq.split("-")[-1])
if os.path.isdir(seq_dir):
    shutil.rmtree(seq_dir)
os.makedirs(os.path.join(data, "world.gt"))

boxes = meta["boxes"]
world = [dict(id=b["id"], category=b["category"], position=b["position"], scale=b["scale"], R=b["R"]) for b in boxes]
json.dump(world, open(os.path.join(data, "world.gt", "instances.json"), "w"), indent=1)

fps = meta["fps"]
rows = []
n_vis = []
for fr in meta["frames"]:
    raw = os.path.join(a.raw, "raw", f"{fr:05d}.npz")
    rgb = os.path.join(a.raw, "rgb", f"{fr:05d}.png")
    if not os.path.exists(raw):
        continue
    tag = str(10**15 + round(fr / fps * 1e9))          # equal-width ns timestamp
    z = np.load(raw)
    wide, gt = os.path.join(data, tag + ".wide"), os.path.join(data, tag + ".gt")
    os.makedirs(os.path.join(wide, "image")); os.makedirs(gt)
    if os.path.exists(rgb):
        shutil.copy(rgb, os.path.join(wide, "image.png"))
    json.dump(meta["K"], open(os.path.join(wide, "image", "K.json"), "w"))
    d_mm = np.clip(np.round(z["depth"] * 1000.0), 0, 65535).astype(np.uint16)
    cv2.imwrite(os.path.join(wide, "depth.png"), d_mm)
    ids, cnt = np.unique(z["ids"][z["ids"] >= 0], return_counts=True)
    vis = [boxes[i]["id"] for i, c in zip(ids, cnt) if c >= a.min_px]
    json.dump([{"id": v} for v in vis], open(os.path.join(wide, "instances.json"), "w"))
    json.dump(z["T_world_cam"].tolist(), open(os.path.join(gt, "RT.json"), "w"))
    rows.append((fr, tag, len(vis))); n_vis.append(len(vis))

with open(os.path.join(seq_dir, "frames.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["blender_frame", "time_ns", "n_visible"]); w.writerows(rows)
print(f"{a.seq}: {len(rows)} frames, {len(boxes)} GT objects, visible per frame mean {np.mean(n_vis):.1f} "
      f"(min {min(n_vis)}, max {max(n_vis)}) -> {seq_dir}")
