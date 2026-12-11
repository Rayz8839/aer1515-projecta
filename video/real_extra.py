#!/usr/bin/env python3
"""v6 extras from real CA-1M data (reuses real_panels.py's helpers).
    .venv/bin/python video/real_extra.py sheet                 -> scratch contact sheet of data-sample candidates
    .venv/bin/python video/real_extra.py sample SEQ FRAME      -> assets/generated/real/data_sample*.png (S2 CA-1M card)
    .venv/bin/python video/real_extra.py clip SEQ F0 N         -> assets/generated/walk3/real_ours/####.png (S9, 30 fps)
The clip shows our per-frame YOLOE + DA3-Nested boxes (gold) over the true boxes (faint white) on the real 10 fps video;
each source frame is held for 3 output frames (no blending: blended box lines ghost)."""
import os, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "real_panels.py")).read()
exec(src[:src.index("info = {}")])
OUT = "/mnt/c/AER1515_Video/assets/generated/real"   # real_panels reads argv[1] as OUT; ours is the mode
DLO, DHI = 0.5, 4.5
mode = sys.argv[1]
if mode == "sheet":
    cands = [("ca1m-val-42897552", f) for f in (60, 125, 250)] + [("ca1m-val-45663113", f) for f in (100, 300)] + \
            [("ca1m-val-47115543", f) for f in (150, 400)] + [("ca1m-val-45261143", f) for f in (200, 450)] + [("ca1m-val-42897545", 150)]
    rows = []
    for seq, fr in cands:
        try:
            F = load(seq, fr, 480)
        except Exception as e:
            print(seq, fr, e); continue
        lid, _ = lidar_pred(F, None)
        r = np.concatenate([F["img"], colorize(lid, "turbo", DLO, DHI, lid > 0, F["size"]), draw3d(F["img"], F, F["d"]["obbs"], WHITE, 1)], 1)
        cv2.putText(r, f"{seq[-8:]} f{fr} gt{len(F['d']['obbs'])} valid{(lid > 0).mean():.2f} med{np.median(lid[lid > 0]):.1f}m",
                    (8, 24), cv2.FONT_HERSHEY_SIMPLEX, .7, (255, 255, 0), 2)
        rows.append(r)
    h = max(r.shape[0] for r in rows)
    sheet = np.concatenate([np.pad(r, ((0, h - r.shape[0]), (0, 0), (0, 0))) for r in rows], 0)
    p = "/mnt/c/AER1515_Video/scratch/chk/ca1m_candidates.jpg"; Image.fromarray(sheet).resize((sheet.shape[1] // 2, sheet.shape[0] // 2)).save(p); print(p)
elif mode == "sample":
    F = load(sys.argv[2], int(sys.argv[3]), tile_w(3))
    lid, _ = lidar_pred(F, None)
    save([F["img"], colorize(lid, "turbo", DLO, DHI, lid > 0, F["size"]), draw3d(F["img"], F, F["d"]["obbs"], WHITE, 2)],
         ["rgb", "lidar", "gt3d"], "data_sample")
    json.dump(dict(seq=F["seq"], frame=int(sys.argv[3]), time_ns=F["t"], n_gt_boxes=len(F["d"]["obbs"])), open(os.path.join(OUT, "data_sample.json"), "w"), indent=2)
elif mode == "clip":
    seq, f0, n = sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    D = "/mnt/c/AER1515_Video/assets/generated/walk3/real_ours"; os.makedirs(D, exist_ok=True)
    pred = read_obb_csv(os.path.join(RES, "owl_da3nested_yoloe", seq, "boxer_3dbbs.csv"))
    k = 250   # seq_plane's default first frame number
    for fr in range(f0, f0 + n):
        F = load(seq, fr, 1280)
        t = draw3d(F["img"], F, F["d"]["obbs"], WHITE, 1, alpha=.35)
        o = pred.get(F["t"])
        if o is not None: t = draw3d(t, F, o, GOLD, 3)
        im = Image.fromarray(t)
        for _ in range(3):
            im.save(os.path.join(D, "%04d.png" % k)); k += 1
    print("clip", seq, f0, n, "->", D, "frames 250 ..", k - 1, "size", F["size"])
elif mode == "det2d":
    # det2d SEQ DETECTOR(owl_rgbd|yoloe) COLOR N NAME: the N consecutive 10 fps frames with the most boxes from that detector,
    # each held 3 output frames -> assets/generated/walk3/NAME/0250.. (S6 card A, v7)
    seq, det, col, n, name = sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), sys.argv[6]
    p = os.path.join(ROOT, "results", "det2d", "yoloe", seq, "owl_2dbbs.csv") if det == "yoloe" else os.path.join(RES, det, seq, "owl_2dbbs.csv")
    import collections
    cnt = collections.Counter(int(r["time_ns"]) for r in csv.DictReader(open(p)))
    loader = CALoader(seq, start_frame=1, skip_frames=1, max_frames=99999, resize=None)
    ts = [int(t) for t in loader.timestamp_ns]
    v = [cnt.get(t, 0) for t in ts]
    i0 = max(range(len(v) - n + 1), key=lambda i: sum(v[i:i + n]))
    D = f"/mnt/c/AER1515_Video/assets/generated/walk3/{name}"; os.makedirs(D, exist_ok=True)
    for f in os.listdir(D): os.remove(os.path.join(D, f))
    k = 250
    for fr in range(i0, i0 + n):
        F = load(seq, fr, 1280); Wi, Hi = F["full"]
        im = Image.fromarray(draw2d(F["img"], read_2d(p, F["t"], Wi, Hi), col, F["s"], 3))
        for _ in range(3):
            im.save(os.path.join(D, "%04d.png" % k)); k += 1
    print("det2d", seq, det, "frames", i0, "..", i0 + n - 1, "mean boxes %.1f" % (sum(v[i0:i0 + n]) / n), "->", D, "250 ..", k - 1, F["size"])
