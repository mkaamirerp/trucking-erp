"""V3 mixed-method DL card detector: the primary card geometry engine (owner instruction 2026-12-08).

Source: the frozen sandbox scripts docs/dl/code/{run,rank,refine2,refine3}.py (handoff a84a8024). Every candidate
parameter and formula is copied from them unchanged: candidate generation (grayscale, LAB A/B, HSV saturation; Otsu both
polarities, Canny, adaptive thresholds; morphology; contours, hulls, approxPolyDP, minAreaRect, and the run.py
full-frame proposal), inside/outside LAB strip features, the first parallel edge refinement (+/-24 px), the V2
endpoint/angle refinement (+/-75 px samples, +/-60 px endpoints, step 4) and the V3 one (+/-175 px samples, +/-160 px
endpoints, step 8), and the rank (wide + 0.4*near + 0.15*old) * sqrt(area). It runs on every photo, on the same 1544
working copy, with no brightness or gamma change. The old HSV/Canny engine is not consulted (rollback switch only:
DL_GEOMETRY_ENGINE=legacy in applicant_dl_opencv).

What replaces the sandbox's last step (refine3: "take the top-ranked box, or the full frame whenever the photo's
ratio is within 0.03 of 1.586") is an evidence check, because on the photo battery that step picked face photos,
the white body of a card under its header band, printed panels, blank licence-shaped frames and a plain rectangle:

  A box is a CARD only if all of these hold (select_card):
    1. card shape: ratio of mean opposite sides 1.46-1.76 (ID-1 card 1.586, about -8%/+11% for camera tilt), every
       corner within 20 degrees of 90, at least 8% of the photo;
    2. edges: inside/outside contrast wide >= 12 (sandbox feature), and each of the four sides is supported along
       its length (>= 60% of its 10 segments show a colour step > 8); one side may be unconfirmed only where it runs
       along the photo border (outside not visible), more than one only for a scan-like box covering >= 90% of the
       photo, and a box touching the border must cover >= 50% of the photo
       (a card cut by the frame fills the frame; a 15% face photo resting on the border is not a card);
    3. print: >= 1% of the inside is printed detail (Canny edges), so blank boards, walls and plain rectangles fail.
  The ranked rows are walked in the sandbox order; the first card is taken. Then the OUTER BOUNDARY rule: if another
  card box holds >= 90% of it, is >= 1.2x larger and the ring between them carries print, the outer box is the card
  (face photo -> whole card; printed panel -> card; white body -> card with its header band). Repeated while it holds.
  FULL FRAME needs the photo's ratio within 0.03 of 1.586 (the sandbox priority tolerance) AND print in each of
  its four quarters, and then is used only (a) when no card box exists at all, or (b) for a flat scan: the card box
  already covers >= 80% of the photo, its ratio is off 1.586 by more than the frame's plus 0.05, and the margin
  between them carries print (the white body under a header band). Ratio alone never accepts a photo.
  Nothing passes -> no card (existing honest failure and retry).

CARD-RATIO EDGE SEARCH (owner instruction 2026-12-09, refine_to_card_ratio): a chosen box more than 3.5% off 1.586 has
usually stopped on strong print (the barcode of a licence back) because the real card edge against a light background is
faint. Search outward, on the pair of sides that is too close together, for a faint but continuous edge. The box moves
only when such an edge exists and brings the ratio back within 4%; it is never stretched by arithmetic alone.
DL_RATIO_REFINE=0 turns it off.
"""
from __future__ import annotations

import os
import time
from typing import Any, Optional

import cv2
import numpy as np

MIXED_VERSION = "2026-12-09-v3-primary-2"
DL_ASPECT_SANDBOX = 1.586  # the sandbox constant (kept as written there)

