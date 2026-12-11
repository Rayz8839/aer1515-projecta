#!/usr/bin/env python3
"""Write every results table to results/report/tables.txt, read from the saved metric files.

    .venv/bin/python ca1m_eval/make_tables.py

Sources: results/ca1m/<config>/metrics.json (eval_map.py), results/depth/<name>/depth_errors.json,
results/det2d/<name>/summary.json, results/ca1m/<config>/refine_<name>.txt (run_refine_all.sh).
Table C (runtime) was timed once from the Boxer logs and is kept as fixed text.
"""

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results", "ca1m")
PAPER = {"owl_rgbd": (0.204, 0.204), "owl_rgb": (0.081, 0.081), "gt2d_rgbd": (0.412, 0.434), "gt2d_rgb": (0.126, 0.089)}
RUNTIME = """TABLE C. Runtime of Boxer on one RTX 5080 (16 GB), all frames, every sequence (OWLv2 + BoxerNet + fusion)

Sequence             frames   owl_rgbd    owl_rgb  gt2d_rgbd   gt2d_rgb
ca1m-val-42897521       565        43s         29s         29s         29s
ca1m-val-42897545       334        24s         17s         19s         17s
ca1m-val-42897552       153        12s          8s          9s          8s
ca1m-val-45261133      1431       109s         74s         75s         74s
ca1m-val-45261143       659        48s         33s         35s         33s
ca1m-val-45261179       279        23s         15s         15s         15s
ca1m-val-45261615       517        40s         27s         28s         27s
ca1m-val-45662921      1134       101s         58s         61s         59s
ca1m-val-45663113       386        30s         20s         21s         21s
ca1m-val-47115543       699        53s         36s         38s         37s
TOTAL                  6157       483s        317s        330s        320s
frames / second                  12.7        19.4        18.7        19.2
(owl_rgb reuses the OWLv2 detections from owl_rgbd, so it skips the detector.)
"""


def m(cfg, part="per_frame"):
    return json.load(open(os.path.join(RES, cfg, "metrics.json")))[part]


def row(cfg, part="per_frame"):
    r = m(cfg, part)
    return [r[s]["mAP"] for s in ("all", "small", "medium", "large")] + [r["all"]["AP"]["0.25"], r["all"]["recall"]["0.05"]]


def scene_txt(cfg, name):
    for line in open(os.path.join(RES, cfg, f"refine_{name}.txt")):
        if line.startswith("per_scene"):
            return float(line.split()[1])


