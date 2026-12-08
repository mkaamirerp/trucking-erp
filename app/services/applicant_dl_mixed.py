"""Mixed-method DL card detector (V3 handoff, docs/dl, commit a84a8024), integrated behind the existing engine.

Port of the frozen sandbox scripts docs/dl/code/{run,rank,refine2,refine3}.py. Every parameter and formula below is
copied from them unchanged: candidate generation (grayscale, LAB A/B, HSV saturation; Otsu both polarities, Canny,
adaptive thresholds; morphology; contours, hulls, approxPolyDP, minAreaRect), inside/outside LAB strip scoring, the
first parallel edge refinement (+/-24 px), the V2 endpoint/angle refinement (+/-75 px samples, +/-60 px endpoints,
step 4) and the V3 one (+/-175 px samples, +/-160 px endpoints, step 8), and the final rank
(wide + 0.4*near + 0.15*old) * sqrt(area). No brightness or gamma change. Works on the same 1544 working copy.

What is NOT taken from the sandbox (docs/dl/INTEGRATION.md 2.3-2.4, owner instruction 2026-12-08 item 12):
  * the V3 full-frame priority rule and the full-frame candidate itself: the existing full-frame fallback and its
    guards stay in charge of tight scans;
  * area-weighted ranking as an acceptance rule: a mixed box is accepted only through the existing geometry gates
    (ratio 1.25-1.95, corners within 20 degrees of 90, area 8%-65%) plus a minimum inside/outside edge contrast.

How it is used (applicant_dl_opencv.process_driver_license_image):
  1. Inner-panel correction. The existing engine confirmed a box, but its four edges show weak inside/outside
     contrast (wide < MIXED_CHECK_MAX_WIDE). The mixed detector runs; its box replaces the existing one only if the
     existing box lies inside it (>= 80% of its area), the mixed box is clearly larger (>= 1.3x), passes the gates,
     and its edges are at least as strong as the existing ones. This is the IMG_8820 case (printed panel confirmed
     instead of the card). In every other case the existing result is kept exactly.
  2. Not used when the existing engine finds no card. A 'last resort' use was tried and removed: on a tight scan it
     accepted the face-photo block (owner battery 2026-12-08, holdout Texas and the flat-card test), and no
     battery photo showed it rescuing a real card. Honest failure stays honest.
Set DL_MIXED_DETECTOR=0 to restore the previous behaviour exactly.
"""
from __future__ import annotations

import os
import time
from typing import Any, Optional

import cv2
import numpy as np

MIXED_VERSION = "2026-12-08-mixed-v3-port-1"
MIXED_CHECK_MAX_WIDE = 30.0  # existing box with weaker edges than this is checked against the mixed detector
MIXED_MIN_WIDE = 20.0  # a mixed box needs at least this inside/outside contrast to be used
MIXED_CONTAIN_MIN = 0.80  # share of the existing box inside the mixed box (IMG_8820: 0.85, its ratio refine pushed one side into the velvet; next battery case 0.68)
MIXED_AREA_GROWTH_MIN = 1.30  # mixed box must be at least this much larger than the existing box
GATE_RATIO = (1.25, 1.95)  # existing post-validation ratio window
GATE_MAX_ANGLE_ERROR = 20.0  # existing post-validation angle limit
GATE_AREA = (0.08, 0.65)  # existing normal polygon area window
DL_ASPECT_SANDBOX = 1.586  # the sandbox constant (kept as written there)


def mixed_detector_enabled() -> bool:
    return os.environ.get("DL_MIXED_DETECTOR", "1").strip().lower() not in {"0", "false", "no", "off"}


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
    # The sandbox appends a 'full-frame' candidate here. Not taken: the existing full-frame fallback owns that case.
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


def detect_mixed(image_bgr: np.ndarray) -> tuple[Optional[dict[str, Any]], dict[str, Any]]:
    """Frozen V3 chain (rank.get -> refine2.trial -> refine3.trial) on the working image. Returns (top, info)."""
    t0 = time.monotonic()
    h, w = image_bgr.shape[:2]
    cand, lab = _generate(image_bgr)
    rows: list[dict[str, Any]] = []
    for q, n in cand:  # rank.get: each candidate and its parallel refinement
        for p, m in [(q, n), (_refine_parallel(lab, q), n + " refined")]:
            if _geom(p, w, h) is None or np.min(p) < -5 or p[:, 0].max() > w + 5 or p[:, 1].max() > h + 5:
                continue
            rows.append(dict(q=p, name=m, **_features(lab, p)))
    for sample_px, endpoint_px, step in ((75, 60, 4), (175, 160, 8)):  # refine2.trial, then refine3.trial
        new = rows[:]
        for r in sorted(rows, key=_rankval, reverse=True)[:20]:
            p = _edgefit(lab, np.float32(r["q"]), sample_px, endpoint_px, step)
            if _inside(p, w, h):
                new.append(dict(q=p, name=r["name"] + " angular", **_features(lab, p)))
        rows = new
    rows.sort(key=_rankval, reverse=True)
    info = {"mixed_version": MIXED_VERSION, "mixed_candidates": len(rows), "mixed_seconds": round(time.monotonic() - t0, 3)}
    return (rows[0] if rows else None), info


def box_features(image_bgr: np.ndarray, quad) -> Optional[dict[str, float]]:
    """Sandbox inside/outside features of any box on the working image (None if the box fails the sandbox shape)."""
    q = _order(quad)
    h, w = image_bgr.shape[:2]
    if _geom(q, w, h) is None:
        return None
    return _features(cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB), q)


def corner_angles(q) -> list[float]:
    q = np.asarray(q, np.float64)
    out = []
    for i in range(4):
        v1 = q[i - 1] - q[i]
        v2 = q[(i + 1) % 4] - q[i]
        c = float(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-6))
        out.append(float(np.degrees(np.arccos(np.clip(c, -1.0, 1.0)))))
    return out


def passes_gates(top: dict[str, Any]) -> tuple[bool, str]:
    """Existing acceptance gates applied to a mixed box. Area weighting is never an acceptance rule."""
    ratio, area = float(top["ratio"]), float(top["area"])
    max_err = max(abs(a - 90.0) for a in corner_angles(top["q"]))
    if not GATE_RATIO[0] <= ratio <= GATE_RATIO[1]:
        return False, "ratio"
    if max_err > GATE_MAX_ANGLE_ERROR:
        return False, "angle"
    if not GATE_AREA[0] <= area <= GATE_AREA[1]:
        return False, "area"
    if float(top["wide"]) < MIXED_MIN_WIDE:
        return False, "weak_edges"
    return True, "ok"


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
