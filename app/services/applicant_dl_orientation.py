"""Licence image orientation from local Tesseract word counts. Orientation ONLY.

Owner 2026-12-07: after the card is cropped and perspective-corrected, try the four clockwise rotations on a small
temporary grayscale copy, count confident words, and rotate the full-quality image to the best one. No text is
extracted for any other purpose: recognised words are counted and then discarded. Nothing here stores, logs or
compares personal information, and no other OCR engine or external service is used. If tesseract is missing, fails,
or the result is not clearly better than the alternatives, the image is returned unchanged (manual Rotate remains).
"""
from __future__ import annotations

import csv
import io
import os
import subprocess
from typing import Optional

import cv2
import numpy as np

OCR_MAX_LONG_SIDE = 800
OCR_MIN_CONFIDENCE = 60.0
OCR_MIN_ALPHA_CHARS = 3
OCR_MIN_WORDS = 3
OCR_MIN_LEAD_WORDS = 2
# One read with this many words settles the direction (a turned card never read more than 7 words in testing).
OCR_EARLY_ACCEPT_WORDS = 10
# Upright and upside-down both below that: accept the better one only with this many words and a 3x lead.
OCR_PAIR_ACCEPT_WORDS = 8
OCR_PAIR_ACCEPT_RATIO = 3
OCR_TIMEOUT_S = 4


def orientation_ocr_enabled() -> bool:
    return os.environ.get("DL_OCR_ORIENTATION", "1").strip().lower() not in {"0", "false", "no", "off"}


def _rotations(image: np.ndarray) -> list[np.ndarray]:
    return [
        image,
        cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE),
        cv2.rotate(image, cv2.ROTATE_180),
        cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE),
    ]


def _reliable_word_score(variant: np.ndarray) -> tuple[int, float]:
    """(count, summed confidence) of words with conf >= 60 and >= 3 letters. The words themselves are not kept."""
    gray = cv2.cvtColor(variant, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    scale = min(1.0, OCR_MAX_LONG_SIDE / max(h, w))
    gray = cv2.resize(gray, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    ok, encoded = cv2.imencode(".png", gray)
    if not ok:
        raise ValueError("png_encode_failed")
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "11", "tsv"],
        input=encoded.tobytes(),
        capture_output=True,
        check=True,
        timeout=OCR_TIMEOUT_S,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    )
    confidences: list[float] = []
    rows = csv.DictReader(io.StringIO(result.stdout.decode("utf-8", errors="replace")), delimiter="\t", quoting=csv.QUOTE_NONE)
    for row in rows:
        text = row.get("text") or ""
        conf = float(row["conf"])
        if conf >= OCR_MIN_CONFIDENCE and sum(c.isalpha() for c in text) >= OCR_MIN_ALPHA_CHARS:
            confidences.append(conf)
    return len(confidences), float(sum(confidences))


def orient_dl_front(image: np.ndarray) -> tuple[np.ndarray, int, str]:
    """Return (image rotated clockwise to read upright, degrees applied, status).

    status: "applied" (rotated), "already_upright", "uncertain" (left as is), "unavailable" (OCR missing/failed).
    """
    variants = _rotations(image)
    scores: list[tuple[int, float]] = []
    try:
        # As is, then upside down; only an unclear card also gets the two sideways reads.
        first = _reliable_word_score(variants[0])
        if first[0] >= OCR_EARLY_ACCEPT_WORDS:
            return image, 0, "already_upright"
        flipped = _reliable_word_score(variants[2])
        if flipped[0] >= OCR_EARLY_ACCEPT_WORDS:
            return variants[2], 180, "applied"
        win, lose = (first, flipped) if first >= flipped else (flipped, first)
        if win[0] >= OCR_PAIR_ACCEPT_WORDS and win[0] >= OCR_PAIR_ACCEPT_RATIO * max(1, lose[0]):
            return (image, 0, "already_upright") if win is first else (variants[2], 180, "applied")
        scores = [first, _reliable_word_score(variants[1]), flipped, _reliable_word_score(variants[3])]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return image, 0, "unavailable"

    ranked = sorted(range(4), key=lambda i: scores[i], reverse=True)
    best, second = ranked[:2]
    if scores[best][0] < OCR_MIN_WORDS or scores[best][0] - scores[second][0] < OCR_MIN_LEAD_WORDS:
        return image, 0, "uncertain"
    if best == 0:
        return image, 0, "already_upright"
    return variants[best], best * 90, "applied"


def final_dimensions(image: np.ndarray) -> dict[str, int]:
    return {"width": int(image.shape[1]), "height": int(image.shape[0])}


def orientation_name(image: Optional[np.ndarray]) -> Optional[str]:
    if image is None:
        return None
    return "portrait" if image.shape[0] > image.shape[1] else "landscape"
