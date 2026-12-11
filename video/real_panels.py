#!/usr/bin/env python3
"""Clean, text-free panels from real CA-1M data for the presentation video.

    .venv/bin/python video/real_panels.py [out_dir]
"""
import csv
import json
import os
import sys

import cv2
import numpy as np
import torch
from matplotlib import colormaps
from matplotlib.colors import LinearSegmentedColormap, to_rgb
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "boxer"))
from loaders.ca_loader import CALoader  # noqa: E402
from utils.file_io import read_obb_csv  # noqa: E402
from utils.image import draw_bb3s  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else "/mnt/c/AER1515_Video/assets/generated/real"
RES = os.path.join(ROOT, "results", "ca1m")
BG, GAP, W = (17, 17, 17), 24, 1920
WHITE, GOLD, TEAL, RED, GREEN, BLUE = "#F2F2F2", "#C9A646", "#3FB8AF", "#E05A4F", "#5DBB63", "#7FA3C7"
rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
os.makedirs(OUT, exist_ok=True)

GOOD = ("ca1m-val-45662921", 623)
BAD = ("ca1m-val-45261615", 114)
DET = ("ca1m-val-42897552", 18)
BEST = ("ca1m-val-42897552", 125)
ERRCMAP = LinearSegmentedColormap.from_list("err", [BLUE, "#1A1A1A", GOLD])


def load(seq, frame, tw):
    loader = CALoader(seq, start_frame=1, skip_frames=1, max_frames=99999, resize=None)
    d = loader.load(frame)
    img = (d["img0"][0].permute(1, 2, 0).numpy() * 255).astype(np.uint8)
    H, Wi = img.shape[:2]
    s = tw / Wi
    th = round(H * s)
    small = np.array(Image.fromarray(img).resize((tw, th), Image.LANCZOS))
    return dict(loader=loader, d=d, img=small, cam=d["cam0"].scale(s), s=s, size=(tw, th), seq=seq,
                tag=loader.image_tags[frame], t=int(d["time_ns0"]), full=(Wi, H))


def tile_w(n):
    return (W - GAP * (n - 1)) // n


def draw3d(img, F, obbs, color, thick, alpha=1.0):
    if len(obbs) == 0:
        return img
    layer = np.ascontiguousarray(img.copy())
    draw_bb3s(layer, F["d"]["T_world_rig0"], F["cam"], obbs, draw_label=False, colors=[rgb(color)] * len(obbs), thickness=thick)
    if alpha >= 1:
        return layer
    m = (layer != img).any(2)[..., None]
    return np.where(m, (img * (1 - alpha) + layer * alpha).astype(np.uint8), img)


def draw2d(img, boxes, color, s, thick=2):
    out = np.ascontiguousarray(img.copy())
    for x1, y1, x2, y2 in boxes:
        cv2.rectangle(out, (round(x1 * s), round(y1 * s)), (round(x2 * s), round(y2 * s)), rgb(color), thick, cv2.LINE_AA)
    return out


def lidar_pred(F, name):
    loader, seq = F["loader"], F["seq"]
    lid = np.array(Image.open(os.path.join(loader.data_dir, F["tag"] + ".wide", "depth.png"))).astype(np.float32) / 1000
    pr = None
    if name:
        pr = np.array(Image.open(os.path.join(ROOT, "results", "depth", name, seq, F["tag"] + ".png"))
                      .resize(lid.shape[::-1], Image.NEAREST)).astype(np.float32) / 1000
    return lid, pr


def colorize(a, cmap, vmin, vmax, valid, size):
    c = (colormaps[cmap](np.clip((a - vmin) / (vmax - vmin), 0, 1))[..., :3] * 255).astype(np.uint8) if isinstance(cmap, str) \
        else (cmap(np.clip((a - vmin) / (vmax - vmin), 0, 1))[..., :3] * 255).astype(np.uint8)
    c[~valid] = BG
    return np.array(Image.fromarray(c).resize(size, Image.NEAREST))


def compose(tiles, name):
    h = max(t.shape[0] for t in tiles)
    canvas = np.zeros((h, W, 3), np.uint8)
    canvas[:] = BG
    x = 0
    for t in tiles:
        canvas[:t.shape[0], x:x + t.shape[1]] = t
        x += t.shape[1] + GAP
    assert x - GAP <= W
    return canvas


def save(tiles, names, base):
    canvas = compose(tiles, base)
    Image.fromarray(canvas).save(os.path.join(OUT, base + ".png"))
    for t, n in zip(tiles, names):
        Image.fromarray(t).save(os.path.join(OUT, f"{base}_{n}.png"))
    print(base, canvas.shape[1], canvas.shape[0], [f"{t.shape[1]}x{t.shape[0]}" for t in tiles])


