"""Redraw fig_roommap and fig_distance in the presentation-video style (dark, Roboto).
Run: .venv/bin/python video/video_figs.py   Writes only to /mnt/c/AER1515_Video/assets/figs/."""
import csv
import glob
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import Polygon  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "ca1m_eval"))
sys.path.insert(0, os.path.join(ROOT, "boxer"))
from make_fig6 import footprints  # noqa: E402
from utils.file_io import read_obb_csv  # noqa: E402
import eval_map as E  # noqa: E402

OUTDIR = "/mnt/c/AER1515_Video/assets/figs"
RES = os.path.join(ROOT, "results", "ca1m")
STATS = os.path.join(ROOT, "results", "report", "final", "object_stats.csv")
SEQ = "ca1m-val-42897552"

BG, GRID, SPINE, TXT = "#111111", "#2A2A2A", "#696969", "#CFCFC5"
GT, GOLD, TEAL, RED, GREEN, STEEL, OTHER = "#F2F2F2", "#C9A646", "#3FB8AF", "#E05A4F", "#5DBB63", "#7FA3C7", "#B8B8AE"

for f in glob.glob("/usr/share/fonts/truetype/roboto/unhinted/RobotoTTF/*.ttf"):
    if hasattr(font_manager.fontManager, "addfont"):
        font_manager.fontManager.addfont(f)
    else:  # old matplotlib
        font_manager.fontManager.ttflist.append(font_manager.ttfFontProperty(font_manager.get_font(f)))
S_SMALL, S_MED, S_BIG = 11, 13, 15  # three text sizes
plt.rcParams.update({
    "font.family": "Roboto", "font.size": S_MED, "figure.facecolor": BG, "axes.facecolor": BG,
    "savefig.facecolor": BG, "axes.edgecolor": SPINE, "axes.labelcolor": TXT, "text.color": TXT,
    "xtick.color": TXT, "ytick.color": TXT, "xtick.labelsize": S_SMALL, "ytick.labelsize": S_SMALL,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False, "legend.labelcolor": TXT,
    "axes.titlesize": S_MED, "axes.labelsize": S_MED, "axes.titlecolor": TXT,
})


def style_axes(ax):
    for s in ("bottom", "left"):
        ax.spines[s].set_color(SPINE)
    ax.tick_params(colors=TXT, color=SPINE)


def save(fig, name, w, h):
    fig.set_size_inches(w, h)
    p = os.path.join(OUTDIR, name)
    fig.savefig(p, dpi=200)  # no tight bbox: keeps the aspect exact
    plt.close(fig)
    print("wrote", p)


def roommap():
    gt, frames = E.load_gt(os.path.join(ROOT, "boxer", "sample_data"), SEQ, 1, 1, 99999)
    seen = torch.unique(torch.cat(list(frames.values())))
    g = gt[seen]
    panels = [("owl_rgbd", "OWLv2 + LiDAR", TEAL), ("owl_da3nested_yoloe", "Ours (camera + IMU)", GOLD),
              ("owl_rgb", "OWLv2, no depth", RED), ("gt", "True boxes", GT)]
    gfp = footprints(g)
    pts = np.concatenate(gfp)
    lo, hi = pts.min(0) - 0.4, pts.max(0) + 0.4
    fig, axs = plt.subplots(1, 4, sharex=True, sharey=True)
    for ax, (cfg, title, col) in zip(axs, panels):
        style_axes(ax)
        for fp in gfp:
            if cfg == "gt":
                ax.add_patch(Polygon(fp, closed=True, fill=False, ec=GT, lw=2))
            else:
                ax.add_patch(Polygon(fp, closed=True, fill=False, ec=GT, alpha=0.45, lw=1.3, ls="--"))
        n = len(g)
        if cfg != "gt":
            p = torch.cat(list(read_obb_csv(os.path.join(RES, cfg, SEQ, "boxer_3dbbs_fused_nms.csv")).values()))
            n = len(p)
            for fp in footprints(p):
                ax.add_patch(Polygon(fp, closed=True, fill=False, ec=col, lw=2))
        ax.set_title(f"{title} ({n} boxes)", loc="left", fontsize=S_MED)
        ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1]); ax.set_aspect("equal")
    axs[0].set_ylabel("Seen from above (m)")
    fig.tight_layout(pad=0.5, w_pad=0.6)
    save(fig, "fig_roommap.png", 2011 / 100, 720 / 100)


def distance():
    rows = list(csv.DictReader(open(STATS)))
    dist = np.array([float(r["distance_m"]) for r in rows])
    vol = np.array([float(r["volume_m3"]) for r in rows])
    edges = [0, 1, 1.5, 2, 2.5, 3, 4, 8]
    mids = [f"{a:g}–{b:g}" for a, b in zip(edges[:-1], edges[1:])]
    setups = [("gt2d_rgbd", "True 2D + LiDAR", GREEN, "--"), ("owl_rgbd", "OWLv2 + LiDAR", TEAL, "-"),
              ("owl_da3nested_yoloe", "Ours", GOLD, "-"), ("owl_rgb", "OWLv2, no depth", RED, "-")]
    fig, axs = plt.subplots(1, 2, sharey=True)
    for ax, (title, sel) in zip(axs, [("All objects", np.ones(len(rows), bool)),
                                      ("Small objects (<0.01 m³)", vol < 0.01)]):
        style_axes(ax)
        for cfg, lab, col, ls in setups:
            iou = np.array([float(r[f"iou_{cfg}"]) for r in rows])
            y = [np.mean(iou[sel & (dist >= a) & (dist < b)] >= 0.25) for a, b in zip(edges[:-1], edges[1:])]
            ax.plot(range(len(mids)), y, color=col, ls=ls, lw=2.5, marker="o", ms=5, label=lab)
        ax.set_xticks(range(len(mids)), mids, rotation=35)
        ax.set_xlabel("Camera-to-object distance (m)")
        ax.set_title(title, loc="left")
    axs[0].set_ylabel("Share of objects boxed\n(3D IoU ≥ 0.25 in that frame)")
    axs[0].legend(fontsize=S_SMALL, loc="lower left", bbox_to_anchor=(0.0, 0.0))
    fig.tight_layout(w_pad=0.8)
    save(fig, "fig_distance.png", 1071 / 100, 533 / 100)


if __name__ == "__main__":
    os.makedirs(OUTDIR, exist_ok=True)
    roommap()
    distance()
