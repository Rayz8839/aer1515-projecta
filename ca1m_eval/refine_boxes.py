"""refine_boxes.py - multi-view refinement of ONE gravity-aligned 3D box (numpy only; scipy is not needed).

    refined = refine_box(box, views, points=None, use_2d=True, use_points=True,
                         use_weights=True, robust=True, lam=1.0, prior_w=0.0)

Solves, by Levenberg-Marquardt with iteratively-reweighted Huber,

    B* = argmin_B   sum_f w_f rho( ||e_f(B)||^2 )   +   lam * sum_p w_p rho( d(p, B)^2 )   +   prior_w * ||x / s||^2

over the 7 DoF x = (centre shift [3], log-extent change [3], yaw change about the box's own z axis [1]); x = 0 is the input box.

* e_f is a ONE-SIDED 2D residual.  The 2D box of an open-vocabulary detector hugs the object's silhouette, while the
  axis-aligned bounds of a projected 3D box (8 corners) are always looser, so the projection should contain the detection,
  not equal it.  A view only penalises the box when its projection fails to CONTAIN the 2D box on a side (projected x1 > box2d x1, projected x2 < box2d x2, same for y).  Growth is limited by the point term,
  the Huber loss, the +-max_scale clamp and (optionally) prior_w.
* d(p, B) is the unsigned distance from a point to the box SURFACE.  Points are first restricted to the input box inflated by
  PT_INFLATE (+ PT_MARGIN metres) so that outliers / neighbouring objects are ignored.
* Weights: view weights are normalised to mean 1 (so prior_w has a stable meaning).  The point term gets the same total mass as
  the views (sum of view weights), spread uniformly over the points, times lam.  use_weights=False sets every view weight to 1.
* Everything is solved relative to the input centre in float64, so boxes hundreds of metres from the origin are fine.

Input box : dict(center (3,), size (3,) full extents, R (3x3) box axes as columns), world frame, metres, z up.
Each view : dict(K 3x3 at the resolution of box2d, T_world_cam 4x4 camera-to-world (OpenCV: x right, y down, z forward),
                 box2d (x1, y1, x2, y2) pixels, image_size (W, H), weight float)
Returns   : dict(center, size, R, cost_before, cost_after, iterations)

Run `python refine_boxes.py` for the self-test.
"""
import itertools
import sys

import numpy as np

# ------------------------------------------------------------------------------------------------ constants
_HP = dict(
    sig_px=0.10,        # 2D residual unit: 10 % of the 2D box side
    sig_pt=0.05,        # point residual unit: 5 cm
    huber_px=1.5,       # Huber threshold in units of the two scales above
    huber_pt=1.5,
    max_views=60,       # views used (uniformly spread over the list)
    max_points=3000,
    PT_INFLATE=1.25,    # points must lie inside the input box inflated by this factor ...
    PT_MARGIN=0.15,     # ... plus this margin (m)
    iters=30, mu0=1e-2,  # Levenberg-Marquardt
    min_extent=0.03,    # metres
    max_shift=0.5,      # box centre stays within +-0.5 m of the input
    max_scale=2.0,      # each extent stays within x[1/2, 2] of the input
    near=0.05,          # corners closer than this to the camera plane invalidate the view
    seed=0,
)
_CS = np.array(list(itertools.product([-1.0, 1.0], repeat=3)))       # (8,3) corner sign patterns
_PRIOR_S = np.array([0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.2])             # prior scales for x


def _rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def _project_bounds(c, R, d, Rcw, tcw, fx, fy, cx, cy, W, H, near):
    """Axis-aligned 2D bounds (clipped to the image) of the 8 projected box corners, for M views at once.
    Rcw (M,3,3), tcw (M,3): p_cam = Rcw p + tcw (p in the recentred world).  Returns (M,4) x1,y1,x2,y2 and ok (M,)."""
    corners = c + (_CS * d / 2.0) @ R.T
    pc = np.einsum("mij,kj->mki", Rcw, corners) + tcw[:, None, :]
    z = pc[..., 2]
    ok = (z > near).all(1)
    zc = np.maximum(z, near)
    u = fx[:, None] * pc[..., 0] / zc + cx[:, None]
    v = fy[:, None] * pc[..., 1] / zc + cy[:, None]
    pred = np.stack([np.clip(u.min(1), 0, W), np.clip(v.min(1), 0, H),
                     np.clip(u.max(1), 0, W), np.clip(v.max(1), 0, H)], 1)
    return pred, ok


