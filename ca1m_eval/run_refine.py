#!/usr/bin/env python3
"""Optional pipeline step: replace Boxer's averaged room boxes with multi-view refined ones.

Boxer's fusion groups the per-frame 3D boxes of one object and AVERAGES them. This script takes
the same groups and refines each averaged box with ca1m_eval/refine_boxes.py (the 2D boxes of
every frame that saw the object + optional depth points), then applies the same 3D NMS (0.6)
as refuse_nms.py. Only the per-scene (room map) result changes; per-frame boxes are untouched.

Reads   <pred_dir>/<seq>/boxer_3dbbs.csv   per-frame 3D boxes (Boxer output)
        <pred_dir>/<seq>/owl_2dbbs.csv     the 2D boxes Boxer lifted (same order, same frames)
        CA-1M poses + intrinsics, and depth for the point term (--depth)
Writes  <pred_dir>/<seq>/boxer_3dbbs_<name>.csv  -> score with  eval_map.py --fused <name>

    python ca1m_eval/run_refine.py results/ca1m/owl_rgbd --depth lidar
    python ca1m_eval/run_refine.py results/ca1m/owl_da3nested_yoloe --depth da3nested
    python ca1m_eval/run_refine.py results/ca1m/owl_rgbd --no_2d --no_points --name check   (= fused_nms, sanity check)

--depth: lidar (iPad), none (2D term only), or a folder name under results/depth/ (same files Boxer used).
Use the depth that the run itself used, so the step needs no extra sensor.
"""

import argparse
import contextlib
import csv
import functools
import glob
import io
import json
import os
import sys
import time
from collections import OrderedDict
from multiprocessing import get_context
from types import SimpleNamespace

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "boxer"))
from eval_map import BOXER_SEQS, find_data_dir  # noqa: E402
from refine_boxes import refine_box  # noqa: E402

DATA = os.path.join(ROOT, "boxer", "sample_data")
PTS_PER_VIEW = 400
MAX_VIEWS = 60          # same as refine_boxes._HP["max_views"]; points are taken from the same frames


# ---------------------------------------------------------------------------------------- inputs
def read_rows(path, time_col=0):
    """CSV rows grouped by time_ns, in file order (the order Boxer's read_obb_csv uses)."""
    g = OrderedDict()
    with open(path, newline="") as f:
        rd = csv.reader(f)
        next(rd)
        for row in rd:
            g.setdefault(int(row[time_col]), []).append(row)
    return g


def scaled_K(K, W, H, w, h):
    """Intrinsics of a (W,H) image resized to (w,h); same convention as Boxer's CameraTW.scale."""
    sx, sy = w / W, h / H
    return np.array([[K[0, 0] * sx, 0, (K[0, 2] + 0.5) * sx - 0.5],
                     [0, K[1, 1] * sy, (K[1, 2] + 0.5) * sy - 0.5], [0, 0, 1.0]])


def frame_table(data_dir):
    out = {}
    for wide in glob.glob(os.path.join(data_dir, "*.wide")):
        tag = os.path.basename(wide).split(".")[0]
        T = np.array(json.load(open(os.path.join(data_dir, tag + ".gt", "RT.json"))), float)   # camera-to-world
        K = np.array(json.load(open(os.path.join(wide, "image", "K.json"))), float)[:3, :3]
        with Image.open(os.path.join(wide, "image.png")) as im:
            W, H = im.size
        out[int(tag)] = dict(tag=tag, T=T, K=K, W=W, H=H)
    return out


@functools.lru_cache(maxsize=256)
def load_depth(path):
    return np.array(Image.open(path)).astype(np.float32) / 1000.0 if os.path.exists(path) else None


def depth_path(depth, data_dir, seq, tag):
    if depth == "lidar":
        return os.path.join(data_dir, tag + ".wide", "depth.png")
    return os.path.join(ROOT, "results", "depth", depth, seq, tag + ".png")