# Card evidence (select_card). Measured on the 2026-12-08 battery; see docs/dl/README.md section 7.
CARD_RATIO = (1.46, 1.76)
CARD_MAX_ANGLE_ERROR = 20.0
CARD_MIN_AREA = 0.08
CARD_MIN_WIDE = 12.0
EDGE_SEGMENT_STEP = 8.0
EDGE_MIN_SUPPORTED = 0.6
BORDER_COVERAGE = 0.5  # side whose outside strip is < 50% inside the photo = side on the photo border
BORDER_MIN_AREA = 0.5
BORDER_SCAN_AREA = 0.9  # flat scan with a thin margin: sides on the photo border cannot show an outside
PRINT_MIN = 0.01
OUTER_CONTAIN = 0.9
OUTER_GROWTH = 1.2
OUTER_RING_PRINT = 0.01
FULL_FRAME_TOL = 0.03
SCAN_BOX_MIN_AREA = 0.8
SCAN_RATIO_MARGIN = 0.05

# Card-ratio edge search (refine_to_card_ratio).
REFINE_TRIGGER = 0.035  # ratio error that starts the search (same as the old engine)
REFINE_ACCEPT = 0.04  # the moved box must be this close to 1.586
REFINE_REACH = (0.5, 1.6)  # search window outward, as multiples of the missing length
REFINE_MIN_STEP = 4.0  # median LAB step of the faint edge
REFINE_MIN_CONTINUITY = 0.75  # share of the side showing the step, all in the same colour direction


# ---------------------------------------------------------------- frozen sandbox functions (run.py)

def _order(q) -> np.ndarray:
    q = np.asarray(q, np.float32).reshape(4, 2)
    cen = q.mean(0)
    return q[np.argsort(np.arctan2(q[:, 1] - cen[1], q[:, 0] - cen[0]))]


def polygon_iou(q, r) -> float:
    a = abs(cv2.contourArea(q))
    b = abs(cv2.contourArea(r))
    v, _ = cv2.intersectConvexConvex(q, r)
    return float(v / max(a + b - v, 1))


def _geom(q, w, h):
    if not cv2.isContourConvex(q):
        return None
    lengths = np.linalg.norm(np.roll(q, -1, axis=0) - q, axis=1)
    m = (lengths + np.roll(lengths, 2)) / 2
    ratio = max(m[:2]) / max(1, min(m[:2]))
    area = cv2.contourArea(q) / (w * h)
    if not (0.035 < area <= 1.001 and 1.12 < ratio < 2.35 and min(lengths) > 75):
        return None
    v = np.roll(q, -1, axis=0) - q
    ang = np.abs(np.sum(v * np.roll(v, 1, axis=0), axis=1) / (lengths * np.roll(lengths, 1)))
    if max(ang) > 0.65:
        return None
    return ratio, area, float(np.mean(ang))


def _generate(a):
    h, w = a.shape[:2]
    gray = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
    lab = cv2.cvtColor(a, cv2.COLOR_BGR2LAB)
    hsv = cv2.cvtColor(a, cv2.COLOR_BGR2HSV)
    ys = [gray, lab[:, :, 1], lab[:, :, 2], hsv[:, :, 1]]
    out: list[tuple[np.ndarray, str]] = []

    def add(mask, name):
        cs, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for cc in sorted(cs, key=cv2.contourArea, reverse=True)[:8]:
            if cv2.contourArea(cc) < 0.025 * w * h:
                break
            for contour in [cc, cv2.convexHull(cc)]:
                per = cv2.arcLength(contour, True)
                for ep in [0.012, 0.02, 0.035, 0.05]:
                    pp = cv2.approxPolyDP(contour, ep * per, True)
                    if len(pp) == 4:
                        q = _order(pp)
                        g = _geom(q, w, h)
                        if g and not any(polygon_iou(q, old[0]) > 0.985 for old in out):
                            out.append((q, name))
                        break
            if cv2.contourArea(cc) > 0.08 * w * h:
                q = _order(cv2.boxPoints(cv2.minAreaRect(cc)))
                g = _geom(q, w, h)
                if g and not any(polygon_iou(q, old[0]) > 0.985 for old in out):
                    out.append((q, name + " box"))

    for j, y in enumerate(ys):
        for k in [5, 15, 31]:
            b = cv2.GaussianBlur(y, (k, k), 0)
            _, m = cv2.threshold(b, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            for inv in [False, True]:
                mm = 255 - m if inv else m
                for sz in [9, 25]:
                    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (sz, sz))
                    z = cv2.morphologyEx(mm, cv2.MORPH_CLOSE, ker)
                    z = cv2.morphologyEx(z, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
                    add(z, f"otsu{j}/{k}/{sz}/{inv}")
        for k in [5, 11, 21]:
            b = cv2.GaussianBlur(y, (k, k), 0)
            for lo, hi in [(10, 30), (25, 75), (50, 150)]:
                z = cv2.Canny(b, lo, hi)
                z = cv2.morphologyEx(z, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
                add(z, f"edge{j}/{k}/{lo}")
    for bs in [31, 81, 151]:
        for sign in [cv2.THRESH_BINARY, cv2.THRESH_BINARY_INV]:
            z = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, sign, bs, 5)
            z = cv2.morphologyEx(z, cv2.MORPH_CLOSE, np.ones((21, 21), np.uint8))
            add(z, f"adaptive/{bs}/{sign}")
    if abs(max(w, h) / min(w, h) - DL_ASPECT_SANDBOX) < 0.05:  # run.py: full-frame proposal (absolute ratio difference)
        out.append((_order([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]]), "full-frame"))
    return out, lab


