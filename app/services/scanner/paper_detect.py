"""Paper boundary detection for the Document profile (owner 2026-12-10).

Reuses the licence detector's building blocks (corner ordering, overlap, per-side edge support, edge fitting) from
applicant_dl_mixed without changing them. The card-only rules (1.586 aspect ratio) are not applied: paper can be any
shape, from a letter page to a long receipt.

Confidence is "high" only when all four sides show a real edge, the corners are close to square, and the box does not
run off the photo. Anything else is "low": the corners are a suggestion the user adjusts or skips.
"""
from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from app.services import applicant_dl_mixed as card

WORK_LONG_SIDE = 1000
MIN_AREA = 0.12          # share of the photo
MAX_RATIO = 8.0          # long receipts
MAX_ANGLE_ERROR = 35.0   # candidates
HIGH_ANGLE_ERROR = 20.0  # to crop without asking
HIGH_SIDE_SUPPORT = 0.8  # weakest side: share of its length showing an edge
HIGH_MIN_AREA = 0.2
HIGH_ON_LINE = 0.85      # weakest side: share of its length with an edge right on the line
ON_LINE_REACH = 5        # px on the working copy
ON_LINE_STEP = 9.0       # LAB colour step that counts as an edge
PRINT_OUTSIDE = 0.35     # an uncertain box that leaves this share of the print outside is not the page
BORDER_PX = 4


def _usable(q: np.ndarray, w: int, h: int) -> bool:
    if not cv2.isContourConvex(q.astype(np.float32)):
        return False
    area = cv2.contourArea(q) / (w * h)
    sides = np.linalg.norm(np.roll(q, -1, axis=0) - q, axis=1)
    if not (MIN_AREA <= area <= 1.001) or sides.min() < 60:
        return False
    pair = (sides[0] + sides[2]) / 2, (sides[1] + sides[3]) / 2
    if max(pair) / max(1.0, min(pair)) > MAX_RATIO:
        return False
    return max(abs(a - 90.0) for a in card.corner_angles(q)) <= MAX_ANGLE_ERROR


def _masks(bgr: np.ndarray):
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    saturation = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[:, :, 1]
    # Closing a copy first removes print, so the page reads as one surface.
    blank = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    for channel in (blank, gray, lab[:, :, 2], saturation):
        for k in (5, 15):
            soft = cv2.GaussianBlur(channel, (k, k), 0)
            _, otsu = cv2.threshold(soft, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            for mask in (otsu, 255 - otsu):
                for size in (9, 25):
                    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
                    yield cv2.morphologyEx(cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel), cv2.MORPH_OPEN,
                                           np.ones((5, 5), np.uint8))
            for lo, hi in ((10, 30), (25, 75), (50, 150)):
                yield cv2.morphologyEx(cv2.Canny(soft, lo, hi), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))


def _candidates(bgr: np.ndarray) -> list[np.ndarray]:
    h, w = bgr.shape[:2]
    found: list[np.ndarray] = []

    def add(q):
        q = card._order(q)
        if _usable(q, w, h) and not any(card.polygon_iou(q, old) > 0.97 for old in found):
            found.append(q)

    for mask in _masks(bgr):
        # A one pixel blank rim keeps a page that touches the photo edge closed.
        mask = mask.copy()
        mask[[0, -1], :] = 0
        mask[:, [0, -1]] = 0
        contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
            if cv2.contourArea(contour) < MIN_AREA * w * h * 0.8:
                break
            hull = cv2.convexHull(contour)
            perimeter = cv2.arcLength(hull, True)
            for eps in (0.012, 0.02, 0.035, 0.05):
                poly = cv2.approxPolyDP(hull, eps * perimeter, True)
                if len(poly) == 4:
                    add(poly)
                    break
    return found


def _on_line(lab: np.ndarray, q: np.ndarray) -> float:
    """Weakest side: share of its length where an edge lies right on the line. A box drawn around two overlapping
    pages has sides that cross open background, even when there is contrast somewhere nearby."""
    t = np.linspace(0.04, 0.96, 120)
    offsets = np.arange(-ON_LINE_REACH, ON_LINE_REACH + 1, dtype=np.float32)
    shares = []
    for a, b in zip(q, np.roll(q, -1, axis=0)):
        v = b - a
        n = np.array([-v[1], v[0]], np.float32) / max(1.0, float(np.linalg.norm(v)))
        x = (a + t[:, None] * v)[:, None, :] + offsets[None, :, None] * n
        step = np.linalg.norm(card._remap(lab, x + 3 * n) - card._remap(lab, x - 3 * n), axis=2)
        shares.append(float((step.max(axis=1) > ON_LINE_STEP).mean()))
    return min(shares)


