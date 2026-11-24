#!/usr/bin/env python3
"""Run any 2D detector on the CA-1M frames and write Boxer's 2D box file, so Boxer can use it
with --cache2d (via run_baselines.sh DET2D=<name>). No Boxer code is needed.

BoxerNet is class-agnostic (image + 2D box + depth in, 3D box out), so only the 2D boxes and
their scores matter; labels are kept for the 3D viewer. Every detector gets Boxer's own
1,219-name vocabulary (boxer/owl/lvisplus_classes.csv).

Two steps, so thresholds can be changed without re-running the detector:
  1. detect:   every box with score >= a low floor -> results/det2d/<name>/<seq>/raw_2dbbs.csv
  2. finalize: threshold -> Boxer's size filter -> per-class NMS 0.5
               -> results/det2d/<name>/<seq>/owl_2dbbs.csv
     Boxer's OWLv2 wrapper drops boxes wider/taller than 90% or narrower/shorter than 5% of the
     image (owl/owl_wrapper.py); we apply the same filter unless --no_size_filter.
     --thresh picks a fixed cutoff; --boxes_per_frame picks the cutoff that gives that many boxes
     per frame on average (a budget that uses no ground truth).

Boxes are written in Boxer's detector coordinates: the full image stretched to 960x960.

    .venv-det/bin/python ca1m_eval/detect_2d.py --detector owlv2l --name owlv2l --thresh 0.1
    .venv-det/bin/python ca1m_eval/detect_2d.py --detector yoloworld --name yoloworld --boxes_per_frame 20.7
    .venv-det/bin/python ca1m_eval/detect_2d.py --name owlv2l_nosize --from_raw owlv2l --thresh 0.1 --no_size_filter
"""

import argparse
import csv
import glob
import json
import os
import time

import numpy as np
import torch
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "boxer", "sample_data")
OUT = os.path.join(ROOT, "results", "det2d")
LABELS = os.path.join(ROOT, "boxer", "owl", "lvisplus_classes.csv")
WEIGHTS = os.path.join(ROOT, "ckpts_det")             # Ultralytics weights (Hugging Face ones use its cache)
SEQS = [
    "ca1m-val-45662921", "ca1m-val-45261179", "ca1m-val-47115543", "ca1m-val-45261143",
    "ca1m-val-45261615", "ca1m-val-42897545", "ca1m-val-45261133", "ca1m-val-42897552",
    "ca1m-val-45663113", "ca1m-val-42897521",
]
DET_HW = 960                       # Boxer's --detector_hw: boxes live in this stretched frame
HEADER = ["time_ns", "frame_id", "sensor", "device", "img_width", "img_height",
          "x1", "y1", "x2", "y2", "name", "instance", "sem_id", "prob"]


# ----------------------------------------------------------------------------- detectors
# Each detector: __init__(labels, device), __call__(rgb uint8 HxWx3) -> boxes (N,4) xyxy in
# original image pixels, scores (N,), label indices (N,). Return every box >= self.floor.

class HFOwlv2:
    """OWLv2 from Hugging Face transformers (base: 960 px input, large: 1008 px)."""
    floor = 0.05

    def __init__(self, labels, device, model_id):
        from transformers import Owlv2ForObjectDetection, Owlv2Processor
        self.proc = Owlv2Processor.from_pretrained(model_id)
        self.model = Owlv2ForObjectDetection.from_pretrained(model_id, torch_dtype=torch.float16).to(device).eval()
        self.device = device
        tok = self.proc(text=[labels], return_tensors="pt")
        self.input_ids = tok["input_ids"].to(device)
        self.attention_mask = tok["attention_mask"].to(device)

    @torch.no_grad()
    def __call__(self, rgb):
        H, W = rgb.shape[:2]
        pv = self.proc(images=rgb, return_tensors="pt")["pixel_values"].to(self.device, torch.float16)
        out = self.model(input_ids=self.input_ids, attention_mask=self.attention_mask, pixel_values=pv)
        prob = torch.sigmoid(out.logits[0].float())                    # (patches, labels)
        scores, lab = prob.max(-1)
        keep = scores >= self.floor
        cx, cy, w, h = out.pred_boxes[0, keep].float().unbind(-1)      # normalised to the padded square
        S = max(H, W)
        boxes = torch.stack([(cx - w / 2) * S, (cy - h / 2) * S, (cx + w / 2) * S, (cy + h / 2) * S], -1)
        boxes[:, [0, 2]] = boxes[:, [0, 2]].clamp(0, W)
        boxes[:, [1, 3]] = boxes[:, [1, 3]].clamp(0, H)
        return boxes.cpu().numpy(), scores[keep].cpu().numpy(), lab[keep].cpu().numpy()