def _samples(lab, q, dist):
    cen = q.mean(0)
    A = q
    B = np.roll(q, -1, axis=0)
    v = B - A
    norm = np.stack([-v[:, 1], v[:, 0]], axis=1) / np.linalg.norm(v, axis=1)[:, None]
    mid = (A + B) / 2
    norm *= np.sign(np.sum((cen - mid) * norm, axis=1))[:, None]
    t = np.linspace(0.06, 0.94, 100)
    P = A[:, None, :] + v[:, None, :] * t[None, :, None]
    X = P[:, :, None, :] + norm[:, None, None, :] * np.array(dist)[None, None, :, None]
    h, w = lab.shape[:2]
    valid = (X[..., 0] >= 0) & (X[..., 0] < w - 1) & (X[..., 1] >= 0) & (X[..., 1] < h - 1)
    val = cv2.remap(
        lab, X[..., 0].reshape(4, -1).astype(np.float32), X[..., 1].reshape(4, -1).astype(np.float32),
        cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE,
    ).reshape(4, 100, len(dist), 3).astype(np.float32)
    return val, valid


def _score(lab, q) -> float:
    h, w = lab.shape[:2]
    g = _geom(q, w, h)
    if g is None:
        return -1.0
    ratio, area, ang = g
    if area > 0.97 and abs(ratio - DL_ASPECT_SANDBOX) < 0.05:
        return 55.0
    z, valid = _samples(lab, q, [-24, -14, -7, -3, 3, 7, 14, 24])
    weights = np.array([0.65, 1, 1])
    d = np.linalg.norm((z[:, :, 4:, :] - z[:, :, :4, :][:, :, ::-1, :]) * weights, axis=3)
    near = np.mean(d[:, :, :2], axis=2)
    far = np.mean(d[:, :, 2:], axis=2)
    edge = np.percentile(near, 35, axis=1)
    surface = np.percentile(far, 40, axis=1)
    med = np.median(z[:, :, 4:, :], axis=(1, 2)) - np.median(z[:, :, :4, :], axis=(1, 2))
    consistent = np.linalg.norm(med * weights, axis=1)
    e = 0.45 * edge + 0.30 * surface + 0.25 * consistent
    coverage = valid.mean(axis=(1, 2))
    e *= np.clip(coverage * 1.5, 0, 1)
    s = 0.5 * np.mean(e) + 0.30 * np.percentile(e, 25) + 0.20 * np.min(e) - 5 * abs(np.log(ratio / DL_ASPECT_SANDBOX)) - 3 * ang
    return float(s)


def _cross(u, v):
    return u[0] * v[1] - u[1] * v[0]


def _remap(lab, x):
    return cv2.remap(
        lab, x[:, :, 0].astype(np.float32), x[:, :, 1].astype(np.float32), cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    ).astype(np.float32)


def _intersect_lines(lines, q):
    pts = []
    for i in range(4):
        a, u = lines[i - 1]
        b, v = lines[i]
        den = _cross(u, v)
        if abs(den) < 1e-5:
            return q
        pts.append(a + _cross(b - a, v) / den * u)
    return _order(pts)


