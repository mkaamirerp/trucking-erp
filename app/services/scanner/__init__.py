"""One scanning engine, two profiles: "dl" and "document" (owner 2026-12-10).

The upload field decides the profile. The original bytes are never changed: every result is a separate copy.

- dl: the existing licence pipeline, unchanged. The Ontario lighting enhancement stays off until the owner confirms it.
- document: find the page, crop and straighten when confident (or with the user's corners), then the approved V4.
"""
from __future__ import annotations

import io
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from app.core.upload_gate import check_upload
from app.services.scanner.paper_detect import detect_paper
from app.services.scanner.reference_profiles import dl_ontario_lighting, document_v4

PROFILE_DL = "dl"
PROFILE_DOCUMENT = "document"
PROFILES = (PROFILE_DL, PROFILE_DOCUMENT)
#: Upload purposes that are a driving licence. Everything else (medical certificate, POD, receipt, ...) is a document.
DL_PURPOSES = frozenset({"CDL_FRONT", "CDL_BACK", "CDL_TEMPORARY"})
#: Owner has not yet confirmed which Ontario panel to use (handover release gate).
DL_ENHANCE_DEFAULT = False
OUTPUT_LONG_SIDE = 2400


class ScanError(ValueError):
    """Message is safe to show to the user."""


@dataclass
class ScanResult:
    profile: str
    #: "cropped" | "needs_adjustment" (low confidence, nothing cropped) | "not_cropped" (user skipped) | "failed"
    status: str
    jpeg: bytes | None = None
    corners: list[list[float]] | None = None
    confidence: str | None = None
    reasons: list[str] = field(default_factory=list)
    enhanced: bool = False


def parse_profile(value: str | None) -> str:
    """No profile means a general upload: document. Anything else unknown is refused."""
    if value is None or value == "":
        return PROFILE_DOCUMENT
    if value not in PROFILES:
        raise ScanError("Unknown scan profile.")
    return value


def profile_for_purpose(purpose: str | None) -> str:
    return PROFILE_DL if (purpose or "").strip().upper() in DL_PURPOSES else PROFILE_DOCUMENT


def decode_photo(data: bytes) -> np.ndarray:
    """Checked by the upload gate, then upright BGR pixels. PDFs are not scanned."""
    checked, _, _ = check_upload(data, "photo.jpg", allow_pdf=False)
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(checked))).convert("RGB")
    return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)


def encode_jpeg(image_bgr: np.ndarray, quality: int = 92) -> bytes:
    ok, buffer = cv2.imencode(".jpg", image_bgr, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ScanError("The photo could not be saved.")
    return buffer.tobytes()


def _pixel_corners(corners, width: int, height: int) -> np.ndarray:
    try:
        q = np.array(corners, np.float32).reshape(4, 2)
    except (ValueError, TypeError) as exc:
        raise ScanError("Four corners are needed.") from exc
    if not np.isfinite(q).all() or q.min() < 0 or q.max() > 1:
        raise ScanError("The corners must be inside the photo.")
    q *= np.float32([width, height])
    if not cv2.isContourConvex(q) or cv2.contourArea(q) < 0.02 * width * height:
        raise ScanError("The corners do not make a page. Drag each corner to its own corner of the page.")
    return q


def rectify(image_bgr: np.ndarray, corners) -> np.ndarray:
    """Straighten from the original pixels. Corners: TL, TR, BR, BL as fractions. The page keeps its own shape."""
    height, width = image_bgr.shape[:2]
    q = _pixel_corners(corners, width, height)
    tl, tr, br, bl = q
    out_w = max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl))
    out_h = max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr))
    shrink = min(1.0, OUTPUT_LONG_SIDE / max(out_w, out_h))
    out_w, out_h = max(1, int(round(out_w * shrink))), max(1, int(round(out_h * shrink)))
    target = np.float32([[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]])
    return cv2.warpPerspective(image_bgr, cv2.getPerspectiveTransform(q, target), (out_w, out_h),
                               flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def _scan_document(data: bytes, corners, crop: bool, enhance: bool) -> ScanResult:
    image = decode_photo(data)
    if not crop:  # user skipped cropping: the photo as taken (V4 expects a cropped page, so no enhancement)
        return ScanResult(PROFILE_DOCUMENT, "not_cropped", encode_jpeg(image))
    reasons: list[str] = []
    confidence = None
    if corners is None:
        found = detect_paper(image)
        corners, confidence, reasons = found["corners"], found["confidence"], found["reasons"]
        if confidence != "high":
            return ScanResult(PROFILE_DOCUMENT, "needs_adjustment", None, corners, confidence, reasons)
    page = rectify(image, corners)
    if enhance:
        page = document_v4(page)
    return ScanResult(PROFILE_DOCUMENT, "cropped", encode_jpeg(page), corners, confidence, reasons, enhanced=enhance)


def _scan_dl(data: bytes, side: str, enhance: bool) -> ScanResult:
    from app.services.applicant_dl_preprocess import run_applicant_dl_opencv

    checked, name, _ = check_upload(data, "licence.jpg", allow_pdf=False)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / name
        path.write_bytes(checked)
        outcome = run_applicant_dl_opencv(path, side=side)
    if not outcome.jpeg_bytes:
        return ScanResult(PROFILE_DL, "failed")
    jpeg = outcome.jpeg_bytes
    if enhance:
        card_image = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
        jpeg = encode_jpeg(dl_ontario_lighting(card_image))
    return ScanResult(PROFILE_DL, "cropped", jpeg, enhanced=enhance)


def scan(data: bytes, profile: str | None = None, *, corners=None, crop: bool = True, enhance: bool | None = None,
         side: str = "CDL_FRONT") -> ScanResult:
    """The one entry point. ``corners`` is the user's adjustment (or re-crop); ``crop=False`` is "skip cropping"."""
    if parse_profile(profile) == PROFILE_DL:
        return _scan_dl(data, side, DL_ENHANCE_DEFAULT if enhance is None else enhance)
    return _scan_document(data, corners, crop, True if enhance is None else enhance)