def _point_dist(P, c, R, d):
    """Unsigned distance from points to the box surface (outside: to the box; inside: to the nearest face)."""
    r = np.abs((P - c) @ R) - d / 2.0
    rm = r.max(1)
    return np.where(rm > 0, np.linalg.norm(np.maximum(r, 0.0), axis=1), -rm)


def _huber(s, delta, on):
    """rho(s) for s = ||r||^2 and the IRLS weight rho'(s)."""
    if not on:
        return s, np.ones_like(s)
    a = np.sqrt(s)
    big = a > delta
    return np.where(big, 2 * delta * a - delta ** 2, s), np.where(big, delta / np.maximum(a, 1e-12), 1.0)


def _unchanged(box, iterations=0):
    return dict(center=np.array(box["center"], float).copy(), size=np.array(box["size"], float).copy(),
                R=np.array(box["R"], float).copy(), cost_before=0.0, cost_after=0.0, iterations=iterations)


def _refine(box, views, points, use_2d, use_points, use_weights, robust, lam, prior_w):
    hp = _HP
    c0 = np.array(box["center"], float).reshape(3)
    d0 = np.array(box["size"], float).reshape(3)
    R0 = np.array(box["R"], float).reshape(3, 3)
    if not (np.isfinite(c0).all() and np.isfinite(d0).all() and np.isfinite(R0).all()):
        return _unchanged(box)
    d0 = np.maximum(d0, 1e-3)
    rng = np.random.default_rng(hp["seed"])

    # ------------------------------------------------------------------ views -> arrays (relative to c0)
    Rcw, tcw, fx, fy, cx, cy, b2, wv, sizes = [], [], [], [], [], [], [], [], []
    if use_2d and views is not None and len(views) > 0:
        idx = np.unique(np.linspace(0, len(views) - 1, min(len(views), hp["max_views"])).round().astype(int))
        for i in idx:
            v = views[int(i)]
            K = np.asarray(v["K"], float).reshape(3, 3)
            T = np.asarray(v["T_world_cam"], float).reshape(4, 4)
            b = np.asarray(v["box2d"], float).reshape(4)
            wh = np.asarray(v.get("image_size", (2 * K[0, 2], 2 * K[1, 2])), float).reshape(2)
            w = float(v.get("weight", 1.0)) if use_weights else 1.0
            if not (np.isfinite(K).all() and np.isfinite(T).all() and np.isfinite(b).all() and np.isfinite(wh).all()
                    and np.isfinite(w) and w > 0 and b[2] > b[0] and b[3] > b[1]):
                continue                                          # unusable view: skip it, never crash
            R_cw = T[:3, :3].T
            Rcw.append(R_cw); tcw.append(R_cw @ (c0 - T[:3, 3]))
            fx.append(K[0, 0]); fy.append(K[1, 1]); cx.append(K[0, 2]); cy.append(K[1, 2])
            b2.append(b); wv.append(w); sizes.append(wh)
    M = len(wv)
    use_rp = M > 0
    Rcw = np.array(Rcw).reshape(M, 3, 3); tcw = np.array(tcw).reshape(M, 3)
    fx, fy, cx, cy = (np.array(a, float) for a in (fx, fy, cx, cy))
    b2 = np.array(b2, float).reshape(M, 4); wv = np.array(wv, float); sizes = np.array(sizes, float).reshape(M, 2)
    if M:
        wv = wv / wv.mean()                                        # mean 1
    scale = hp["sig_px"] * np.maximum(np.stack([b2[:, 2] - b2[:, 0], b2[:, 3] - b2[:, 1]] * 2, 1), 8.0) if M else np.zeros((0, 4))

    # ------------------------------------------------------------------ points -> array (relative to c0), near the box only
    P = np.zeros((0, 3))
    if use_points and points is not None:
        P = np.asarray(points, float).reshape(-1, 3)
        P = P[np.isfinite(P).all(1)] - c0
        if len(P):
            P = P[np.all(np.abs(P @ R0) <= d0 * hp["PT_INFLATE"] / 2.0 + hp["PT_MARGIN"], 1)]
        if len(P) > hp["max_points"]:
            P = P[np.sort(rng.choice(len(P), hp["max_points"], replace=False))]
    N = len(P)
    use_pt = N > 0

    if not (use_rp or use_pt):
        return _unchanged(box)                                     # nothing to optimise (e.g. use_2d=False and use_points=False)

    gw_f = wv.copy()
    gw_p = np.full(N, lam * (wv.sum() if M else 1.0) / max(N, 1))
    lo = np.maximum(-np.log(hp["max_scale"]), np.log(hp["min_extent"] / d0))
    hi = np.full(3, np.log(hp["max_scale"]))
    sq_pri = np.sqrt(max(prior_w, 0.0))

    def clamp(x):
        x = x.copy()
        x[:3] = np.clip(x[:3], -hp["max_shift"], hp["max_shift"])
        x[3:6] = np.clip(x[3:6], lo, hi)
        return x

    def evaluate(x):
        c, d, R = x[:3], d0 * np.exp(x[3:6]), R0 @ _rot_z(x[6])
        if use_rp:
            pred, ok = _project_bounds(c, R, d, Rcw, tcw, fx, fy, cx, cy, sizes[:, 0], sizes[:, 1], hp["near"])
            # penalise only when the projection does NOT contain the detection on that side
            e = np.stack([pred[:, 0] - b2[:, 0], b2[:, 2] - pred[:, 2], pred[:, 1] - b2[:, 1], b2[:, 3] - pred[:, 3]], 1)
            e = np.maximum(e, 0.0)
            rr = e / scale * ok[:, None]
            rho_f, k_f = _huber((rr ** 2).sum(1), hp["huber_px"], robust)
        else:
            rr = np.zeros((0, 4)); rho_f = k_f = np.zeros(0)
        if use_pt:
            rp = _point_dist(P, c, R, d) / hp["sig_pt"]
            rho_p, k_p = _huber(rp ** 2, hp["huber_pt"], robust)
        else:
            rp = np.zeros(0); rho_p = k_p = np.zeros(0)
        pri = x / _PRIOR_S * sq_pri
        cost = float((gw_f * rho_f).sum() + (gw_p * rho_p).sum() + (pri ** 2).sum())
        vec = np.concatenate([rr.ravel(), rp, pri])
        w = np.concatenate([np.repeat(gw_f * k_f, 4), gw_p * k_p, np.ones(7)])
        return cost, vec, w

    x = np.zeros(7)
    cost, vec, w = evaluate(x)
    cost_before, mu, iters = cost, hp["mu0"], 0
    for it in range(hp["iters"]):
        J = np.empty((len(vec), 7))
        for i in range(7):                                         # forward finite differences
            xp = x.copy(); xp[i] += 1e-3
            J[:, i] = (evaluate(xp)[1] - vec) / 1e-3
        A = J.T @ (w[:, None] * J)
        g = J.T @ (w * vec)
        improved, step = False, np.zeros(7)
        for _ in range(10):                                        # LM damping loop
            try:
                step = -np.linalg.solve(A + mu * np.diag(np.maximum(np.diag(A), 1e-6)), g)
            except np.linalg.LinAlgError:
                mu *= 10
                continue
            xn = clamp(x + step)
            cn, vn, wn = evaluate(xn)
            if cn < cost - 1e-10 * max(1.0, cost):
                x, cost, vec, w, mu, improved = xn, cn, vn, wn, max(mu / 3, 1e-9), True
                break
            mu *= 5
        iters = it + 1
        if not improved or np.linalg.norm(step) < 1e-6:
            break
    return dict(center=c0 + x[:3], size=d0 * np.exp(x[3:6]), R=R0 @ _rot_z(x[6]),
                cost_before=cost_before, cost_after=float(cost), iterations=iters)