def box_points(box, fr, dep, rng):
    """World points from one depth map, restricted to the pixels the (inflated) box projects to."""
    dh, dw = dep.shape
    K = scaled_K(fr["K"], fr["W"], fr["H"], dw, dh)
    T = fr["T"]
    s = np.array(list(np.ndindex(2, 2, 2))) * 2 - 1.0
    corners = box["center"] + (s * box["size"] * 0.65) @ box["R"].T                # 1.3x box
    pc = (corners - T[:3, 3]) @ T[:3, :3]
    if (pc[:, 2] <= 0.05).any():
        return np.zeros((0, 3))
    u = K[0, 0] * pc[:, 0] / pc[:, 2] + K[0, 2]
    v = K[1, 1] * pc[:, 1] / pc[:, 2] + K[1, 2]
    u0, u1 = int(max(0, np.floor(u.min()))), int(min(dw, np.ceil(u.max())))
    v0, v1 = int(max(0, np.floor(v.min()))), int(min(dh, np.ceil(v.max())))
    if u1 <= u0 or v1 <= v0:
        return np.zeros((0, 3))
    vv, uu = np.mgrid[v0:v1, u0:u1]
    z = dep[v0:v1, u0:u1]
    m = z > 0
    if not m.any():
        return np.zeros((0, 3))
    z, uu, vv = z[m].astype(np.float64), uu[m], vv[m]
    if len(z) > PTS_PER_VIEW:
        k = rng.choice(len(z), PTS_PER_VIEW, replace=False)
        z, uu, vv = z[k], uu[k], vv[k]
    p = np.stack([(uu - K[0, 2]) / K[0, 0] * z, (vv - K[1, 2]) / K[1, 1] * z, z], 1)
    return p @ T[:3, :3].T + T[:3, 3]


# ---------------------------------------------------------------------------------------- one object
def refine_job(job):
    box, views, ptsrc, opts = job
    rng = np.random.default_rng(0)
    pts = None
    if ptsrc:
        P = [box_points(box, fr, load_depth(p), rng) for fr, p in ptsrc if load_depth(p) is not None]
        pts = np.concatenate(P) if P else np.zeros((0, 3))
    r = refine_box(box, views, pts, **opts)
    return r["center"], r["size"], r["R"]


def prepare_seq(pred_dir, seq, depth):
    """Boxer's fusion (no NMS) -> one job per fused object. Returns (instances, jobs)."""
    import torch
    from utils.file_io import read_obb_csv
    from utils.fuse_3d_boxes import BoundingBox3DFuser

    data_dir = find_data_dir(DATA, seq)
    frames = frame_table(data_dir)
    timed = read_obb_csv(os.path.join(pred_dir, seq, "boxer_3dbbs.csv"))
    obbs = torch.cat(list(timed.values()), dim=0)
    with contextlib.redirect_stdout(io.StringIO()):
        inst = BoundingBox3DFuser().fuse(obbs)                      # Boxer defaults: IoU 0.3, >=4 detections, conf 0.55

    # per-detection time, 2D box and 2D score, in the same order as `obbs`
    rows3 = read_rows(os.path.join(pred_dir, seq, "boxer_3dbbs.csv"))
    rows2 = read_rows(os.path.join(pred_dir, seq, "owl_2dbbs.csv"))
    ts, b2d, s2d, wh2 = [], [], [], None
    for t, r3 in rows3.items():
        r2 = rows2.get(t, [])
        ok = len(r2) == len(r3)                                     # Boxer lifts every 2D box, in order
        for i in range(len(r3)):
            ts.append(t)
            b2d.append([float(x) for x in r2[i][6:10]] if ok else [np.nan] * 4)
            s2d.append(float(r2[i][13]) if ok else np.nan)
            if ok and wh2 is None:
                wh2 = (int(r2[i][4]), int(r2[i][5]))
    ts, b2d, s2d = np.array(ts), np.array(b2d), np.array(s2d)
    prob = obbs.prob.squeeze(-1).numpy()
    assert len(ts) == len(obbs), "boxer_3dbbs.csv rows do not line up with read_obb_csv"
    keep = np.nonzero(obbs.prob.squeeze(-1) >= 0.55)[:, 0].numpy()   # the fuser's confidence filter
    s3d = np.clip(np.where(np.isfinite(s2d), 2 * prob - s2d, prob), 0.05, 0.95)   # prob = (s2D + s3D) / 2
    w = s3d / (1 - s3d)

    jobs = []
    for k in inst:
        o = k.obb
        box = dict(center=o.T_world_object.t.double().numpy().reshape(3),
                   R=o.T_world_object.R.double().numpy().reshape(3, 3),
                   size=(o.bb3_object[1::2] - o.bb3_object[0::2]).double().numpy())
        m = np.sort(keep[np.asarray(k.detection_indices)])
        m = m[np.unique(np.linspace(0, len(m) - 1, min(len(m), MAX_VIEWS)).round().astype(int))]
        views, ptsrc = [], []
        for i in m:
            fr = frames[int(ts[i])]
            if np.isfinite(b2d[i]).all():
                views.append(dict(K=scaled_K(fr["K"], fr["W"], fr["H"], *wh2), T_world_cam=fr["T"], box2d=b2d[i],
                                  image_size=wh2, weight=float(w[i])))
            if depth != "none":
                ptsrc.append((fr, depth_path(depth, data_dir, seq, fr["tag"])))
        jobs.append((box, views, ptsrc))
    return inst, jobs