class UltralyticsOpenVocab:
    """YOLO-World v2 / YOLOE from Ultralytics, prompted with the same vocabulary."""
    floor = 0.01

    def __init__(self, labels, device, weights, kind, imgsz=1024):
        import ultralytics
        os.makedirs(WEIGHTS, exist_ok=True)
        os.chdir(WEIGHTS)                                 # Ultralytics downloads weights into the working dir
        if kind == "yoloe":
            self.model = ultralytics.YOLOE(weights)
            self.model.set_classes(labels, self.model.get_text_pe(labels))
        else:
            self.model = ultralytics.YOLOWorld(weights)
            self.model.set_classes(labels)
        self.device, self.imgsz = device, imgsz

    @torch.no_grad()
    def __call__(self, rgb):
        r = self.model.predict(rgb[:, :, ::-1], conf=self.floor, iou=0.5, imgsz=self.imgsz, max_det=1000,
                               device=self.device, verbose=False)[0]
        b = r.boxes
        return b.xyxy.cpu().numpy(), b.conf.cpu().numpy(), b.cls.cpu().numpy().astype(int)


DETECTORS = {
    "owlv2b": lambda L, d: HFOwlv2(L, d, "google/owlv2-base-patch16-ensemble"),
    "owlv2l": lambda L, d: HFOwlv2(L, d, "google/owlv2-large-patch14-ensemble"),
    "yoloworld": lambda L, d: UltralyticsOpenVocab(L, d, "yolov8x-worldv2.pt", "world"),
    "yoloe": lambda L, d: UltralyticsOpenVocab(L, d, "yoloe-11l-seg.pt", "yoloe"),
}


# ----------------------------------------------------------------------------- helpers
def frames(seq):
    data_dir = os.path.dirname(os.path.dirname(
        glob.glob(os.path.join(DATA, seq, "**/world.gt/instances.json"), recursive=True)[0]))
    tags = sorted({os.path.basename(d).split(".")[0] for d in glob.glob(os.path.join(data_dir, "*.wide"))})
    return data_dir, tags


def write_csv(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)


def read_csv(path):
    """time_ns -> (boxes (N,4), scores (N,), names list)"""
    g = {}
    with open(path, newline="") as f:
        rd = csv.reader(f)
        next(rd)
        for r in rd:
            e = g.setdefault(int(r[0]), ([], [], []))
            e[0].append([float(r[6]), float(r[7]), float(r[8]), float(r[9])])
            e[1].append(float(r[13]))
            e[2].append(r[10])
    return {t: (np.array(b, np.float32).reshape(-1, 4), np.array(s, np.float32), n) for t, (b, s, n) in g.items()}


def per_class_nms(boxes, scores, names, thr=0.5):
    """Greedy NMS within each label, as Boxer's OWLv2 wrapper does."""
    keep = []
    names = np.asarray(names)
    for c in np.unique(names):
        idx = np.nonzero(names == c)[0]
        idx = idx[np.argsort(-scores[idx], kind="stable")]
        while len(idx):
            i, idx = idx[0], idx[1:]
            keep.append(i)
            if not len(idx):
                break
            b, o = boxes[i], boxes[idx]
            iw = np.clip(np.minimum(b[2], o[:, 2]) - np.maximum(b[0], o[:, 0]), 0, None)
            ih = np.clip(np.minimum(b[3], o[:, 3]) - np.maximum(b[1], o[:, 1]), 0, None)
            inter = iw * ih
            iou = inter / ((b[2] - b[0]) * (b[3] - b[1]) + (o[:, 2] - o[:, 0]) * (o[:, 3] - o[:, 1]) - inter + 1e-6)
            idx = idx[iou <= thr]
    return np.sort(np.array(keep, int))


def finalize_frame(boxes, scores, names, thresh, size_filter):
    k = scores >= thresh
    boxes, scores, names = boxes[k], scores[k], [n for n, kk in zip(names, k) if kk]
    if size_filter and len(boxes):
        w, h = boxes[:, 2] - boxes[:, 0], boxes[:, 3] - boxes[:, 1]
        k = ~((w > 0.9 * DET_HW) | (h > 0.9 * DET_HW) | (w < 0.05 * DET_HW) | (h < 0.05 * DET_HW))
        boxes, scores, names = boxes[k], scores[k], [n for n, kk in zip(names, k) if kk]
    if len(boxes):
        k = per_class_nms(boxes, scores, names)
        boxes, scores, names = boxes[k], scores[k], [names[i] for i in k]
    return boxes, scores, names