def refine_box(box, views, points=None, use_2d=True, use_points=True,
               use_weights=True, robust=True, lam=1.0, prior_w=0.0):
    """Refine one box from several views and (optionally) nearby 3D points. See the module docstring."""
    return _refine(box, views, points, use_2d, use_points, use_weights, robust, lam, prior_w)


# ====================================================================================================== self-test
def _look_at(pos, target):
    f = target - pos
    f = f / np.linalg.norm(f)
    right = np.cross(f, [0, 0, 1.0]); right /= np.linalg.norm(right)
    return np.stack([right, np.cross(f, right), f], 1)             # columns: camera x (right), y (down), z (forward)


def _render_depth(boxes, R_wc, t_wc, K, W, H, dw=256, dh=192):
    """z-depth map (m) of oriented boxes by ray casting; 0 where nothing is hit."""
    sx, sy = dw / W, dh / H
    fx, fy, cx, cy = K[0, 0] * sx, K[1, 1] * sy, (K[0, 2] + 0.5) * sx - 0.5, (K[1, 2] + 0.5) * sy - 0.5
    vv, uu = np.mgrid[0:dh, 0:dw]
    rays = np.stack([(uu - cx) / fx, (vv - cy) / fy, np.ones_like(uu, float)], -1).reshape(-1, 3) @ R_wc.T
    best = np.full(len(rays), np.inf)
    for c, R, d in boxes:
        o_l, r_l = (t_wc - c) @ R, rays @ R
        with np.errstate(divide="ignore", invalid="ignore"):
            t1, t2 = (-d / 2 - o_l) / r_l, (d / 2 - o_l) / r_l
        tn, tf = np.nanmax(np.minimum(t1, t2), 1), np.nanmin(np.maximum(t1, t2), 1)
        hit = (tn <= tf) & (tn > 0.05)
        best = np.where(hit & (tn < best), tn, best)
    return np.where(np.isfinite(best), best, 0.0).reshape(dh, dw), (fx, fy, cx, cy)


