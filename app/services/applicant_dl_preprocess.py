"""Orchestrate applicant DL OpenCV preprocessing for onboarding upload."""
from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageOps

from app.services.applicant_dl_orientation import (
    final_dimensions,
    orient_dl_front,
    orientation_name,
    orientation_ocr_enabled,
)
from app.services.applicant_dl_opencv import (
    PREPROCESS_VERSION,
    _warp_confirmed_card,
    encode_processed_jpeg,
    process_applicant_dl_image_path,
    process_driver_license_image,
    rotate_image,
    warp_confirmed_card_from_original,
)

# Temporary OpenCV detection working copy only — not the stored image size.
# Browser ingestion may keep sources up to 2400px; that file stays as stored.
# Only this working copy is scaled to 1544 when the long side exceeds 1544.
# 1544 is the validated OpenCV detection scale (IMG6446: Canny PASS at 1544,
# four-corner FAIL at direct 2400). Do not change without the frozen DL battery.
WORKING_COPY_MAX_SIDE = 1544
WORKING_COPY_PREP_VERSION = "2026-08-29-working-copy-v1"


@dataclass(frozen=True)
class ApplicantDlPreprocessOutcome:
    success: bool
    jpeg_bytes: bytes | None
    debug: dict[str, Any]
    classification: str
    correction_applied: str


def _load_bgr_with_exif(path: Path) -> np.ndarray | None:
    try:
        with Image.open(path) as pil_image:
            pil_image = ImageOps.exif_transpose(pil_image)
            rgb = pil_image.convert("RGB")
            return cv2.cvtColor(
                np.asarray(rgb),
                cv2.COLOR_RGB2BGR,
            )
    except Exception:
        return cv2.imread(str(path), cv2.IMREAD_COLOR)


def _prepare_working_copy(image_path: Path) -> tuple[Path, Path | None, dict[str, Any]]:
    """
    Build an EXIF-corrected, optionally downscaled temp JPEG for OpenCV.

    Does not mutate the stored original. No EDGE_WARP / STORAGE_NORMALIZE.
    """
    image = _load_bgr_with_exif(image_path)
    if image is None:
        return image_path, None, {
            "working_copy_prep_version": WORKING_COPY_PREP_VERSION,
            "working_copy_error": "load_failed",
        }

    height, width = image.shape[:2]
    meta: dict[str, Any] = {
        "working_copy_prep_version": WORKING_COPY_PREP_VERSION,
        "original_input_shape": {"width": int(width), "height": int(height)},
        "working_copy_downscaled": False,
    }

    long_side = max(height, width)
    if long_side > WORKING_COPY_MAX_SIDE:
        scale = WORKING_COPY_MAX_SIDE / long_side
        width = max(1, int(width * scale))
        height = max(1, int(height * scale))
        image = cv2.resize(image, (width, height), interpolation=cv2.INTER_AREA)
        meta["working_copy_downscaled"] = True
        meta["working_copy_max_side"] = WORKING_COPY_MAX_SIDE

    meta["opencv_input_shape"] = {"width": int(width), "height": int(height)}

    fd, tmp = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    temp_path = Path(tmp)
    cv2.imwrite(str(temp_path), image)
    return temp_path, temp_path, meta


