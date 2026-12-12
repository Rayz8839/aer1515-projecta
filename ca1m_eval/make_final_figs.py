#!/usr/bin/env python3
"""All charts for the final report and video, read from the saved metrics (no numbers typed in).

    .venv/bin/python ca1m_eval/make_final_figs.py      ->  results/report/final/*.png|pdf

Needs: results/ca1m/*/metrics.json, results/depth/*/depth_errors.json, results/det2d/*/summary.json,
results/ca1m/*/refine_*.txt (run_refine_all.sh) and results/report/final/object_stats.csv (analyze_frames.py).
The image figures (example frames, 2D boxes, room map) are made by make_fig6.py and make_example_figs.py.
"""

import csv
import json
import os
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results", "ca1m")
OUT = os.path.join(ROOT, "results", "report", "final")
os.makedirs(OUT, exist_ok=True)

INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
C = dict(lidar="#2a78d6", gt2d="#1baf7a", ours="#6250d6", none="#eb6834", extra="#eda100", grey="#9a9994")
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 7, "axes.edgecolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "axes.labelcolor": INK, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
    "legend.frameon": False, "savefig.dpi": 300,
})


def M(cfg, part="per_frame"):
    return json.load(open(os.path.join(RES, cfg, "metrics.json")))[part]


def mAP(cfg, part="per_frame", size="all"):
    return M(cfg, part)[size]["mAP"]


def save(fig, name):
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), bbox_inches="tight")
    plt.close(fig)
    print("wrote", os.path.join(OUT, name + ".png"))


def label_bars(ax, bars, fmt="{:.3f}", dy=0.004, size=6):
    for b in bars:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + dy, fmt.format(b.get_height()),
                ha="center", va="bottom", fontsize=size, color=INK)


# --------------------------------------------------------------------------- 1. the two gaps
def fig_gaps():
    rows = [("True 2D boxes + LiDAR", mAP("gt2d_rgbd"), C["gt2d"]),
            ("OWLv2 + LiDAR (paper setup)", mAP("owl_rgbd"), C["lidar"]),
            ("Ours: YOLOE + DA3-Nested + poses\n(camera + IMU only)", mAP("owl_da3nested_yoloe"), C["ours"]),
            ("OWLv2, no depth", mAP("owl_rgb"), C["none"])]
    fig, ax = plt.subplots(figsize=(3.6, 1.9))
    y = np.arange(len(rows))[::-1]
    for yi, (lab, v, col) in zip(y, rows):
        ax.barh(yi, v, 0.62, color=col)
        ax.text(v + 0.006, yi, f"{v:.3f}", va="center", fontsize=6.5)
    ax.set_yticks(y, [r[0] for r in rows], fontsize=6.5)
    ax.set_xlabel("mAP, per frame (IoU 0.05–0.5)")
    ax.set_xlim(0, 0.56)
    ax.grid(axis="y", visible=False)
    save(fig, "fig_gaps")


# --------------------------------------------------------------------------- 1b. reproduction
PAPER = {"owl_rgbd": 0.204, "owl_rgb": 0.081, "gt2d_rgbd": 0.412, "gt2d_rgb": 0.126}   # Boxer paper, CA-1M per frame


def fig_reproduction():
    rows = [("OWLv2\n+ LiDAR", "owl_rgbd"), ("OWLv2,\nno depth", "owl_rgb"),
            ("true 2D\n+ LiDAR", "gt2d_rgbd"), ("true 2D,\nno depth", "gt2d_rgb")]
    fig, ax = plt.subplots(figsize=(3.6, 1.8))
    x = np.arange(len(rows))
    b1 = ax.bar(x - 0.19, [PAPER[k] for _, k in rows], 0.36, color=C["grey"], label="Boxer paper")
    b2 = ax.bar(x + 0.19, [mAP(k) for _, k in rows], 0.36, color=C["lidar"], label="our reproduction")
    label_bars(ax, b1, size=5.5)
    label_bars(ax, b2, size=5.5)
    ax.set_xticks(x, [r[0] for r in rows], fontsize=6)
    ax.set_ylabel("mAP, per frame")
    ax.set_ylim(0, 0.52)
    ax.grid(axis="x", visible=False)
    ax.legend(fontsize=6, loc="upper left")
    save(fig, "fig_reproduction")