def read_2d(path, t, Wi, Hi):
    out = []
    for r in csv.DictReader(open(path)):
        if int(r["time_ns"]) == t:
            sx, sy = Wi / float(r["img_width"]), Hi / float(r["img_height"])
            out.append((float(r["x1"]) * sx, float(r["y1"]) * sy, float(r["x2"]) * sx, float(r["y2"]) * sy))
    return out


info = {}

# depth colouring = the synthetic formula (synthetic/make_assets.py): turbo over 0.5-4.5 m; error = |pred - LiDAR| magma over 0-15 cm
DLO, DHI = 0.5, 4.5
# 1. data sample
F = load(*GOOD, tile_w(3))
lid, _ = lidar_pred(F, None)
vmax = float(np.percentile(lid[lid > 0], 98))
save([F["img"], colorize(lid, "turbo", DLO, DHI, lid > 0, F["size"]), draw3d(F["img"], F, F["d"]["obbs"], WHITE, 2)],
     ["rgb", "lidar", "gt3d"], "data_sample")
info["data_sample"] = dict(seq=F["seq"], frame=GOOD[1], time_ns=F["t"], n_gt_boxes=len(F["d"]["obbs"]))

# 2. depth
dr = {}
for base, (seq, fr) in [("depth_real", GOOD), ("depth_real_bad", BAD)]:
    F = load(seq, fr, tile_w(3))
    lid, pr = lidar_pred(F, "da3nested")
    m = (lid > 0) & (pr > 0)
    err = np.where(m, (pr - lid) / np.maximum(lid, 1e-6), 0)
    vmax = float(np.percentile(lid[lid > 0], 98))
    save([colorize(lid, "turbo", DLO, DHI, lid > 0, F["size"]), colorize(pr, "turbo", DLO, DHI, m, F["size"]),
          colorize(np.abs(pr - lid), "magma", 0.0, 0.15, m, F["size"])], ["lidar", "da3nested", "error"], base)
    dr[base] = dict(seq=seq, frame=fr, time_ns=F["t"], median_abs_err_pct=round(float(np.median(np.abs(err[m])) * 100), 1),
                    scale=round(float(np.median(pr[m] / lid[m])), 3), depth_vmax_m=round(vmax, 2))
json.dump(dr, open(os.path.join(OUT, "depth_real.json"), "w"), indent=2)

# 3. 2D detections
seq, fr = DET
F = load(seq, fr, tile_w(3))
Wi, Hi = F["full"]
ow = read_2d(os.path.join(RES, "owl_rgbd", seq, "owl_2dbbs.csv"), F["t"], Wi, Hi)
yo = read_2d(os.path.join(ROOT, "results", "det2d", "yoloe", seq, "owl_2dbbs.csv"), F["t"], Wi, Hi)
gt = F["d"]["bb2d0"]
ok = ~torch.isnan(gt).any(1) & (gt[:, 0] >= 0)
gtb = [(float(b[0]), float(b[2]), float(b[1]), float(b[3])) for b in gt[ok]]
s = F["s"]
save([draw2d(F["img"], ow, BLUE, s), draw2d(F["img"], yo, GOLD, s), draw2d(F["img"], gtb, WHITE, s)], ["owlv2", "yoloe", "true2d"], "det2d_real")
json.dump(dict(seq=seq, frame=fr, time_ns=F["t"], owlv2=len(ow), yoloe=len(yo), true2d=len(gtb)), open(os.path.join(OUT, "det2d_real.json"), "w"), indent=2)

# 4. best
seq, fr = BEST
F = load(seq, fr, tile_w(3))
cfgs = [("owl_rgbd", TEAL, "lidar"), ("owl_da3nested_yoloe", GOLD, "ours"), ("owl_rgb", RED, "nodepth")]
tiles, counts = [], {}
for cfg, col, n in cfgs:
    o = read_obb_csv(os.path.join(RES, cfg, seq, "boxer_3dbbs.csv")).get(F["t"])
    counts[cfg] = 0 if o is None else len(o)
    t = draw3d(F["img"], F, F["d"]["obbs"], WHITE, 1, alpha=0.4)
    tiles.append(draw3d(t, F, o, col, 2) if o is not None else t)
save(tiles, [c[2] for c in cfgs], "best_real")
json.dump(dict(seq=seq, frame=fr, time_ns=F["t"], configs={c[2]: c[0] for c in cfgs}, n_pred_boxes=counts,
               n_gt_boxes=len(F["d"]["obbs"]), pred_csv="boxer_3dbbs.csv"), open(os.path.join(OUT, "best_real.json"), "w"), indent=2)
json.dump(info, open(os.path.join(OUT, "data_sample.json"), "w"), indent=2)
