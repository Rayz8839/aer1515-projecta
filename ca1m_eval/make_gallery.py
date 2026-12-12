#!/usr/bin/env python3
"""Gallery of CA-1M scenes: our camera + IMU boxes (YOLOE + DA3-Nested + poses) next to the true boxes.

Frames were picked from results/report/final/object_stats.csv: at least 10 objects, at least 3 small
and 2 large, and our pipeline within 5 points of LiDAR (see the report's Sec. IV-F).

    .venv/bin/python ca1m_eval/make_gallery.py   ->  results/report/final/fig_gallery.png|pdf
"""

import csv
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "boxer"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loaders.ca_loader import CALoader  # noqa: E402
from utils.file_io import read_obb_csv  # noqa: E402
from utils.image import draw_bb3s  # noqa: E402
from make_fig6 import rgb255  # noqa: E402

SCENES = [  # seq, time_ns, label
    ("ca1m-val-47115543", 15635809534500, "Living room"),
    ("ca1m-val-45261615", 55013373128708, "Bedroom"),
    ("ca1m-val-45261143", 4611293484208, "Hallway"),
    ("ca1m-val-42897521", 273993081140708, "Kitchen"),
]
OURS, NODEPTH = "owl_da3nested_yoloe", "owl_rgb_yoloe"
RES = os.path.join(ROOT, "results", "ca1m")
OUT = os.path.join(ROOT, "results", "report", "final", "fig_gallery")


def boxed(seq, t):
    """Objects in this frame boxed at 3D IoU >= 0.25 by ours and by no depth, and the object count."""
    n = ours = nod = 0
    for r in csv.DictReader(open(os.path.join(ROOT, "results", "report", "final", "object_stats.csv"))):
        if r["seq"] == seq and int(r["time_ns"]) == t:
            n += 1
            ours += float(r[f"iou_{OURS}"]) >= 0.25
            nod += float(r[f"iou_{NODEPTH}"]) >= 0.25
    return ours, nod, n


def main():
    fig, axes = plt.subplots(2, len(SCENES), figsize=(7.16, 4.3))
    for k, (seq, t, label) in enumerate(SCENES):
        loader = CALoader(seq, start_frame=1, skip_frames=1, max_frames=99999, resize=None)
        d = loader.load(loader.image_tags.index(str(t)))
        img = (d["img0"][0].permute(1, 2, 0).numpy() * 255).astype(np.uint8)
        cam, T_wr = d["cam0"], d["T_world_rig0"]
        ours = read_obb_csv(os.path.join(RES, OURS, seq, "boxer_3dbbs.csv")).get(t)
        n_ours, n_nod, n = boxed(seq, t)
        for row, (obbs, col, title) in enumerate([
                (ours, "#6250d6", f"{label}\nours {n_ours}/{n}, no depth {n_nod}/{n}"),
                (d["obbs"], "#1baf7a", "True 3D boxes")]):
            viz = np.ascontiguousarray(img.copy())
            draw_bb3s(viz, T_wr, cam, obbs, draw_label=False, colors=[rgb255(col)] * len(obbs),
                      thickness=3, text_sz=0.9)
            ax = axes[row, k]
            ax.imshow(viz)
            ax.set_title(title, fontsize=8, loc="left")
            ax.axis("off")
    fig.tight_layout(pad=0.3, w_pad=0.4, h_pad=0.5)
    for ext in ("png", "pdf"):
        fig.savefig(f"{OUT}.{ext}", dpi=300, bbox_inches="tight")
    print("wrote", OUT + ".png")


if __name__ == "__main__":
    main()