# --------------------------------------------------------------------------- 2. depth models
DEPTH = [  # config, depth folder, label, parameters (millions), inputs, label offset (points)
    ("owl_moge2s", "moge2s", "MoGe-2 ViT-S", 35, "1 image", (6, -20)),
    ("owl_da3small", "da3small", "DA3-Small + poses", 80, "16 frames + poses", (6, -12)),
    ("owl_da3metric", "da3metric", "DA3-Metric-L", 350, "1 image", (6, -12)),
    ("owl_moge3g", "moge3g", "MoGe-3 ViT-G", 1250, "1 image", (6, -4)),
    ("owl_da3nested", "da3nested", "DA3-Nested-G + poses", 1400, "16 frames + poses", (6, -4)),
]


def depth_err(folder):
    return json.load(open(os.path.join(ROOT, "results", "depth", folder, "depth_errors.json")))["ALL"]["abs_rel"]


def fig_depth_models():
    lo, hi = mAP("owl_rgb"), mAP("owl_rgbd")
    fig, ax = plt.subplots(figsize=(3.6, 2.2))
    ax.axhline(hi, color=C["lidar"], lw=1.2, ls="--")
    ax.text(30, hi + 0.004, f"LiDAR {hi:.3f}", color=INK, fontsize=6)
    ax.axhline(lo, color=C["none"], lw=1.2, ls="--")
    ax.text(30, lo + 0.004, f"no depth {lo:.3f}", color=INK, fontsize=6)
    for cfg, folder, lab, p, inp, off in DEPTH:
        v = mAP(cfg)
        mv = "s" if "poses" in inp else "o"
        ax.plot(p, v, mv, ms=6, color=C["ours"], mec="white", mew=1.2)
        gap = (v - lo) / (hi - lo)
        ax.annotate(f"{lab}\ndepth error {depth_err(folder):.1%}, closes {gap:+.0%}", (p, v), textcoords="offset points",
                    xytext=off, fontsize=5.3, color=INK)
    ax.set_xscale("log")
    ax.set_xlim(25, 6000)
    ax.set_ylim(0.03, 0.24)
    ax.set_xlabel("depth model size (million parameters, log scale)")
    ax.set_ylabel("mAP, per frame (OWLv2 boxes)")
    ax.plot([], [], "o", color=C["ours"], label="single image")
    ax.plot([], [], "s", color=C["ours"], label="multi-view + poses")
    ax.legend(fontsize=5.5, loc="center left", bbox_to_anchor=(0.0, 0.65))
    save(fig, "fig_depth_models")


# --------------------------------------------------------------------------- 3. 2D detectors
DETS = [("owlv2b", "OWLv2-B\n(Boxer's)"), ("owlv2l", "OWLv2-L"), ("yoloworld", "YOLO-World\nv2-X"),
        ("yoloe", "YOLOE-11L")]