def _refine_parallel(lab, q):
    cen = q.mean(0)
    ls = []
    for a, b in zip(q, np.roll(q, -1, axis=0)):
        v = b - a
        length = np.linalg.norm(v)
        t = v / length
        n = np.array([-t[1], t[0]])
        n *= np.sign(np.dot(n, cen - (a + b) / 2))
        p = a + np.linspace(0.10, 0.90, 90)[:, None] * v
        offsets = np.arange(-24, 25, 2)
        x = p[:, None, :] + offsets[None, :, None] * n
        d = np.linalg.norm((_remap(lab, x + 4 * n) - _remap(lab, x - 4 * n)) * np.array([0.65, 1, 1]), axis=2)
        s = np.percentile(d, 35, axis=0) - 0.055 * abs(offsets)
        off = offsets[np.argmax(s)]
        ls.append((a + off * n, v))
    return _intersect_lines(ls, q)


# ---------------------------------------------------------------- frozen sandbox functions (rank.py)

def _features(lab, q) -> dict[str, float]:
    h, w = lab.shape[:2]
    ratio, area, ang = _geom(q, w, h)
    z, valid = _samples(lab, q, [-44, -30, -20, -12, -6, -3, 3, 6, 12, 20, 30, 44])
    i = z[:, :, 6:, :]
    o = z[:, :, :6, :]
    iwide = i[:, :, 2:, :].mean(2)
    owide = o[:, :, :4, :].mean(2)
    delta = (iwide - owide).reshape(4, 10, 10, 3).mean(2)
    d = delta.mean(1)
    wgt = np.array([0.45, 1.5, 1.5])
    seg = np.linalg.norm(delta * wgt, axis=2)
    med = np.linalg.norm(d * wgt, axis=1)
    cons = np.linalg.norm(d * wgt, axis=1) / (np.mean(seg, axis=1) + 0.1)
    near = np.linalg.norm((i[:, :, :2, :].mean(2) - o[:, :, -2:, :].mean(2)) * np.array([0.5, 1, 1]), axis=2)
    near = np.percentile(near, 35, axis=1)
    contrast = 0.6 * np.percentile(seg, 40, axis=1) + 0.4 * med
    coverage = valid.mean(axis=(1, 2))
    contrast *= np.clip(coverage * 1.5, 0, 1)

    def agg(e):
        return 0.5 * np.mean(e) + 0.3 * np.percentile(e, 25) + 0.2 * np.min(e)

    f = {
        "ratio": ratio, "area": area, "angle": ang, "old": _score(lab, q), "wide": agg(contrast),
        "near": agg(near), "cons": np.mean(cons), "coverage": np.min(coverage),
    }
    return {k: float(v) for k, v in f.items()}


# ---------------------------------------------------------------- frozen sandbox functions (refine2.py / refine3.py)

def _edgefit(lab, q, sample_px: int, endpoint_px: int, step: int):
    cen = q.mean(0)
    lines = []
    t = np.linspace(0.08, 0.92, 80)
    offsets = np.arange(-sample_px, sample_px + 1, 2, dtype=np.float32)
    ds = np.arange(-endpoint_px, endpoint_px + 1, step)
    aa, bb = np.meshgrid(ds, ds)
    aa = aa.ravel()
    bb = bb.ravel()
    idx = np.clip(np.rint((aa[:, None] * (1 - t) + bb[:, None] * t + sample_px) / 2).astype(int), 0, len(offsets) - 1)
    for a, b in zip(q, np.roll(q, -1, axis=0)):
        v = b - a
        L = np.linalg.norm(v)
        n = np.array([-v[1], v[0]]) / L
        n *= np.sign(np.dot(n, cen - (a + b) / 2))
        p = a + t[:, None] * v
        x = p[:, None, :] + offsets[None, :, None] * n
        d = np.linalg.norm((_remap(lab, x + 4 * n) - _remap(lab, x - 4 * n)) * [0.65, 1.4, 1.4], axis=2)
        broad = np.linalg.norm((_remap(lab, x + 13 * n) - _remap(lab, x - 13 * n)) * [0.5, 1.4, 1.4], axis=2)
        d = 0.7 * d + 0.3 * broad
        vls = d[np.arange(80)[None, :], idx]
        sc = np.percentile(vls, 35, axis=1) * 0.65 + np.mean(vls, axis=1) * 0.35 - 0.045 * (abs(aa) + abs(bb))
        k = np.argmax(sc)
        a2 = a + aa[k] * n
        b2 = b + bb[k] * n
        lines.append((a2, b2 - a2))
    return _intersect_lines(lines, q)


