#!/usr/bin/env python3
"""Repair single-frame render glitches (v7): a frame where the room behind the card flashes darker/different for exactly one
frame (seen in S4 and S10 Cycles renders: neighbours agree, the middle frame does not). Each such frame is replaced by the
per-pixel median of (previous, itself, next), which removes the one-frame flash and leaves smooth motion intact.
Originals go to C:\\AER1515_Video\\archive\\flash_frames\\<S>\\ first.
    .venv/bin/python video/fix_flashes.py S4_Gaps [S10_End ...] [--dry]"""
import os, shutil, sys
import numpy as np
from PIL import Image

F = "/mnt/c/AER1515_Video/renders/final"
AR = "/mnt/c/AER1515_Video/archive/flash_frames"
dry = "--dry" in sys.argv


def small(p):
    im = Image.open(p).convert("L")
    return np.asarray(im.resize((im.width // 8, im.height // 8), Image.BILINEAR), np.float32)


for s in [a for a in sys.argv[1:] if not a.startswith("--")]:
    names = sorted(n for n in os.listdir(f"{F}/{s}") if n.endswith(".png"))
    g = [small(f"{F}/{s}/{n}") for n in names]
    bad = []
    for i in range(1, len(g) - 1):
        # block-wise so a local flash (one region) counts: 16x16 blocks of the 1/8 image
        def blk(a, b):
            d = np.abs(a - b); h, w = d.shape[0] // 16 * 16, d.shape[1] // 16 * 16
            return d[:h, :w].reshape(h // 16, 16, w // 16, 16).mean((1, 3))
        d1, d2, d0 = blk(g[i], g[i - 1]), blk(g[i], g[i + 1]), blk(g[i - 1], g[i + 1])
        spike = (np.minimum(d1, d2) > 2.0) & (np.minimum(d1, d2) > 3 * d0 + 1.0)
        if spike.mean() > .03: bad.append((i, round(float(spike.mean()), 3)))
    print(s, len(names), "frames; one-frame flashes at", [(int(names[i][:4]), m) for i, m in bad])
    if dry: continue
    os.makedirs(f"{AR}/{s}", exist_ok=True)
    for i, _ in bad:
        p = f"{F}/{s}/{names[i]}"
        if not os.path.exists(f"{AR}/{s}/{names[i]}"): shutil.copy2(p, f"{AR}/{s}/{names[i]}")
        a, b, c = (np.asarray(Image.open(f"{F}/{s}/{names[j]}").convert("RGB")) for j in (i - 1, i, i + 1))
        src = Image.open(f"{AR}/{s}/{names[i]}").convert("RGB"); b = np.asarray(src)
        Image.fromarray(np.median(np.stack([a, b, c]), 0).astype(np.uint8)).save(p, compress_level=1)
    print(s, "repaired", len(bad))