def fig_detectors():
    fig, ax = plt.subplots(figsize=(3.6, 2.0))
    x = np.arange(len(DETS))
    w = 0.36
    for j, (cfg, lab, col) in enumerate([("owl_rgbd", "LiDAR depth", C["lidar"]),
                                         ("owl_da3nested", "DA3-Nested + poses", C["ours"])]):
        v = [mAP(f"{cfg}_{d}") for d, _ in DETS]
        b = ax.bar(x + (j - 0.5) * (w + 0.02), v, w, color=col, label=lab)
        label_bars(ax, b, size=5.2)
    ax.axhline(mAP("gt2d_rgbd"), color=C["gt2d"], ls="--", lw=1.2)
    ax.text(len(DETS) - 0.5, mAP("gt2d_rgbd") - 0.03, f"true 2D boxes + LiDAR {mAP('gt2d_rgbd'):.3f}",
            ha="right", fontsize=6)
    fps = [json.load(open(os.path.join(ROOT, "results", "det2d", d, "summary.json")))["detector_fps"] for d, _ in DETS]
    ax.set_xticks(x, [f"{lab}\n{f:.0f} fps" for (_, lab), f in zip(DETS, fps)], fontsize=5.6)
    ax.set_ylabel("mAP, per frame")
    ax.set_ylim(0, 0.5)
    ax.grid(axis="x", visible=False)
    ax.legend(fontsize=5.8, loc="upper left", ncol=2)
    save(fig, "fig_detectors")


def fig_size_filter():
    """Boxer's 2D size filter on vs off, every detector, camera + IMU depth (DA3-Nested + poses)."""
    fig, axs = plt.subplots(1, 2, figsize=(5.4, 2.0), sharey=True)
    x = np.arange(len(DETS))
    short = ["OWLv2-B", "OWLv2-L", "YOLO-World", "YOLOE"]
    for ax, (kind, title) in zip(axs, [("per_frame", "per frame"), ("per_scene", "per scene (room map)")]):
        for j, (suf, lab, col) in enumerate([("", "size filter on (Boxer default)", C["ours"]),
                                             ("_nosize", "size filter off", C["extra"])]):
            v = [mAP(f"owl_da3nested_{d}{suf}", kind) for d, _ in DETS]
            b = ax.bar(x + (j - 0.5) * 0.4, v, 0.38, color=col, label=lab)
            label_bars(ax, b, fmt="{:.3f}", dy=0.003, size=4.4)
        ax.set_xticks(x, short, fontsize=5.5)
        ax.set_title(title, fontsize=6.3, loc="left")
        ax.grid(axis="x", visible=False)
    axs[0].set_ylabel("mAP, DA3-Nested + poses")
    axs[0].set_ylim(0, 0.26)
    axs[0].legend(fontsize=5, loc="upper left", ncol=1)
    fig.tight_layout(w_pad=0.8)
    save(fig, "fig_size_filter")


# --------------------------------------------------------------------------- 4. confidence threshold
def fig_threshold():
    groups = [("no depth", "owl_rgb"), ("DA3-Nested + poses", "owl_da3nested"), ("LiDAR", "owl_rgbd")]
    fig, axs = plt.subplots(1, 2, figsize=(3.6, 1.9))
    for ax, (what, key, ylab) in zip(axs, [("mAP", lambda c: mAP(c), "mAP, per frame"),
                                           ("recall", lambda c: M(c)["all"]["recall"]["0.25"], "objects found (IoU 0.25)")]):
        x = np.arange(len(groups))
        for j, (suf, lab, alpha) in enumerate([("", "OWLv2 cutoff 0.25 (default)", 0.45), ("_t0.1", "cutoff 0.1", 1.0)]):
            v = [key(c + suf) for _, c in groups]
            cols = [C["none"], C["ours"], C["lidar"]]
            b = ax.bar(x + (j - 0.5) * 0.38, v, 0.36, color=cols, alpha=alpha)
            ax.bar([0], [0], color=C["grey"], alpha=alpha, label=lab)
            label_bars(ax, b, fmt="{:.2f}", dy=0.003, size=4.3)
        ax.set_xticks(x, ["no\ndepth", "DA3-Nested\n+ poses", "LiDAR"], fontsize=5.5)
        ax.set_ylabel(ylab, fontsize=6)
        ax.set_ylim(0, ax.get_ylim()[1] * 1.25)
        ax.grid(axis="x", visible=False)
    axs[0].legend(fontsize=5, loc="upper left")
    fig.tight_layout(w_pad=1.0)
    save(fig, "fig_threshold")