def write_seq(inst, results, out_csv):
    """Put refined geometry into the fused boxes, run Boxer's 3D NMS (0.6), write the CSV like refuse_nms.py."""
    import torch
    from utils.file_io import ObbCsvWriter2
    from utils.fuse_3d_boxes import apply_nms_to_fused_instances
    from utils.tw.pose import PoseTW
    from utils.tw.tensor_utils import tensor2string, unpad_string

    new = []
    for k, (c, d, R) in zip(inst, results):
        o = k.obb.clone()
        o.set_bb3_object(torch.tensor(np.stack([-d / 2, d / 2], 1).reshape(6), dtype=o._data.dtype), use_mask=False)
        o.set_T_world_object(PoseTW.from_Rt(torch.tensor(R, dtype=o._data.dtype), torch.tensor(c, dtype=o._data.dtype)))
        new.append(SimpleNamespace(obb=o, support_count=k.support_count))
    with contextlib.redirect_stdout(io.StringIO()):
        new = apply_nms_to_fused_instances(new, 0.6)
    writer = ObbCsvWriter2(out_csv)
    if new:
        fused = torch.stack([i.obb for i in new], dim=0)
        fused.set_prob((torch.round(fused.prob * 100) / 100).squeeze(-1), use_mask=False)
        names = {int(o.sem_id.item()): unpad_string(tensor2string(o.text.int())) for o in fused}
        writer.write(fused, timestamps_ns=0, sem_id_to_name=names)
    writer.close()
    return len(new)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pred_dir")
    ap.add_argument("--depth", default="lidar", help="lidar | none | <folder in results/depth/>")
    ap.add_argument("--name", default="refined", help="output: boxer_3dbbs_<name>.csv")
    ap.add_argument("--seqs", nargs="*", default=BOXER_SEQS)
    ap.add_argument("--no_2d", action="store_true")
    ap.add_argument("--no_points", action="store_true")
    ap.add_argument("--no_weights", action="store_true")
    ap.add_argument("--no_robust", action="store_true")
    ap.add_argument("--lam", type=float, default=1.0, help="weight of the point term")
    ap.add_argument("--prior_w", type=float, default=0.0, help="pull towards the averaged box (0 = off)")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()
    opts = dict(use_2d=not args.no_2d, use_points=not args.no_points and args.depth != "none",
                use_weights=not args.no_weights, robust=not args.no_robust, lam=args.lam, prior_w=args.prior_w)
    depth = "none" if not opts["use_points"] else args.depth

    t0 = time.time()
    pool = get_context("spawn").Pool(args.workers)                  # workers are numpy only (no CUDA)
    for seq in args.seqs:
        ts = time.time()
        inst, jobs = prepare_seq(args.pred_dir, seq, depth)
        results = pool.map(refine_job, [(b, v, p, opts) for b, v, p in jobs], chunksize=4)
        n = write_seq(inst, results, os.path.join(args.pred_dir, seq, f"boxer_3dbbs_{args.name}.csv"))
        dv = [np.log(np.prod(r[1]) / np.prod(j[0]["size"])) for r, j in zip(results, jobs)]
        print(f"{seq}: {len(inst)} objects refined, {n} after NMS, median volume change x{np.exp(np.median(dv)) if dv else 1:.2f}"
              f" ({time.time() - ts:.0f}s)", flush=True)
    pool.close()
    json.dump(dict(depth=depth, **opts), open(os.path.join(args.pred_dir, f"refine_{args.name}.json"), "w"), indent=1)
    print(f"done in {time.time() - t0:.0f}s -> score with: eval_map.py --pred_dir {args.pred_dir} --fused {args.name}")


if __name__ == "__main__":
    main()