def _measure(lab: np.ndarray, q: np.ndarray) -> dict[str, Any]:
    h, w = lab.shape[:2]
    support = card.edge_support(lab, q)
    sides = np.where(support["outside_coverage"] < card.BORDER_COVERAGE, 0.0, support["supported"])
    area = float(cv2.contourArea(q) / (w * h))
    angle_error = float(max(abs(a - 90.0) for a in card.corner_angles(q)))
    on_border = bool((q[:, 0] <= BORDER_PX).any() or (q[:, 1] <= BORDER_PX).any()
                     or (q[:, 0] >= w - 1 - BORDER_PX).any() or (q[:, 1] >= h - 1 - BORDER_PX).any())
    # Rank: real edges on every side first, then size (the whole page beats a box printed on it).
    on_line = _on_line(lab, q)
    score = (0.6 * float(sides.min()) + 0.4 * float(sides.mean())) * area ** 0.5 * (1 - angle_error / 90)
    score *= 0.25 + 0.75 * on_line ** 2
    return {"q": q, "on_line": on_line, "area": area, "angle_error": angle_error, "min_side": float(sides.min()),
            "mean_side": float(sides.mean()), "on_border": on_border, "score": score}


def detect_paper(image_bgr: np.ndarray) -> dict[str, Any]:
    """Four corners (TL, TR, BR, BL; fractions of width and height) with "high" or "low" confidence."""
    height, width = image_bgr.shape[:2]
    scale = min(1.0, WORK_LONG_SIDE / max(height, width))
    work = cv2.resize(image_bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else image_bgr
    h, w = work.shape[:2]
    lab = cv2.cvtColor(work, cv2.COLOR_BGR2LAB)

    rows = [_measure(lab, q) for q in _candidates(work)]
    rows.sort(key=lambda r: r["score"], reverse=True)
    for r in rows[:6]:  # fit each side of the best boxes to the actual edge
        fitted = card._edgefit(lab, np.float32(r["q"]), 20, 16, 4)
        inside = fitted.min() >= -2 and fitted[:, 0].max() <= w + 1 and fitted[:, 1].max() <= h + 1
        if inside and _usable(fitted, w, h) and card.polygon_iou(fitted, np.float32(r["q"])) > 0.9:
            better = _measure(lab, fitted)
            if better["score"] > r["score"]:
                rows.append(better)
    rows.sort(key=lambda r: r["score"], reverse=True)

    reasons: list[str] = []
    best = rows[0] if rows else None
    if best is None:
        reasons.append("no page outline found")
        corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    else:
        # The outer boundary: a clearly bigger box with real edges that holds the best one is the page.
        for r in rows:
            if r["area"] >= 1.2 * best["area"] and r["min_side"] >= HIGH_SIDE_SUPPORT and r["on_line"] >= HIGH_ON_LINE \
                    and card.containment(best["q"], r["q"]) >= 0.95:
                best = r
        corners = card._order(best["q"])
        corners = np.roll(corners, -int(np.argmin(corners.sum(1))), axis=0)
        if best["min_side"] < HIGH_SIDE_SUPPORT:
            reasons.append("one side of the page has no clear edge")
        elif best["on_line"] < HIGH_ON_LINE:
            reasons.append("the outline does not follow the page edge all the way")
        if best["angle_error"] > HIGH_ANGLE_ERROR:
            reasons.append("corners are far from square")
        if best["area"] < HIGH_MIN_AREA:
            reasons.append("the page is small in the photo")
        if best["on_border"]:
            reasons.append("the page runs off the photo")
        if reasons:
            printed = card._print_map(work)
            inside = card._poly_mask(printed.shape, corners, -0.02)
            if printed.sum() and (printed & ~inside).sum() / printed.sum() > PRINT_OUTSIDE:
                # Most likely a box printed on a page that fills the photo: suggest the whole photo instead.
                corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
                reasons.append("the whole photo is suggested")

    return {
        "corners": [[round(float(np.clip(x / w, 0, 1)), 5), round(float(np.clip(y / h, 0, 1)), 5)] for x, y in corners],
        "confidence": "low" if reasons else "high",
        "reasons": reasons,
        "edge_support": None if best is None else round(best["min_side"], 2),
    }