# --------------------------------------------------------------------------- 5. AP vs IoU + object size
def fig_results():
    setups = [("gt2d_rgbd", "true 2D + LiDAR", C["gt2d"], "--"), ("owl_rgbd", "OWLv2 + LiDAR", C["lidar"], "-"),
              ("owl_da3nested_yoloe", "ours: YOLOE + DA3-Nested", C["ours"], "-"),
              ("owl_da3metric", "OWLv2 + DA3-Metric (1 image)", C["extra"], ":"),
              ("owl_rgb", "OWLv2, no depth", C["none"], "-")]
    fig, (a, b) = plt.subplots(1, 2, figsize=(3.6, 1.8), gridspec_kw={"width_ratios": [1.15, 1]})
    for k, lab, col, ls in setups:
        ap = M(k)["all"]["AP"]
        t = sorted(float(x) for x in ap)
        a.plot(t, [ap[str(x)] for x in t], color=col, ls=ls, lw=1.3, marker="o", ms=2, label=lab)
    a.axvline(0.25, color=C["grey"], lw=0.8)
    a.set_xlabel("3D IoU threshold")
    a.set_ylabel("AP (per frame)")
    a.set_ylim(0, 1.0)
    a.set_title("(a)", fontsize=7, loc="left")
    a.legend(fontsize=4.8, loc="upper right", handlelength=1.8, labelspacing=0.25)
    sizes = ["small", "medium", "large"]
    bars = [("owl_rgb", "no depth", C["none"]), ("owl_da3nested_yoloe", "ours", C["ours"]), ("owl_rgbd", "LiDAR", C["lidar"])]
    w = 0.27
    for j, (k, lab, col) in enumerate(bars):
        bb = b.bar([i + (j - 1) * (w + 0.015) for i in range(3)], [mAP(k, size=s) for s in sizes], w, color=col, label=lab)
    b.set_ylim(0, 0.46)
    b.set_xticks(range(3), ["small\n<0.01 m³", "medium", "large\n>0.1 m³"], fontsize=6)
    b.set_ylabel("mAP (per frame)")
    b.grid(axis="x", visible=False)
    b.set_title("(b)", fontsize=7, loc="left")
    b.legend(fontsize=5.3, loc="upper left", handlelength=1.0)
    fig.tight_layout(pad=0.3, w_pad=0.8)
    save(fig, "fig_results")


# --------------------------------------------------------------------------- 6. why 3D IoU is harsh
def fig_iou_harsh():
    e = np.linspace(0, 0.6, 200)
    fig, ax = plt.subplots(figsize=(3.0, 1.9))
    for d, col, lab in [(1, C["gt2d"], "1D (a line)"), (2, C["lidar"], "2D (an image box)"), (3, C["none"], "3D (a box in space)")]:
        q = (1 - e) ** d
        ax.plot(e * 100, q / (2 - q), color=col, lw=1.6, label=lab)
    for thr in (0.25, 0.5):
        ax.axhline(thr, color=C["grey"], lw=0.8, ls="--")
        ax.text(60, thr + 0.015, f"IoU {thr}", ha="right", fontsize=6)
    ax.set_xlabel("shift of the box on every axis (% of its size)")
    ax.set_ylabel("IoU with the true box")
    ax.set_xlim(0, 60)
    ax.set_ylim(0, 1.02)
    ax.legend(fontsize=6)
    save(fig, "fig_iou_harsh")


