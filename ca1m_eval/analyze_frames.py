#!/usr/bin/env python3
"""Per-object table for the analysis figures: for every true object in every evaluated frame,
its size, its distance from the camera, and the best 3D IoU any predicted box of each setup gets
with it in that frame. Also the depth error of DA3-Nested in that frame.

    .venv/bin/python ca1m_eval/analyze_frames.py   ->  results/report/final/object_stats.csv

Used by make_final_figs.py (distance plot, choice of example frames). Takes ~5 min.
"""

import csv
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import eval_map as E  # noqa: E402
from loaders.base_loader import BaseLoader  # noqa: E402
from utils.file_io import read_obb_csv  # noqa: E402

RES = os.path.join(ROOT, "results", "ca1m")
OUT = os.path.join(ROOT, "results", "report", "final")
DATA = os.path.join(ROOT, "boxer", "sample_data")
CONFIGS = ["gt2d_rgbd", "owl_rgbd", "owl_rgb", "owl_da3nested", "owl_da3nested_yoloe", "owl_rgb_yoloe", "owl_rgbd_yoloe"]


def depth_abs_rel(data_dir, seq, tag, name="da3nested"):
    p = os.path.join(ROOT, "results", "depth", name, seq, tag + ".png")
    lid = np.array(Image.open(os.path.join(data_dir, tag + ".wide", "depth.png"))).astype(np.float32) / 1000
    if not os.path.exists(p):
        return np.nan
    d = np.array(Image.open(p).resize(lid.shape[::-1], Image.NEAREST)).astype(np.float32) / 1000
    m = (lid > 0) & (d > 0)
    return float(np.mean(np.abs(d[m] - lid[m]) / lid[m])) if m.any() else np.nan


def main():
    os.makedirs(OUT, exist_ok=True)
    cfgs = [c for c in CONFIGS if os.path.isdir(os.path.join(RES, c))]
    rows = []
    for seq in E.BOXER_SEQS:
        data_dir = E.find_data_dir(DATA, seq)
        gt, frames = E.load_gt(DATA, seq, 1, 1, 99999)
        preds = {c: read_obb_csv(os.path.join(RES, c, seq, "boxer_3dbbs.csv")) for c in cfgs}
        vol = E.volumes(gt)
        centers = gt.T_world_object.t.numpy()
        for t, gidx in frames.items():
            if len(gidx) == 0:
                continue
            g = gt[gidx]
            tag = str(t)
            RT = np.array(json.load(open(os.path.join(data_dir, tag + ".gt", "RT.json"))))
            dist = np.linalg.norm(centers[gidx.numpy()] - RT[:3, 3], axis=1)
            best = {}
            for c in cfgs:
                p = preds[c].get(t)
                if p is None or len(p) == 0:
                    best[c] = np.zeros(len(g))
                    continue
                p = BaseLoader.expand_obbs_min_dim(p.clone(), 0.05)
                best[c] = E.iou_matrix(p, g).numpy().max(0)
            dre = depth_abs_rel(data_dir, seq, tag)
            for j in range(len(g)):
                rows.append([seq, t, int(gidx[j]), f"{vol[int(gidx[j])]:.5f}", f"{dist[j]:.3f}", f"{dre:.4f}"]
                            + [f"{best[c][j]:.4f}" for c in cfgs])
        print(seq, len(rows), flush=True)
    path = os.path.join(OUT, "object_stats.csv")
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seq", "time_ns", "gt_idx", "volume_m3", "distance_m", "da3nested_absrel"] + [f"iou_{c}" for c in cfgs])
        w.writerows(rows)
    print("wrote", path)


if __name__ == "__main__":
    main()