# ----------------------------------------------------------------------------- main
def detect(args, labels):
    det = DETECTORS[args.detector](labels, "cuda")
    stats = {}
    for seq in args.seqs:
        out_dir = os.path.join(OUT, args.name, seq)
        raw = os.path.join(out_dir, "raw_2dbbs.csv")
        if os.path.exists(raw):
            print(f"{seq}: raw detections exist, skipping", flush=True)
            continue
        os.makedirs(out_dir, exist_ok=True)
        data_dir, tags = frames(seq)
        tags = tags[: args.max_frames] if args.max_frames else tags
        rows, t_det = [], 0.0
        for fi, tag in enumerate(tags):
            rgb = np.array(Image.open(os.path.join(data_dir, tag + ".wide", "image.png")).convert("RGB"))
            H, W = rgb.shape[:2]
            torch.cuda.synchronize()
            t0 = time.time()
            boxes, scores, lab = det(rgb)
            torch.cuda.synchronize()
            t_det += time.time() - t0
            boxes = boxes * np.array([DET_HW / W, DET_HW / H, DET_HW / W, DET_HW / H], np.float32)
            for b, s, l in zip(boxes, scores, lab):
                rows.append([tag, fi, "rgb", "ipad", DET_HW, DET_HW, f"{b[0]:.2f}", f"{b[1]:.2f}", f"{b[2]:.2f}",
                             f"{b[3]:.2f}", labels[int(l)], -1, int(l), f"{s:.6f}"])
        write_csv(raw, rows)
        stats[seq] = dict(frames=len(tags), seconds=round(t_det, 1))
        print(f"{seq}: {len(tags)} frames, {len(rows) / max(len(tags), 1):.0f} raw boxes/frame, "
              f"{len(tags) / max(t_det, 1e-9):.1f} frames/s (detector only)", flush=True)
    return stats


def finalize(args, src):
    raws = {seq: read_csv(os.path.join(OUT, src, seq, "raw_2dbbs.csv")) for seq in args.seqs}
    n_frames = sum(len(frames(seq)[1][: args.max_frames] if args.max_frames else frames(seq)[1]) for seq in args.seqs)
    size_filter = not args.no_size_filter

    def count(t):
        return sum(len(finalize_frame(*r, t, size_filter)[0]) for raw in raws.values() for r in raw.values()) / n_frames

    thresh = args.thresh
    if thresh is None:                                    # cutoff that meets the box budget (bisection)
        lo, hi = 0.0, 1.0
        for _ in range(14):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if count(mid) > args.boxes_per_frame else (lo, mid)
        thresh = hi
    total = 0
    for seq, raw in raws.items():
        rows = []
        for t, r in sorted(raw.items()):
            b, s, n = finalize_frame(*r, thresh, size_filter)
            rows += [[t, 0, "rgb", "ipad", DET_HW, DET_HW, f"{x[0]:.2f}", f"{x[1]:.2f}", f"{x[2]:.2f}", f"{x[3]:.2f}",
                      nm, -1, -1, f"{sc:.6f}"] for x, sc, nm in zip(b, s, n)]
        os.makedirs(os.path.join(OUT, args.name, seq), exist_ok=True)
        write_csv(os.path.join(OUT, args.name, seq, "owl_2dbbs.csv"), rows)
        total += len(rows)
    return thresh, total / n_frames, n_frames


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--detector", choices=sorted(DETECTORS), help="run this detector (step 1 + 2)")
    ap.add_argument("--from_raw", help="skip step 1: re-finalize the raw boxes of another --name")
    ap.add_argument("--name", required=True, help="output folder under results/det2d/")
    ap.add_argument("--thresh", type=float, default=None, help="score cutoff")
    ap.add_argument("--boxes_per_frame", type=float, default=None, help="pick the cutoff giving this many boxes/frame")
    ap.add_argument("--no_size_filter", action="store_true", help="keep boxes under 5%% / over 90%% of the image")
    ap.add_argument("--seqs", nargs="*", default=SEQS)
    ap.add_argument("--max_frames", type=int, default=None, help="quick test on the first N frames")
    args = ap.parse_args()
    assert (args.thresh is None) != (args.boxes_per_frame is None), "give exactly one of --thresh / --boxes_per_frame"
    assert bool(args.detector) != bool(args.from_raw), "give exactly one of --detector / --from_raw"

    labels = [line.strip() for line in open(LABELS) if line.strip()]
    stats = detect(args, labels) if args.detector else {}
    src = args.name if args.detector else args.from_raw
    thresh, bpf, n_frames = finalize(args, src)
    summary_path = os.path.join(OUT, args.name, "summary.json")
    old = json.load(open(summary_path)) if os.path.exists(summary_path) else {}
    timing = stats or old.get("timing") or (json.load(open(os.path.join(OUT, src, "summary.json"))).get("timing")
                                             if os.path.exists(os.path.join(OUT, src, "summary.json")) else {})
    fps = (sum(v["frames"] for v in timing.values()) / max(sum(v["seconds"] for v in timing.values()), 1e-9)
           if timing else None)
    summary = dict(detector=args.detector or json.load(open(os.path.join(OUT, src, "summary.json")))["detector"],
                   raw_from=src, thresh=round(thresh, 4), size_filter=not args.no_size_filter,
                   boxes_per_frame=round(bpf, 2), frames=n_frames, detector_fps=round(fps, 2) if fps else None,
                   timing=timing)
    if not args.max_frames:
        json.dump(summary, open(summary_path, "w"), indent=2)
    print(f"{args.name}: cutoff {thresh:.3f} | size filter {'on' if not args.no_size_filter else 'off'} | "
          f"{bpf:.1f} boxes/frame | detector {fps or 0:.1f} frames/s")


if __name__ == "__main__":
    main()