def _working_copy_in_memory(image: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
    """Same pixels as _prepare_working_copy + imread, from an already decoded photo, without touching disk."""
    height, width = image.shape[:2]
    meta: dict[str, Any] = {
        "working_copy_prep_version": WORKING_COPY_PREP_VERSION,
        "original_input_shape": {"width": int(width), "height": int(height)},
        "working_copy_downscaled": False,
    }
    long_side = max(height, width)
    if long_side > WORKING_COPY_MAX_SIDE:
        scale = WORKING_COPY_MAX_SIDE / long_side
        width = max(1, int(width * scale))
        height = max(1, int(height * scale))
        image = cv2.resize(image, (width, height), interpolation=cv2.INTER_AREA)
        meta["working_copy_downscaled"] = True
        meta["working_copy_max_side"] = WORKING_COPY_MAX_SIDE
    meta["opencv_input_shape"] = {"width": int(width), "height": int(height)}
    # The detector has always seen a JPEG round trip of the working copy; keep it, in memory.
    ok, buf = cv2.imencode(".jpg", image)
    if not ok:
        raise ValueError("jpeg_encode_failed")
    return cv2.imdecode(buf, cv2.IMREAD_COLOR), meta


def _source_shape(image_bgr: np.ndarray | None) -> dict[str, int] | None:
    if image_bgr is None or image_bgr.size == 0:
        return None
    return {"width": int(image_bgr.shape[1]), "height": int(image_bgr.shape[0])}


def rotate_processed_dl_jpeg_bytes(jpeg_bytes: bytes, rotate_cw_deg: int) -> bytes:
    """Rotate an already-processed DL JPEG. Does not re-run OpenCV geometry."""
    deg = int(rotate_cw_deg) % 360
    if deg not in (0, 90, 180, 270):
        raise ValueError("rotate_cw_deg must be 0, 90, 180, or 270")
    if deg == 0:
        return jpeg_bytes
    arr = cv2.imdecode(np.frombuffer(jpeg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    if arr is None or arr.size == 0:
        raise ValueError("processed_jpeg_decode_failed")
    flag = {
        90: cv2.ROTATE_90_CLOCKWISE,
        180: cv2.ROTATE_180,
        270: cv2.ROTATE_90_COUNTERCLOCKWISE,
    }[deg]
    return encode_processed_jpeg(cv2.rotate(arr, flag))


def run_applicant_dl_opencv(image_path: str | Path, side: str = "CDL_FRONT") -> ApplicantDlPreprocessOutcome:
    """Detect on the 1544 working copy; warp the stored preview from original pixels."""
    apply_dark_pixel_180 = str(side or "").upper() == "CDL_BACK"
    source_path = Path(image_path)
    original_bgr = _load_bgr_with_exif(source_path)
    working_bgr: np.ndarray | None = None
    # warp=False: the picture is warped once, from the original pixels, further down.
    if original_bgr is not None:
        working_bgr, prep_meta = _working_copy_in_memory(original_bgr)
        result, working_warp = process_driver_license_image(
            working_bgr, apply_dark_pixel_180=apply_dark_pixel_180, warp=False
        )
    else:
        work_path, temp_path, prep_meta = _prepare_working_copy(source_path)
        try:
            working_bgr = cv2.imread(str(work_path), cv2.IMREAD_COLOR)
            result, working_warp = process_applicant_dl_image_path(
                work_path, apply_dark_pixel_180=apply_dark_pixel_180, warp=False
            )
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    debug = dict(result.report)
    debug.update(prep_meta)
    debug["preprocess_version"] = PREPROCESS_VERSION
    debug["dark_pixel_180_enabled"] = apply_dark_pixel_180
    detection_shape = _source_shape(working_bgr) or prep_meta.get("opencv_input_shape")
    original_shape = _source_shape(original_bgr) or prep_meta.get("original_input_shape")
    if detection_shape:
        debug["detection_source_dimensions"] = detection_shape
    if original_shape:
        debug["original_source_dimensions"] = original_shape

    if not result.post_validation_pass:
        debug.setdefault("final_warp_source", None)
        return ApplicantDlPreprocessOutcome(
            success=False,
            jpeg_bytes=None,
            debug=debug,
            classification=result.geometry_class,
            correction_applied=result.correction_applied,
        )

    warped = working_warp
    debug["final_warp_source"] = "working_copy_pixels"
    debug["final_processed_dimensions"] = {
        "width": int(working_warp.shape[1]),
        "height": int(working_warp.shape[0]),
    }
    corners = result.report.get("corners_tl_tr_br_bl")
    orientation = str(result.report.get("orientation_used") or "original")
    warped_from_original = False
    if original_bgr is not None and working_bgr is not None and corners is not None:
        try:
            warped, warp_meta = warp_confirmed_card_from_original(
                original_bgr,
                working_bgr,
                np.asarray(corners, dtype=np.float32),
                orientation,
                apply_dark_pixel_180=apply_dark_pixel_180,
            )
            debug.update(warp_meta)
            warped_from_original = True
        except Exception as exc:
            debug["warp_from_original_error"] = type(exc).__name__
            debug["final_warp_source"] = "working_copy_pixels"

    if not warped_from_original:  # the skipped working-copy warp is only needed as the fallback
        warped = _warp_confirmed_card(
            rotate_image(working_bgr, orientation),
            np.asarray(corners, dtype=np.float32),
            apply_dark_pixel_180=apply_dark_pixel_180,
        )

    # Both sides: upright the card by counting confident words at four rotations (orientation only; nothing is kept).
    # A portrait licence ends up 631x1000, a landscape one 1000x631. Layouts differ across North America, so no
    # per-jurisdiction rule. On the back the dark-pixel 180 above still stands when OCR cannot decide, and OCR may only
    # flip it 180: the back is already landscape, and a sideways turn only happened on a badly cut-off image.
    if orientation_ocr_enabled():
        oriented, ocr_deg, ocr_status = orient_dl_front(warped)
        if str(side or "").upper() == "CDL_BACK" and ocr_deg not in (0, 180):
            ocr_deg, ocr_status = 0, "uncertain"
        else:
            warped = oriented
        debug["orientation_ocr_status"] = ocr_status
        debug["orientation_ocr_rotate_cw_deg"] = int(ocr_deg)
    else:
        debug["orientation_ocr_status"] = "not_run"
    debug["final_processed_dimensions"] = final_dimensions(warped)
    debug["final_orientation"] = orientation_name(warped)

    return ApplicantDlPreprocessOutcome(
        success=True,
        jpeg_bytes=encode_processed_jpeg(warped),
        debug=debug,
        classification=result.geometry_class,
        correction_applied=result.correction_applied,
    )
