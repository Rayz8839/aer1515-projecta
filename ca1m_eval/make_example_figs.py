#!/usr/bin/env python3
"""Example-image figures for the report and video (the AP charts are in make_final_figs.py).

  boxes2d   One frame, three sets of 2D boxes: OWLv2 (Boxer default, cutoff 0.25), YOLOE (ours),
            and the true 2D boxes, which are the true 3D boxes projected into the image (drawn too).
  roommap   One whole room from above: fused room boxes of LiDAR / ours / no depth vs the true boxes.

    .venv/bin/python ca1m_eval/make_example_figs.py boxes2d --seq ca1m-val-45261179 --frame 120
    .venv/bin/python ca1m_eval/make_example_figs.py roommap --seq ca1m-val-42897552
"""

import argparse
import csv
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
from matplotlib.patches import Polygon, Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "boxer"))
from loaders.ca_loader import CALoader  # noqa: E402
from make_fig6 import footprints, rgb255  # noqa: E402
from utils.file_io import read_obb_csv  # noqa: E402
from utils.image import draw_bb3s  # noqa: E402

import eval_map as E  # noqa: E402

RES = os.path.join(ROOT, "results", "ca1m")
OUT = os.path.join(ROOT, "results", "report", "final")
C = dict(lidar="#2a78d6", gt2d="#1baf7a", ours="#6250d6", none="#eb6834", grey="#9a9994")


def read_2d(path, t, W, H):
    """2D boxes of frame t from a Boxer-format CSV (960x960 detector frame) -> image pixels."""
    out = []
    for r in csv.DictReader(open(path)):
        if int(r["time_ns"]) == t:
            sx, sy = W / float(r["img_width"]), H / float(r["img_height"])
            out.append((float(r["x1"]) * sx, float(r["y1"]) * sy, float(r["x2"]) * sx, float(r["y2"]) * sy))
    return out


def boxes2d(args):
    loader = CALoader(args.seq, start_frame=1, skip_frames=1, max_frames=99999, resize=None)
    d = loader.load(args.frame)
    img = (d["img0"][0].permute(1, 2, 0).numpy() * 255).astype(np.uint8)
    H, W = img.shape[:2]
    t = int(d["time_ns0"])
    sets = [("OWLv2 (Boxer default, cutoff 0.25)", read_2d(os.path.join(RES, "owl_rgbd", args.seq, "owl_2dbbs.csv"), t, W, H), C["lidar"]),
            ("YOLOE-11L (ours)",
             read_2d(os.path.join(ROOT, "results", "det2d", "yoloe", args.seq, "owl_2dbbs.csv"), t, W, H), C["ours"])]
    gt = d["bb2d0"]
    ok = ~torch.isnan(gt).any(1) & (gt[:, 0] >= 0)
    gtb = [(float(b[0]), float(b[2]), float(b[1]), float(b[3])) for b in gt[ok]]      # [xmin,xmax,ymin,ymax] -> xyxy
    fig, axs = plt.subplots(1, 3, figsize=(7.16, 1.95))
    for ax, (title, bx, col) in zip(axs, sets):
        ax.imshow(img)
        for x1, y1, x2, y2 in bx:
            ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, fill=False, ec=col, lw=1.0))
        ax.set_title(f"{title}\n{len(bx)} boxes", fontsize=6, loc="left")
    viz = np.ascontiguousarray(img.copy())
    obbs = d["obbs"][ok]
    draw_bb3s(viz, d["T_world_rig0"], d["cam0"], obbs, draw_label=False, colors=[rgb255(C["gt2d"])] * len(obbs), thickness=1)
    axs[2].imshow(viz)
    for x1, y1, x2, y2 in gtb:
        axs[2].add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, fill=False, ec="white", lw=0.9, ls="--"))
    axs[2].set_title(f"True boxes: 3D box (green) -> 2D box (dashed)\n{len(gtb)} boxes", fontsize=6, loc="left")
    for ax in axs:
        ax.axis("off")
    fig.tight_layout(pad=0.2, w_pad=0.3)
    save(fig, args.out or "fig_boxes2d")


def roommap(args):
    gt, frames = E.load_gt(E.os.path.join(ROOT, "boxer", "sample_data"), args.seq, 1, 1, 99999)
    seen = torch.unique(torch.cat(list(frames.values())))
    g = gt[seen]
    panels = [("owl_rgbd", "OWLv2 + LiDAR", C["lidar"]), ("owl_da3nested_yoloe", "Ours (camera + IMU)", C["ours"]),
              ("owl_rgb", "OWLv2, no depth", C["none"]), ("gt", "True boxes", C["gt2d"])]
    gfp = footprints(g)
    pts = np.concatenate(gfp)
    lo, hi = pts.min(0) - 0.4, pts.max(0) + 0.4
    fig, axs = plt.subplots(1, 4, figsize=(7.16, 2.3), sharex=True, sharey=True)
    for ax, (cfg, title, col) in zip(axs, panels):
        for fp in gfp:
            ax.add_patch(Polygon(fp, closed=True, fill=False, ec=C["grey"] if cfg != "gt" else col,
                                 lw=0.6 if cfg != "gt" else 1.0, ls="--" if cfg != "gt" else "-"))
        n = len(g)
        if cfg != "gt":
            p = torch.cat(list(read_obb_csv(os.path.join(RES, cfg, args.seq, "boxer_3dbbs_fused_nms.csv")).values()))
            n = len(p)
            for fp in footprints(p):
                ax.add_patch(Polygon(fp, closed=True, fill=False, ec=col, lw=1.0))
        ax.set_title(f"{title} ({n} boxes)", fontsize=6.3, loc="left")
        ax.set_xlim(lo[0], hi[0])
        ax.set_ylim(lo[1], hi[1])
        ax.set_aspect("equal")
        ax.tick_params(labelsize=5.5)
        ax.grid(color="#e4e3df", lw=0.5)
    axs[0].set_ylabel("metres, seen from above", fontsize=6.3)
    fig.tight_layout(pad=0.3, w_pad=0.4)
    save(fig, args.out or "fig_roommap")


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), dpi=300, bbox_inches="tight")
    print("wrote", os.path.join(OUT, name + ".png"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["boxes2d", "roommap"])
    ap.add_argument("--seq", default="ca1m-val-42897552")
    ap.add_argument("--frame", type=int, default=125)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    {"boxes2d": boxes2d, "roommap": roommap}[a.what](a)