# --------------------------------------------------------------------------- 7. closer is better
def fig_distance():
    path = os.path.join(OUT, "object_stats.csv")
    rows = list(csv.DictReader(open(path)))
    dist = np.array([float(r["distance_m"]) for r in rows])
    vol = np.array([float(r["volume_m3"]) for r in rows])
    edges = [0, 1, 1.5, 2, 2.5, 3, 4, 8]
    mids = [f"{a:g}–{b:g}" for a, b in zip(edges[:-1], edges[1:])]
    setups = [("gt2d_rgbd", "true 2D + LiDAR", C["gt2d"], "--"), ("owl_rgbd", "OWLv2 + LiDAR", C["lidar"], "-"),
              ("owl_da3nested_yoloe", "ours", C["ours"], "-"), ("owl_rgb", "OWLv2, no depth", C["none"], "-")]
    fig, axs = plt.subplots(1, 2, figsize=(3.6, 1.8), sharey=True)
    for ax, (title, sel) in zip(axs, [("all objects", np.ones(len(rows), bool)), ("small objects (<0.01 m³)", vol < 0.01)]):
        for cfg, lab, col, ls in setups:
            iou = np.array([float(r[f"iou_{cfg}"]) for r in rows])
            y = [np.mean(iou[sel & (dist >= a) & (dist < b)] >= 0.25) for a, b in zip(edges[:-1], edges[1:])]
            ax.plot(range(len(mids)), y, color=col, ls=ls, lw=1.3, marker="o", ms=2.5, label=lab)
        ax.set_xticks(range(len(mids)), mids, fontsize=5, rotation=35)
        ax.set_xlabel("camera-to-object distance (m)", fontsize=6)
        ax.set_title(title, fontsize=6.5, loc="left")
    axs[0].set_ylabel("share of objects boxed\n(3D IoU ≥ 0.25 in that frame)", fontsize=6)
    h, lab = axs[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=4, fontsize=5.3, bbox_to_anchor=(0.5, -0.02), handlelength=1.6)
    fig.tight_layout(w_pad=0.6, rect=(0, 0.08, 1, 1))
    save(fig, "fig_distance")


# --------------------------------------------------------------------------- 7c. every video
def fig_per_video():
    """Share of objects boxed (IoU >= 0.25, per frame) in each of the 10 videos, same YOLOE boxes on every bar."""
    from collections import defaultdict
    setups = [("owl_rgb_yoloe", "no depth", C["none"]), ("owl_da3nested_yoloe", "ours: DA3-Nested + poses", C["ours"]),
              ("owl_rgbd_yoloe", "LiDAR", C["lidar"])]
    hit = defaultdict(lambda: defaultdict(list))
    for r in csv.DictReader(open(os.path.join(OUT, "object_stats.csv"))):
        for cfg, _, _ in setups:
            hit[r["seq"]][cfg].append(float(r[f"iou_{cfg}"]) >= 0.25)
    seqs = sorted(hit, key=lambda s: np.mean(hit[s]["owl_rgbd_yoloe"]))
    fig, ax = plt.subplots(figsize=(3.6, 1.8))
    x = np.arange(len(seqs))
    for j, (cfg, lab, col) in enumerate(setups):
        ax.bar(x + (j - 1) * 0.27, [np.mean(hit[s][cfg]) for s in seqs], 0.26, color=col, label=lab)
    ax.set_xticks(x, [s.split("-")[-1][-4:] for s in seqs], fontsize=5.5)
    ax.set_xlabel("CA-1M validation video (last digits of its id)", fontsize=6)
    ax.set_ylabel("share of objects boxed\n(3D IoU ≥ 0.25 in that frame)", fontsize=6)
    ax.set_ylim(0, 0.75)
    ax.grid(axis="x", visible=False)
    ax.legend(fontsize=5.3, loc="upper left", ncol=3)
    save(fig, "fig_per_video")