def _rankval(f) -> float:
    return (f["wide"] + 0.4 * f["near"] + 0.15 * f["old"]) * f["area"] ** 0.5


def _inside(p, w, h) -> bool:
    return bool(_geom(p, w, h)) and p.min() >= -5 and p[:, 0].max() < w + 5 and p[:, 1].max() < h + 5


def v3_candidates(image_bgr: np.ndarray) -> tuple[list[dict[str, Any]], np.ndarray]:
    """Frozen V3 chain (rank.get -> refine2.trial -> refine3.trial) on the working image: every ranked row, best first."""
    h, w = image_bgr.shape[:2]
    cand, lab = _generate(image_bgr)
    rows: list[dict[str, Any]] = []
    for q, n in cand:  # rank.get: each candidate and its parallel refinement
        for p, m in [(q, n), (_refine_parallel(lab, q), n + " refined")]:
            if _geom(p, w, h) is None or np.min(p) < -5 or p[:, 0].max() > w + 5 or p[:, 1].max() > h + 5:
                continue
            if m == "full-frame refined":
                continue
            rows.append(dict(q=p, name=m, **_features(lab, p)))
    for sample_px, endpoint_px, step in ((75, 60, 4), (175, 160, 8)):  # refine2.trial, then refine3.trial
        new = rows[:]
        top: list[dict[str, Any]] = []
        for r in sorted(rows, key=_rankval, reverse=True)[:20]:
            # do not edge-fit the same box again and again
            if not any(polygon_iou(_order(r["q"]), _order(u["q"])) > 0.985 for u in top):
                top.append(r)
        for r in top:
            p = _edgefit(lab, np.float32(r["q"]), sample_px, endpoint_px, step)
            if _inside(p, w, h):
                new.append(dict(q=p, name=r["name"] + " angular", **_features(lab, p)))
        rows = new
    rows.sort(key=_rankval, reverse=True)
    return rows, lab


def _print_map(image_bgr: np.ndarray) -> np.ndarray:
    g = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    return cv2.Canny(cv2.GaussianBlur(g, (3, 3), 0), 60, 160) > 0


def _poly_mask(shape, q, shrink: float) -> np.ndarray:
    q = _order(q)
    c = q.mean(0)
    q = c + (q - c) * (1.0 - shrink)
    mk = np.zeros(shape[:2], np.uint8)
    cv2.fillConvexPoly(mk, np.round(q).astype(np.int32), 1)
    return mk > 0


def _print_share(pm: np.ndarray, q, shrink: float = 0.06) -> float:
    mk = _poly_mask(pm.shape, q, shrink)
    return float(pm[mk].mean()) if mk.any() else 0.0


def _ring_print(pm: np.ndarray, inner, outer) -> float:
    ring = _poly_mask(pm.shape, outer, 0.03) & ~_poly_mask(pm.shape, inner, -0.04)
    return float(pm[ring].mean()) if ring.sum() > 200 else 0.0


def edge_support(lab, q) -> dict[str, np.ndarray]:
    """Per side: share of its 10 segments with a wide inside/outside colour step (rank.features' segment step), and
    how much of its outside strip lies inside the photo."""
    q = _order(q)
    z, valid = _samples(lab, q, [-44, -30, -20, -12, -6, -3, 3, 6, 12, 20, 30, 44])
    iwide = z[:, :, 6:, :][:, :, 2:, :].mean(2)
    owide = z[:, :, :6, :][:, :, :4, :].mean(2)
    delta = (iwide - owide).reshape(4, 10, 10, 3).mean(2)
    seg = np.linalg.norm(delta * np.array([0.45, 1.5, 1.5]), axis=2)
    return {"supported": (seg > EDGE_SEGMENT_STEP).mean(1), "outside_coverage": valid[:, :, :6].mean(axis=(1, 2))}