def _depth_to_points(dep, intr, R_wc, t_wc):
    fx, fy, cx, cy = intr
    vv, uu = np.nonzero(dep > 0)
    z = dep[vv, uu]
    pc = np.stack([(uu - cx) / fx * z, (vv - cy) / fy * z, z], 1)
    return pc @ R_wc.T + t_wc


def _iou_gravity(b1, b2):
    """Exact 3D IoU of two z-up boxes (footprint polygon clipping x height overlap). Inputs are dicts center/size/R."""
    def foot(b):
        c, d, R = np.asarray(b["center"]), np.asarray(b["size"]), np.asarray(b["R"])
        sg = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * d[:2] / 2
        return c[:2] + sg @ R[:2, :2].T
    def clip(subject, clipper):
        out = list(subject)
        for i in range(len(clipper)):
            a, b = clipper[i], clipper[(i + 1) % len(clipper)]
            inp, out = out, []
            side = lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
            for j in range(len(inp)):
                p, q = inp[j], inp[(j + 1) % len(inp)]
                sp, sq = side(p), side(q)
                if sp >= 0:
                    out.append(p)
                if (sp >= 0) != (sq >= 0):
                    out.append(p + (q - p) * (sp / (sp - sq)))
            if not out:
                return 0.0
        P = np.array(out)
        return 0.5 * abs(np.dot(P[:, 0], np.roll(P[:, 1], -1)) - np.dot(P[:, 1], np.roll(P[:, 0], -1)))
    p1, p2 = foot(b1), foot(b2)
    inter_xy = clip(p1, p2)
    z1, z2 = np.asarray(b1["center"])[2], np.asarray(b2["center"])[2]
    h1, h2 = b1["size"][2], b2["size"][2]
    ov = max(0.0, min(z1 + h1 / 2, z2 + h2 / 2) - max(z1 - h1 / 2, z2 - h2 / 2))
    inter = inter_xy * ov
    v1, v2 = np.prod(b1["size"]), np.prod(b2["size"])
    return float(inter / (v1 + v2 - inter))


