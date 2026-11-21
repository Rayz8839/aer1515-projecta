#!/usr/bin/env python3
"""Predict metric depth for every CA-1M frame with MoGe (single image, no pose).

Same outputs as da3_depth.py, so Boxer can use it with run_baselines.sh owl_<name>:
  results/depth/<name>/<seq>/<frame>.png  (uint16, millimetres) + depth_errors.json vs LiDAR.

MoGe-2 and MoGe-3 output metric depth directly; we pass the known horizontal field of view
from the camera intrinsics (the same information DA3METRIC gets from the focal length).
Runs in its own env (.venv-moge). Default inference settings of each model are kept.

    .venv-moge/bin/python ca1m_eval/moge_depth.py --model Ruicheng/moge-2-vits-normal --name moge2s
    .venv-moge/bin/python ca1m_eval/moge_depth.py --model Ruicheng/moge-3-vitg --name moge3g
"""

import argparse
import glob
import json
import math
import os
import sys
import time

import cv2
import numpy as np
import torch
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from da3_depth import DATA, ROOT, SEQS, depth_errors  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seqs", nargs="*", default=SEQS)
    ap.add_argument("--model", required=True, help="Hugging Face id, e.g. Ruicheng/moge-2-vits-normal")
    ap.add_argument("--name", required=True, help="output folder under results/depth/")
    ap.add_argument("--max_frames", type=int, default=None)
    args = ap.parse_args()

    from moge.model import import_model_class_by_version

    version = "v3" if "moge-3" in args.model else "v2"
    model = import_model_class_by_version(version).from_pretrained(args.model).to("cuda").eval()
    n_params = sum(p.numel() for p in model.parameters())
    print(f"{args.model}: {n_params / 1e6:.0f}M parameters", flush=True)

    out_root = os.path.join(ROOT, "results", "depth", args.name)
    summary = {}
    for seq in args.seqs:
        data_dir = os.path.dirname(os.path.dirname(
            glob.glob(os.path.join(DATA, seq, "**/world.gt/instances.json"), recursive=True)[0]))
        tags = sorted({os.path.basename(d).split(".")[0] for d in glob.glob(os.path.join(data_dir, "*.wide"))})
        tags = tags[: args.max_frames] if args.max_frames else tags
        os.makedirs(os.path.join(out_root, seq), exist_ok=True)
        errs, t0 = [], time.time()
        for tag in tags:
            wide = os.path.join(data_dir, tag + ".wide")
            img = np.array(Image.open(os.path.join(wide, "image.png")).convert("RGB"))
            H, W = img.shape[:2]
            K = np.array(json.load(open(os.path.join(wide, "image", "K.json"))))
            fov_x = math.degrees(2 * math.atan(W / (2 * K[0, 0])))
            x = torch.from_numpy(img).permute(2, 0, 1).float().div(255).cuda()
            with torch.no_grad():
                out = model.infer(x, fov_x=fov_x)
            depth_m = out["depth"].float().cpu().numpy()
            depth_m = np.where(np.isfinite(depth_m), depth_m, 0.0).astype(np.float32)   # masked pixels -> 0 (invalid)
            cv2.imwrite(os.path.join(out_root, seq, tag + ".png"),
                        np.clip(depth_m * 1000.0, 0, 65535).astype(np.uint16))
            lidar = np.array(Image.open(os.path.join(wide, "depth.png"))).astype(np.float32) / 1000.0
            d_at_lidar = cv2.resize(depth_m, (lidar.shape[1], lidar.shape[0]), interpolation=cv2.INTER_NEAREST)
            errs.append(depth_errors(d_at_lidar, np.where(d_at_lidar > 0, lidar, 0)))
        dt = time.time() - t0
        agg = {k: float(np.mean([e[k] for e in errs])) for k in ("abs_rel", "abs_err_m", "scale", "delta1")}
        agg.update(frames=len(tags), seconds=round(dt, 1), model=args.model, params_m=round(n_params / 1e6))
        summary[seq] = agg
        print(f"{seq}: {len(tags)} frames in {dt:.0f}s | AbsRel {agg['abs_rel']:.3f} | "
              f"mean err {agg['abs_err_m']:.3f} m | scale {agg['scale']:.3f} | within 25%: {agg['delta1']:.1%}",
              flush=True)

    allf = sum(v["frames"] for v in summary.values())
    tot = {k: sum(v[k] * v["frames"] for v in summary.values()) / allf
           for k in ("abs_rel", "abs_err_m", "scale", "delta1")}
    summary["ALL"] = {**tot, "frames": allf, "seconds": sum(v["seconds"] for v in summary.values())}
    print(f"ALL: {allf} frames | AbsRel {tot['abs_rel']:.3f} | mean err {tot['abs_err_m']:.3f} m | "
          f"scale {tot['scale']:.3f} | within 25%: {tot['delta1']:.1%}")
    if not args.max_frames:
        json.dump(summary, open(os.path.join(out_root, "depth_errors.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