def card_check(r: dict[str, Any], lab: np.ndarray, pm: np.ndarray) -> str:
    """'ok' or the first failed evidence (cheap checks first)."""
    if r["name"] == "full-frame":
        return "full_frame"
    if not CARD_RATIO[0] <= r["ratio"] <= CARD_RATIO[1]:
        return "ratio"
    if r["area"] < CARD_MIN_AREA:
        return "small"
    if max(abs(a - 90.0) for a in corner_angles(r["q"])) > CARD_MAX_ANGLE_ERROR:
        return "angle"
    if r["wide"] < CARD_MIN_WIDE:
        return "weak_edges"
    es = edge_support(lab, r["q"])
    sup = es["supported"] >= EDGE_MIN_SUPPORTED
    border = es["outside_coverage"] < BORDER_COVERAGE
    unconfirmed_border = int((~sup & border).sum())
    if (~sup & ~border).any() or (unconfirmed_border > 1 and r["area"] < BORDER_SCAN_AREA):
        return "edge_support"
    if border.any() and r["area"] < BORDER_MIN_AREA:
        return "small_at_border"
    if _print_share(pm, r["q"]) < PRINT_MIN:
        return "no_print"
    return "ok"


def _frame_has_print(pm: np.ndarray) -> bool:
    h, w = pm.shape[:2]
    quarters = [pm[:h // 2, :w // 2], pm[:h // 2, w // 2:], pm[h // 2:, :w // 2], pm[h // 2:, w // 2:]]
    return all(float(x.mean()) >= PRINT_MIN for x in quarters)


def select_card(rows: list[dict[str, Any]], image_bgr: np.ndarray, lab: np.ndarray) -> tuple[Optional[dict[str, Any]], dict[str, Any]]:
    """Evidence-based choice among the ranked V3 rows (best rankval first). Returns (card or None, info)."""
    h, w = image_bgr.shape[:2]
    pm = _print_map(image_bgr)
    cache: dict[int, str] = {}
    rejected: dict[str, int] = {}

    def check(k: int) -> str:
        if k not in cache:
            cache[k] = card_check(rows[k], lab, pm)
            rejected[cache[k]] = rejected.get(cache[k], 0) + 1
        return cache[k]

    best_k = next((k for k in range(len(rows)) if check(k) == "ok"), None)
    path: list[str] = []
    if best_k is not None:
        path.append("ranked")
        for _ in range(4):
            b = rows[best_k]
            outer = next(
                (
                    k for k, y in enumerate(rows)
                    if y["name"] != "full-frame"
                    and y["area"] >= OUTER_GROWTH * b["area"]
                    and containment(b["q"], y["q"]) >= OUTER_CONTAIN
                    and check(k) == "ok"
                    and _ring_print(pm, b["q"], y["q"]) >= OUTER_RING_PRINT
                ),
                None,
            )
            if outer is None:
                break
            best_k = outer
            path.append("outer_boundary")
    best = rows[best_k] if best_k is not None else None
    ff = next((r for r in rows if r["name"] == "full-frame"), None)
    frame_ratio = max(w, h) / max(1, min(w, h))
    frame_ok = ff is not None and abs(frame_ratio - DL_ASPECT_SANDBOX) < FULL_FRAME_TOL and _frame_has_print(pm)
    if frame_ok and best is None:
        best = ff
        path.append("full_frame")
    elif (
        frame_ok
        and best["area"] >= SCAN_BOX_MIN_AREA
        and abs(best["ratio"] - DL_ASPECT_SANDBOX) > abs(frame_ratio - DL_ASPECT_SANDBOX) + SCAN_RATIO_MARGIN
        and _ring_print(pm, best["q"], ff["q"]) >= OUTER_RING_PRINT
    ):
        best = ff  # flat scan: the photo is the card; the box inside it is a printed band (e.g. body under the header)
        path.append("full_frame_scan")
    rejected.pop("ok", None)
    return best, {"selection_path": path, "rejected": rejected}


def _outer_edge(lab: np.ndarray, a, b, outward, deficit: float) -> Optional[tuple[float, np.ndarray, np.ndarray]]:
    """Best continuous edge outside side a-b: (score, new a, new b), or None. Each end moves on its own (tilt)."""
    h, w = lab.shape[:2]
    t = np.linspace(0.08, 0.92, 80)
    p = a + t[:, None] * (b - a)
    reach = np.arange(max(6, int(REFINE_REACH[0] * deficit)), int(REFINE_REACH[1] * deficit) + 1, 2, dtype=np.float32)
    if not len(reach):
        return None
    x = p[:, None, :] + reach[None, :, None] * outward
    # Signed colour step at two widths: a card edge shows at both, a thin line or shadow streak does not.
    steps = [_remap(lab, x - k * outward) - _remap(lab, x + k * outward) for k in (3, 9)]
    seen = (x[..., 0] >= 0) & (x[..., 0] <= w - 1) & (x[..., 1] >= 0) & (x[..., 1] <= h - 1)
    best = None
    tilt = max(4, int(0.25 * deficit))
    for i, da in enumerate(reach):
        for j, db in enumerate(reach):
            if abs(float(da - db)) > tilt:
                continue
            idx = np.clip(np.rint((da + (db - da) * t - reach[0]) / 2).astype(int), 0, len(reach) - 1)
            rows = np.arange(len(t))
            if seen[rows, idx].mean() < 0.9:
                continue
            near, wide = steps[0][rows, idx], steps[1][rows, idx]
            direction = np.median(near, axis=0)
            size = float(np.linalg.norm(direction))
            if size < REFINE_MIN_STEP:
                continue
            u = direction / size
            continuity = float(np.mean((near @ u > REFINE_MIN_STEP / 2) & (wide @ u > REFINE_MIN_STEP / 2)))
            if continuity < REFINE_MIN_CONTINUITY:
                continue
            off = abs((float(da) + float(db)) / 2 - deficit) / deficit
            score = continuity * min(size, 30.0) * (1.0 - 0.5 * min(off, 1.0))
            if best is None or score > best[0]:
                best = (score, a + da * outward, b + db * outward)
    return best


def refine_to_card_ratio(lab: np.ndarray, q) -> Optional[dict[str, Any]]:
    """For a box whose ratio is off the card's: move one side out to a real faint edge. None = keep the box."""
    q = _order(q)
    lengths = np.linalg.norm(np.roll(q, -1, axis=0) - q, axis=1)
    pair = (lengths[0] + lengths[2]) / 2, (lengths[1] + lengths[3]) / 2
    long_len, short_len = max(pair), max(1.0, min(pair))
    ratio = long_len / short_len
    err = abs(ratio - DL_ASPECT_SANDBOX) / DL_ASPECT_SANDBOX
    if err <= REFINE_TRIGGER:
        return None
    long_first = pair[0] >= pair[1]  # sides 0 and 2 are the long ones
    if ratio > DL_ASPECT_SANDBOX:  # short dimension missing: one of the LONG sides has to move out
        deficit, sides = long_len / DL_ASPECT_SANDBOX - short_len, (0, 2) if long_first else (1, 3)
    else:
        deficit, sides = short_len * DL_ASPECT_SANDBOX - long_len, (1, 3) if long_first else (0, 2)
    cen = q.mean(0)
    best = None
    for i in sides:
        j = (i + 1) % 4
        a, b = q[i], q[j]
        v = b - a
        n = np.array([-v[1], v[0]], np.float32) / np.linalg.norm(v)
        if np.dot(n, (a + b) / 2 - cen) < 0:
            n = -n
        found = _outer_edge(lab, a, b, n, float(deficit))
        if found is None:
            continue
        score, a2, b2 = found
        # The two neighbouring sides keep their lines and are extended to meet the new edge.
        lines = [(q[k], q[(k + 1) % 4] - q[k]) for k in range(4)]
        lines[i] = (a2, b2 - a2)
        new = _intersect_lines(lines, q)
        ls = np.linalg.norm(np.roll(new, -1, axis=0) - new, axis=1)
        m = (ls[0] + ls[2]) / 2, (ls[1] + ls[3]) / 2
        new_ratio = float(max(m) / max(1.0, min(m)))
        if abs(new_ratio - DL_ASPECT_SANDBOX) / DL_ASPECT_SANDBOX > REFINE_ACCEPT:
            continue
        if best is None or score > best["score"]:
            best = {"q": new, "ratio": new_ratio, "score": score, "original_ratio": float(ratio)}
    return best


def detect_card(image_bgr: np.ndarray) -> tuple[Optional[dict[str, Any]], dict[str, Any]]:
    """V3 on the working copy: frozen candidate chain, then select_card. Returns (card or None, diagnostics)."""
    t0 = time.monotonic()
    rows, lab = v3_candidates(image_bgr)
    t1 = time.monotonic()
    card, info = select_card(rows, image_bgr, lab)
    if card is not None and card["name"] != "full-frame" and os.environ.get("DL_RATIO_REFINE", "1") != "0":
        moved = refine_to_card_ratio(lab, card["q"])
        if moved is not None:
            h, w = image_bgr.shape[:2]
            card = {**card, "q": moved["q"], "ratio": moved["ratio"], "area": float(cv2.contourArea(moved["q"]) / (w * h))}
            info.update(v3_ratio_refine_applied=True, v3_ratio_refine_original_ratio=round(moved["original_ratio"], 4))
    info.update(
        v3_version=MIXED_VERSION,
        v3_candidates=len(rows),
        v3_candidate_seconds=round(t1 - t0, 3),
        v3_select_seconds=round(time.monotonic() - t1, 3),
    )
    if card is not None:
        info.update(v3_method=card["name"], v3_wide=round(float(card["wide"]), 2), v3_rank=round(float(_rankval(card)), 2))
    return card, info


def corner_angles(q) -> list[float]:
    q = np.asarray(q, np.float64)
    out = []
    for i in range(4):
        v1 = q[i - 1] - q[i]
        v2 = q[(i + 1) % 4] - q[i]
        c = float(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-6))
        out.append(float(np.degrees(np.arccos(np.clip(c, -1.0, 1.0)))))
    return out


def to_oriented(q, width: int, height: int) -> tuple[str, np.ndarray]:
    """Working-copy box -> (orientation, TL,TR,BR,BL corners in that rotated frame) with the card's long side across.

    Only the intermediate warp frame; reading orientation is decided later by the existing front OCR / back rules."""
    q = _order(q)
    q = np.roll(q, -int(np.argmin(q.sum(1))), axis=0)
    ls = np.linalg.norm(np.roll(q, -1, axis=0) - q, axis=1)
    if ls[0] + ls[2] >= ls[1] + ls[3]:
        return "original", q.astype(np.float32)
    rot = np.stack([height - 1 - q[:, 1], q[:, 0]], 1)  # cw90: (x, y) -> (h-1-y, x)
    rot = np.roll(rot, -int(np.argmin(rot.sum(1))), axis=0)
    return "cw90", rot.astype(np.float32)


def from_oriented(q, orientation: str, width: int, height: int) -> np.ndarray:
    """Inverse of rotate_image for corner coordinates (rotated frame -> working copy)."""
    q = np.asarray(q, np.float32).reshape(4, 2)
    if orientation == "original":
        return q.copy()
    if orientation == "cw90":
        return np.stack([q[:, 1], height - 1 - q[:, 0]], 1)
    if orientation == "ccw90":
        return np.stack([width - 1 - q[:, 1], q[:, 0]], 1)
    if orientation == "rotate180":
        return np.stack([width - 1 - q[:, 0], height - 1 - q[:, 1]], 1)
    raise ValueError(orientation)


def containment(inner, outer) -> float:
    """Share of the inner box's area that lies inside the outer box."""
    a = abs(cv2.contourArea(_order(inner)))
    v, _ = cv2.intersectConvexConvex(_order(inner), _order(outer))
    return float(v / max(a, 1.0))