def _make_scene(seed, n_views=30, size_bias=1.2, tight=0.85, offset=(300.0, -120.0, 0.45)):
    """One object (+ a neighbour as outlier source) seen from n_views. 2D boxes are `tight` x the projected 3D box
    (real OWLv2 boxes are tighter than the projected corner bounds); detections' 3D boxes have a size bias."""
    rng = np.random.default_rng(seed)
    W = H = 960
    K = np.array([[800.0 * W / 1024, 0, 512 * W / 1024], [0, 800.0 * H / 768, 384 * H / 768], [0, 0, 1]])
    gt = dict(center=np.array(offset, float), size=np.array([0.6, 0.4, 0.5]), R=_rot_z(0.5))
    other = (gt["center"] + np.array([0.9, 0.5, 0.0]), _rot_z(1.2), np.array([0.5, 0.5, 0.9]))
    views, pts, dets = [], [], []
    for _ in range(n_views):
        ang = rng.uniform(-1.2, 1.2) + 0.3
        pos = gt["center"] + np.array([np.cos(ang), np.sin(ang), 0.0]) * rng.uniform(1.8, 3.2) + np.array([0, 0, rng.uniform(0.3, 1.0)])
        Rwc = _look_at(pos, gt["center"] + np.array([0, 0, 0.1]))
        T = np.eye(4); T[:3, :3] = Rwc; T[:3, 3] = pos
        Rcw = Rwc.T; tcw = Rcw @ (gt["center"] - pos)
        pb, _ = _project_bounds(np.zeros(3), gt["R"], gt["size"], Rcw[None], tcw[None], K[:1, 0], K[1:2, 1], K[:1, 2], K[1:2, 2], W, H, 0.05)
        x1, y1, x2, y2 = pb[0]; w, h = x2 - x1, y2 - y1
        box2d = np.array([x1 + (1 - tight) * w / 2, y1 + (1 - tight) * h / 2, x2 - (1 - tight) * w / 2, y2 - (1 - tight) * h / 2])
        box2d = box2d + rng.normal(0, 0.02, 4) * np.array([w, h, w, h])        # detector jitter
        views.append(dict(K=K, T_world_cam=T, box2d=box2d, image_size=(W, H), weight=float(rng.uniform(0.5, 2.0))))
        dep, intr = _render_depth([(gt["center"], gt["R"], gt["size"]), other], Rwc, pos, K, W, H)
        pts.append(_depth_to_points(dep, intr, Rwc, pos))
        dets.append(dict(c=gt["center"] + rng.normal(0, 0.05, 3), yaw=0.5 + rng.normal(0, 0.15),
                         d=gt["size"] * size_bias * np.exp(rng.normal(0, 0.08, 3))))
    w = np.array([v["weight"] for v in views])
    init = dict(center=np.average([d["c"] for d in dets], 0, w), size=np.average([d["d"] for d in dets], 0, w),
                R=_rot_z(np.average([d["yaw"] for d in dets], weights=w)))
    pts = np.concatenate(pts)
    near = np.linalg.norm(pts - init["center"], axis=1) < 0.5 * np.linalg.norm(init["size"]) * 1.5 + 0.3     # "points near the object"
    return gt, init, views, pts[near]