# --------------------------------------------------------------------------- 7b. multi-view depth needs motion
def fig_depth_motion():
    """DA3-Nested depth error per 16-frame chunk vs how far the camera moved within the chunk."""
    import glob
    from collections import defaultdict
    err = defaultdict(dict)
    for r in csv.DictReader(open(os.path.join(OUT, "object_stats.csv"))):
        err[r["seq"]][int(r["time_ns"])] = float(r["da3nested_absrel"])
    rows = []
    for seq, e in err.items():
        d = os.path.dirname(os.path.dirname(glob.glob(os.path.join(ROOT, "boxer", "sample_data", seq, "**", "world.gt", "instances.json"),
                                                      recursive=True)[0]))
        tags = sorted(os.path.basename(x).split(".")[0] for x in glob.glob(os.path.join(d, "*.wide")))
        P = np.array([np.array(json.load(open(os.path.join(d, t + ".gt", "RT.json"))))[:3, 3] for t in tags])
        for i in range(0, len(tags), 16):                       # the same 16-frame chunks da3_depth.py used
            v = [e[int(t)] for t in tags[i:i + 16] if int(t) in e]
            if v:
                rows.append((np.linalg.norm(P[i:i + 16].max(0) - P[i:i + 16].min(0)), np.mean(v), len(v)))
    r = np.array(rows)
    bins = [(0, 0.1, "<10 cm"), (0.1, 0.2, "10–20 cm"), (0.2, 0.4, "20–40 cm"), (0.4, 99, ">40 cm")]
    fig, ax = plt.subplots(figsize=(3.0, 1.7))
    vals, ns = [], []
    for lo, hi, _ in bins:
        m = (r[:, 0] >= lo) & (r[:, 0] < hi)
        vals.append(np.average(r[m, 1], weights=r[m, 2]))
        ns.append(int(m.sum()))
    b = ax.bar(range(4), vals, 0.6, color=C["ours"])
    label_bars(ax, b, fmt="{:.1%}", dy=0.002, size=6)
    ax.set_xticks(range(4), [f"{lab}\n({n} chunks)" for (_, _, lab), n in zip(bins, ns)], fontsize=5.8)
    ax.set_xlabel("camera movement within the 16-frame chunk", fontsize=6.5)
    ax.set_ylabel("DA3-Nested depth error\n(mean relative, vs LiDAR)", fontsize=6.3)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:.0%}"))
    ax.grid(axis="x", visible=False)
    save(fig, "fig_depth_motion")


# --------------------------------------------------------------------------- 8. refinement
def per_scene_txt(cfg, name):
    for line in open(os.path.join(RES, cfg, f"refine_{name}.txt")):
        if line.startswith("per_scene") and re.search(r"\d", line):
            return float(line.split()[1])
    raise ValueError(cfg + name)


def fig_refine():
    variants = [("avg", "Boxer\naveraging"), ("refined", "refinement\n2D + points"),
                ("refined_2d", "refinement\n2D only"), ("refined_p10", "refinement\n+ prior 10")]
    fig, ax = plt.subplots(figsize=(3.6, 1.9))
    x = np.arange(len(variants))
    for j, (cfg, lab, col) in enumerate([("owl_rgbd", "OWLv2 + LiDAR", C["lidar"]),
                                         ("owl_da3nested_yoloe", "ours: YOLOE + DA3-Nested", C["ours"])]):
        v, xs = [], []
        for i, (n, _) in enumerate(variants):
            try:
                v.append(mAP(cfg, "per_scene") if n == "avg" else per_scene_txt(cfg, n))
                xs.append(i + (j - 0.5) * 0.38)
            except (FileNotFoundError, ValueError):
                pass
        b = ax.bar(xs, v, 0.36, color=col, label=lab)
        label_bars(ax, b, size=5)
    ax.set_xticks(x, [v[1] for v in variants], fontsize=5.5)
    ax.set_ylabel("mAP, per scene (room map)")
    ax.set_ylim(0, 0.34)
    ax.grid(axis="x", visible=False)
    ax.legend(fontsize=5.5, loc="upper right")
    save(fig, "fig_refine")


if __name__ == "__main__":
    fig_gaps()
    fig_reproduction()
    fig_depth_models()
    fig_detectors()
    fig_size_filter()
    fig_threshold()
    fig_results()
    fig_iou_harsh()
    fig_refine()
    if os.path.exists(os.path.join(OUT, "object_stats.csv")):
        fig_distance()
        fig_depth_motion()
        fig_per_video()