def main():
    L = []
    w = L.append
    w("All numbers: class-agnostic 3D mAP on the 10 CA-1M validation videos (Boxer's), IoU 0.05-0.5.")
    w("per frame = boxes of each frame vs objects visible in it (main metric). per scene = fused room boxes vs all objects.")
    w("found = share of true objects that get any box with IoU >= 0.05 (per frame). gap closed = (x - none) / (LiDAR - none).\n")

    w("TABLE A. Reproduction of Boxer (paper = Boxer, ECCV 2026, Tables 2-3)\n")
    w(f"{'Configuration':28s}{'per-frame':>10s}{'paper':>8s}{'per-scene':>11s}{'paper':>8s}")
    for lab, c in [("OWLv2 boxes + LiDAR", "owl_rgbd"), ("OWLv2 boxes, no depth", "owl_rgb"),
                   ("True 2D boxes + LiDAR", "gt2d_rgbd"), ("True 2D boxes, no depth", "gt2d_rgb")]:
        w(f"{lab:28s}{m(c)['all']['mAP']:10.3f}{PAPER[c][0]:8.3f}{m(c, 'per_scene')['all']['mAP']:11.3f}{PAPER[c][1]:8.3f}")

    hdr = f"{'':40s}{'all':>7s}{'small':>7s}{'medium':>7s}{'large':>7s}{'AP@.25':>8s}{'found':>7s}"
    w("\nTABLE B. Per-frame mAP by object size (true volume: small < 0.01 m3 < medium < 0.1 m3 < large)\n")
    w(hdr)
    for lab, c in [("OWLv2 + LiDAR", "owl_rgbd"), ("OWLv2, no depth", "owl_rgb"), ("True 2D + LiDAR", "gt2d_rgbd"),
                   ("True 2D, no depth", "gt2d_rgb"), ("Ours: YOLOE + DA3-Nested + poses", "owl_da3nested_yoloe")]:
        v = row(c)
        w(f"{lab:40s}" + "".join(f"{x:7.3f}" for x in v[:4]) + f"{v[4]:8.3f}{v[5]:7.1%}")

    w("\n" + RUNTIME)

    lo, hi = m("owl_rgb")["all"]["mAP"], m("owl_rgbd")["all"]["mAP"]
    w("TABLE D. Depth source (OWLv2 boxes, cutoff 0.25). Depth error vs iPad LiDAR over all 6,167 frames.\n")
    w(f"{'Depth':34s}{'params':>7s}{'inputs':>20s}{'AbsRel':>8s}{'err m':>7s}{'mAP':>7s}{'small':>7s}{'scene':>7s}{'found':>7s}{'gap':>6s}")
    for lab, c, d, p, inp in [("none", "owl_rgb", None, "-", "-"),
                              ("MoGe-2 ViT-S", "owl_moge2s", "moge2s", "35M", "1 image"),
                              ("DA3-Small", "owl_da3small", "da3small", "80M", "16 frames + poses"),
                              ("DA3-Metric-Large", "owl_da3metric", "da3metric", "350M", "1 image"),
                              ("MoGe-3 ViT-G", "owl_moge3g", "moge3g", "1.25B", "1 image"),
                              ("DA3-Nested-Giant-Large-1.1", "owl_da3nested", "da3nested", "1.4B", "16 frames + poses"),
                              ("iPad LiDAR", "owl_rgbd", None, "-", "sensor")]:
        e = json.load(open(os.path.join(ROOT, "results", "depth", d, "depth_errors.json")))["ALL"] if d else None
        v = row(c)
        es = f"{e['abs_rel']:8.3f}{e['abs_err_m']:7.3f}" if e else f"{'-':>8s}{'-':>7s}"
        w(f"{lab:34s}{p:>7s}{inp:>20s}{es}{v[0]:7.3f}{v[1]:7.3f}{m(c, 'per_scene')['all']['mAP']:7.3f}{v[5]:7.1%}{(v[0] - lo) / (hi - lo):6.0%}")

    w("\nTABLE E. OWLv2 confidence cutoff 0.25 (Boxer default) vs 0.1\n")
    w(f"{'':22s}{'mAP .25':>8s}{'mAP .1':>8s}{'small .25':>10s}{'small .1':>9s}{'found .25':>10s}{'found .1':>9s}{'scene .25':>10s}{'scene .1':>9s}")
    for lab, c in [("no depth", "owl_rgb"), ("DA3-Nested + poses", "owl_da3nested"), ("LiDAR", "owl_rgbd")]:
        a, b = row(c), row(c + "_t0.1")
        w(f"{lab:22s}{a[0]:8.3f}{b[0]:8.3f}{a[1]:10.3f}{b[1]:9.3f}{a[5]:10.1%}{b[5]:9.1%}"
          f"{m(c, 'per_scene')['all']['mAP']:10.3f}{m(c + '_t0.1', 'per_scene')['all']['mAP']:9.3f}")
    g0, g1 = m("owl_rgbd")["all"]["mAP"], m("owl_rgbd_t0.1")["all"]["mAP"]
    gt = m("gt2d_rgbd")["all"]["mAP"]
    w(f"Share of the 2D-detection gap (LiDAR: OWLv2 {g0:.3f} -> true 2D {gt:.3f}) closed by cutoff 0.1: {(g1 - g0) / (gt - g0):.0%}")

    w("\nTABLE F. 2D detector in front of Boxer (made by detect_2d.py; OWLv2 cutoff 0.1, YOLO models at the same boxes/frame).")
    w("Size filter = Boxer's rule: drop 2D boxes under 5% or over 90% of the image. 'no filter' rows keep the same cutoff.")
    w("Columns: per-frame mAP / small-object mAP / objects found (IoU 0.05), then per-scene mAP (scn).\n")
    w(f"{'Detector':30s}{'cutoff':>8s}{'box/fr':>8s}{'fps':>6s}{'LiDAR':>8s}{'small':>7s}{'found':>7s}{'scn':>7s}"
      f"{'DA3-N':>8s}{'small':>7s}{'found':>7s}{'scn':>7s}{'none':>7s}")
    for lab, d in [("OWLv2-B (Boxer's model)", "owlv2b"), ("OWLv2-L", "owlv2l"), ("YOLO-World v2-X", "yoloworld"),
                   ("YOLOE-11L", "yoloe"), ("OWLv2-B, no filter", "owlv2b_nosize"), ("OWLv2-L, no filter", "owlv2l_nosize"),
                   ("YOLO-World v2-X, no filter", "yoloworld_nosize"), ("YOLOE-11L, no filter", "yoloe_nosize")]:
        sm = json.load(open(os.path.join(ROOT, "results", "det2d", d, "summary.json")))
        a, b = row(f"owl_rgbd_{d}"), row(f"owl_da3nested_{d}")
        nd = f"{m('owl_rgb_' + d)['all']['mAP']:7.3f}" if os.path.isdir(os.path.join(RES, "owl_rgb_" + d)) else f"{'-':>7s}"
        fps = f"{sm['detector_fps']:6.0f}" if sm.get("detector_fps") else f"{'=':>6s}"
        sa, sb = m(f"owl_rgbd_{d}", "per_scene")["all"]["mAP"], m(f"owl_da3nested_{d}", "per_scene")["all"]["mAP"]
        w(f"{lab:30s}{sm['thresh']:8.3g}{sm['boxes_per_frame']:8.1f}{fps}{a[0]:8.3f}{a[1]:7.3f}{a[5]:7.1%}{sa:7.3f}"
          f"{b[0]:8.3f}{b[1]:7.3f}{b[5]:7.1%}{sb:7.3f}{nd}")
    w(f"{'True 2D boxes':30s}{'-':>8s}{'-':>8s}{'-':>6s}{m('gt2d_rgbd')['all']['mAP']:8.3f}{m('gt2d_rgbd')['small']['mAP']:7.3f}"
      f"{m('gt2d_rgbd')['all']['recall']['0.05']:7.1%}")

    w("\nTABLE G. Multi-view box refinement (refine_boxes.py via run_refine.py). Per-scene mAP only: refinement changes the room boxes.\n")
    w(f"{'Variant':44s}{'OWLv2+LiDAR':>12s}{'ours (YOLOE+DA3-N)':>20s}{'YOLOE, no depth':>17s}")
    var = [("Boxer averaging (no refinement)", None), ("box refinement (2D term + point term)", "refined"),
           ("box refinement, 2D term only", "refined_2d"), ("box refinement, point term only", "refined_pts"),
           ("box refinement + prior_w 1", "refined_p1"), ("box refinement + prior_w 10", "refined_p10")]
    for lab, n in var:
        cells = []
        for c in ("owl_rgbd", "owl_da3nested_yoloe", "owl_rgb_yoloe"):
            if n is None:
                cells.append(m(c, "per_scene")["all"]["mAP"])
            else:
                p = os.path.join(RES, c, f"refine_{n}.txt")
                cells.append(scene_txt(c, n) if os.path.exists(p) else None)
        f = lambda x, k: f"{x:{k}.3f}" if x is not None else f"{'-':>{k}s}"  # noqa: E731
        w(f"{lab:44s}{f(cells[0], 12)}{f(cells[1], 20)}{f(cells[2], 17)}")

    best, none_y, lid_y = m("owl_da3nested_yoloe")["all"]["mAP"], m("owl_rgb_yoloe")["all"]["mAP"], m("owl_rgbd_yoloe")["all"]["mAP"]
    w("\nTABLE H. Best camera + IMU configuration: YOLOE-11L 2D boxes + DA3-Nested-Giant (16 frames + CA-1M poses) depth + Boxer averaging\n")
    w(f"per-frame mAP {best:.3f}, per-scene {m('owl_da3nested_yoloe', 'per_scene')['all']['mAP']:.3f}, "
      f"small {m('owl_da3nested_yoloe')['small']['mAP']:.3f}, found {m('owl_da3nested_yoloe')['all']['recall']['0.05']:.1%}")
    w(f"vs the paper's two setups (OWLv2 no depth {lo:.3f}, OWLv2 + LiDAR {hi:.3f}): closes {(best - lo) / (hi - lo):.0%} of the gap, "
      f"{best / lo - 1:+.0%} vs no depth, {best / hi:.0%} of LiDAR")
    w(f"same YOLOE boxes on every row (no depth {none_y:.3f}, LiDAR {lid_y:.3f}): closes {(best - none_y) / (lid_y - none_y):.0%} of the depth gap")
    w("Speed (RTX 5080, not optimised): YOLOE 48 fps + DA3-Nested ~8.5 fps (16-frame chunks) + BoxerNet ~19 fps.")

    out = os.path.join(ROOT, "results", "report", "tables.txt")
    open(out, "w").write("\n".join(L) + "\n")
    print(open(out).read())


if __name__ == "__main__":
    main()