def _self_test():
    ok_all = True

    def check(name, cond, info=""):
        nonlocal ok_all
        ok_all &= bool(cond)
        print(f"  [{'PASS' if cond else 'FAIL'}] {name} {info}")

    vol = lambda b: float(np.prod(b["size"]))
    print("refine_boxes self-test (fake scene, 2D boxes = 85 % of the projected 3D box)")

    # --- contract
    gt, init, views, pts = _make_scene(0)
    r = refine_box(init, views, pts, use_2d=False, use_points=False)
    check("use_2d=False & use_points=False returns the input box unchanged",
          np.array_equal(r["center"], init["center"]) and np.array_equal(r["size"], init["size"]) and np.array_equal(r["R"], init["R"]) and r["iterations"] == 0)
    bad = [dict(K=np.eye(3), T_world_cam=np.eye(4), box2d=(np.nan,) * 4, image_size=(10, 10), weight=1.0)]
    cases = {"views=[], points=None": (init, [], None), "views=None, points=None": (init, None, None), "empty points array": (init, [], np.zeros((0, 3))),
             "points only": (init, [], pts), "views only": (init, views, None), "NaN view": (init, bad, None),
             "NaN points": (init, views, np.full((5, 3), np.nan)), "single point": (init, [], pts[:1])}
    crashed = []
    for name, (b, v, p) in cases.items():
        try:
            o = refine_box(b, v, p)
            assert np.isfinite(o["center"]).all() and np.isfinite(o["size"]).all() and np.isfinite(o["R"]).all() and set(o) >= {"center", "size", "R", "cost_before", "cost_after", "iterations"}
        except Exception as e:                                     # noqa: BLE001
            crashed.append(f"{name}: {e!r}")
    check("never crashes on empty / missing / NaN views and points", not crashed, "; ".join(crashed))
    for kw in [dict(), dict(use_weights=False), dict(robust=False), dict(use_2d=False), dict(use_points=False), dict(lam=3.0), dict(prior_w=1.0)]:
        o = refine_box(init, views, pts, **kw)
        if o["cost_after"] > o["cost_before"] + 1e-9:
            check(f"LM never increases the cost {kw}", False)
            break
    else:
        check("LM never increases the cost (all option combinations)", True)

    # --- far from the origin == at the origin
    g2, i2, v2, p2 = _make_scene(0, offset=(0.0, 0.0, 0.45))
    a, b = refine_box(init, views, pts), refine_box(i2, v2, p2)
    ia, ib = _iou_gravity(gt, a), _iou_gravity(g2, b)
    check("same result 300 m from the origin as at the origin", abs(ia - ib) < 0.02, f"(IoU with GT {ia:.3f} vs {ib:.3f})")

    # --- accuracy, and the 2D term must not shrink the box
    rows = []
    for seed in range(6):
        gt, init, views, pts = _make_scene(seed)                                   # biased init (x1.2 per side) + tight 2D boxes
        full = refine_box(init, views, pts)
        only2d = refine_box(init, views, None, use_points=False)
        gt1, init1, views1, _ = _make_scene(seed, size_bias=1.0)                   # init ALREADY correct in size: nothing should shrink
        o2d = refine_box(init1, views1, None, use_points=False)
        rows.append(dict(iou_init=_iou_gravity(gt, init), iou_full=_iou_gravity(gt, full),
                         vol_2d_biased=vol(only2d) / vol(init), vol_2d_correct=vol(o2d) / vol(init1)))
    m = {k: float(np.mean([r[k] for r in rows])) for k in rows[0]}
    check("refinement beats the size-biased average", m["iou_full"] > m["iou_init"] + 0.05, f"(IoU with GT {m['iou_init']:.3f} -> {m['iou_full']:.3f})")
    check("2D term alone does NOT shrink a correctly sized box", 0.9 <= m["vol_2d_correct"] <= 1.1, f"(volume x{m['vol_2d_correct']:.3f})")
    check("2D term alone does not shrink a too-large box either", m["vol_2d_biased"] >= 0.9, f"(volume x{m['vol_2d_biased']:.3f})")

    # --- prior
    gt, init, views, pts = _make_scene(1)
    stiff = refine_box(init, views, pts, prior_w=1e4)
    check("large prior_w keeps the box at the input", abs(vol(stiff) / vol(init) - 1) < 0.02 and np.linalg.norm(stiff["center"] - init["center"]) < 0.02,
          f"(volume x{vol(stiff) / vol(init):.3f})")

    print("\nALL PASS" if ok_all else "\nSOME TESTS FAILED")
    return ok_all


if __name__ == "__main__":
    sys.exit(0 if _self_test() else 1)
