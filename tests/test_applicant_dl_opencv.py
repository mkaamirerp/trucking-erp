"""Applicant DL OpenCV preprocessing wrapper tests.

Hermetic tests (always run): working-scale contract on generated images.
Private battery tests: IMG6446 operator fixture only; skip when not installed.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from app.services.applicant_dl_opencv import (
    PREPROCESS_VERSION,
    TARGET_H,
    TARGET_W,
    _confirm_all_four_corners,
    encode_processed_jpeg,
    ensure_landscape_upright_for_dl,
    map_working_corners_to_original,
    rotate_image,
)
from app.services.applicant_dl_preprocess import (
    WORKING_COPY_MAX_SIDE,
    _prepare_working_copy,
    rotate_processed_dl_jpeg_bytes,
    run_applicant_dl_opencv,
)

_PRIVATE_SKIP = "private DL regression fixture not installed"
_PRIVATE_FILENAME = "IMG_6446_normalized.jpg"
_LIVE_0084 = Path("/tmp/dl_pdf417_regress/img0084_original.jpg")
_LIVE_6446 = Path("/tmp/dl_pdf417_regress/img6446_original.jpg")
_OLD_0084_WORKING_COPY_WARP_SHA = (
    "0b3e22b23c942b9298561f6e63aabfe1ddeb28e4483fe0086eb1c5f0f8b3f290"
)


def _private_img6446() -> Path | None:
    raw = (os.environ.get("DL_PRIVATE_FIXTURE_DIR") or "/home/admin/private_test_fixtures/dl").strip()
    path = Path(raw) / _PRIVATE_FILENAME
    return path if path.is_file() else None


def _cleanup_working_copy(temp_path: Path | None) -> None:
    if temp_path is not None:
        temp_path.unlink(missing_ok=True)


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _synthetic_cool_card(height: int = 900, width: int = 1400) -> np.ndarray:
    """Generated non-sensitive card: cool HSV fill + dark border (ID-1-ish ratio)."""
    hsv = np.zeros((height, width, 3), dtype=np.uint8)
    hsv[:] = (0, 0, 30)
    x0, y0, x1, y1 = 280, 190, 1120, 710
    hsv[y0:y1, x0:x1] = (90, 180, 200)
    bgr = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    cv2.rectangle(bgr, (x0, y0), (x1, y1), (15, 15, 15), 10)
    for k in range(6):  # printed lines: a licence carries print (V3 refuses blank card-shaped objects)
        cv2.putText(bgr, "DL 1234-56789 CLASS AZ EXP 2030", (x0 + 40, y0 + 80 + k * 70), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (40, 40, 40), 2)
    return bgr


def test_preprocess_version():
    assert PREPROCESS_VERSION.startswith("2026-08-29")


def test_canny_second_locator_exists() -> None:
    from app.services.applicant_dl_opencv import _canny_rough_card_candidates

    img = np.full((900, 1400, 3), 40, dtype=np.uint8)
    cv2.rectangle(img, (350, 200), (1050, 650), (230, 230, 230), -1)
    cv2.rectangle(img, (350, 200), (1050, 650), (20, 20, 20), 6)
    seeds = _canny_rough_card_candidates(img)
    assert isinstance(seeds, list)
    for seed in seeds:
        assert seed.get("rough_locator") == "CANNY"
        assert "is_closeup_seed" in seed


def test_run_opencv_missing_file_returns_failed(tmp_path: Path) -> None:
    outcome = run_applicant_dl_opencv(tmp_path / "nope.jpg")
    assert outcome.success is False
    assert outcome.jpeg_bytes is None


def test_random_noise_image_fails_without_fallback(tmp_path: Path) -> None:
    img = np.random.randint(0, 255, (4032, 3024, 3), dtype=np.uint8)
    path = tmp_path / "big.jpg"
    cv2.imwrite(str(path), img)
    outcome = run_applicant_dl_opencv(path)
    assert outcome.success is False
    assert outcome.jpeg_bytes is None
    assert outcome.debug.get("status") == "FOUR_CORNERS_NOT_CONFIRMED"
    assert outcome.debug.get("method") is None


def test_confirmation_gate_requires_ratio_band() -> None:
    """Sandbox ratio gate 1.25-1.95 must reject extreme quads."""
    img = np.full((800, 1200, 3), 40, dtype=np.uint8)
    box = np.array([[100, 100], [1100, 120], [1080, 700], [80, 680]], dtype=np.float32)
    corners, diag, _ = _confirm_all_four_corners(img, box)
    assert corners is None or diag.get("confirmed") is False


def test_run_opencv_card_like_rectangle_may_process(tmp_path: Path) -> None:
    img = np.full((900, 1400, 3), 40, dtype=np.uint8)
    x0, y0, x1, y1 = 350, 200, 1050, 650
    cv2.rectangle(img, (x0, y0), (x1, y1), (230, 230, 230), -1)
    cv2.rectangle(img, (x0, y0), (x1, y1), (20, 20, 20), 6)
    path = tmp_path / "card.jpg"
    cv2.imwrite(str(path), img)
    outcome = run_applicant_dl_opencv(path)
    assert outcome.debug.get("preprocess_version")


def test_working_copy_max_side_is_frozen_1544() -> None:
    assert WORKING_COPY_MAX_SIDE == 1544


def test_working_copy_downscales_source_above_1544(tmp_path: Path) -> None:
    img = np.full((2400, 1350, 3), 40, dtype=np.uint8)
    path = tmp_path / "above.jpg"
    cv2.imwrite(str(path), img)
    before = _file_sha256(path)
    work_path, temp_path, meta = _prepare_working_copy(path)
    try:
        shape = meta["opencv_input_shape"]
        assert max(shape["width"], shape["height"]) == 1544
        assert meta["working_copy_downscaled"] is True
        assert meta["original_input_shape"] == {"width": 1350, "height": 2400}
        assert work_path != path
        assert _file_sha256(path) == before
    finally:
        _cleanup_working_copy(temp_path)


def test_working_copy_does_not_downscale_source_at_or_below_1544(tmp_path: Path) -> None:
    img = np.full((1024, 768, 3), 40, dtype=np.uint8)
    path = tmp_path / "below.jpg"
    cv2.imwrite(str(path), img)
    before = _file_sha256(path)
    _work_path, temp_path, meta = _prepare_working_copy(path)
    try:
        assert meta["working_copy_downscaled"] is False
        assert meta["opencv_input_shape"] == {"width": 768, "height": 1024}
        assert meta["original_input_shape"] == {"width": 768, "height": 1024}
        assert _file_sha256(path) == before
    finally:
        _cleanup_working_copy(temp_path)


def test_working_copy_does_not_overwrite_stored_source(tmp_path: Path) -> None:
    img = np.full((2400, 1350, 3), 80, dtype=np.uint8)
    path = tmp_path / "stored_source.jpg"
    cv2.imwrite(str(path), img)
    before = path.read_bytes()
    work_path, temp_path, meta = _prepare_working_copy(path)
    try:
        assert meta["working_copy_downscaled"] is True
        assert work_path.resolve() != path.resolve()
        assert path.read_bytes() == before
        work = cv2.imread(str(work_path))
        assert work is not None
        assert max(work.shape[0], work.shape[1]) == 1544
        stored = cv2.imread(str(path))
        assert stored is not None
        assert (stored.shape[0], stored.shape[1]) == (2400, 1350)
    finally:
        _cleanup_working_copy(temp_path)


def test_map_working_corners_to_original_scales_axis_aligned() -> None:
    working = np.zeros((772, 579, 3), dtype=np.uint8)
    original = np.zeros((1544, 1158, 3), dtype=np.uint8)
    corners = np.array([[10.0, 20.0], [200.0, 20.0], [200.0, 120.0], [10.0, 120.0]], dtype=np.float32)
    orig_oriented, mapped, meta = map_working_corners_to_original(
        corners,
        orientation="original",
        original_bgr=original,
        working_bgr=working,
    )
    assert orig_oriented.shape[:2] == (1544, 1158)
    assert mapped[0, 0] == pytest.approx(10.0 * (1158 / 579))
    assert mapped[0, 1] == pytest.approx(20.0 * (1544 / 772))
    assert mapped[2, 0] == pytest.approx(200.0 * (1158 / 579))
    assert meta["detection_source_dimensions"] == {"width": 579, "height": 772}
    assert meta["original_source_dimensions"] == {"width": 1158, "height": 1544}
    assert meta["coordinate_scale_factor"]["x"] == pytest.approx(1158 / 579)
    assert meta["coordinate_scale_factor"]["y"] == pytest.approx(1544 / 772)


def test_map_working_corners_to_original_respects_cw90() -> None:
    working = np.zeros((200, 100, 3), dtype=np.uint8)
    original = np.zeros((400, 200, 3), dtype=np.uint8)
    work_oriented_corners = np.array(
        [[10.0, 15.0], [80.0, 15.0], [80.0, 90.0], [10.0, 90.0]],
        dtype=np.float32,
    )
    orig_oriented, mapped, meta = map_working_corners_to_original(
        work_oriented_corners,
        orientation="cw90",
        original_bgr=original,
        working_bgr=working,
    )
    assert orig_oriented.shape[:2] == rotate_image(original, "cw90").shape[:2]
    assert mapped[0, 0] == pytest.approx(20.0)
    assert mapped[0, 1] == pytest.approx(30.0)
    assert meta["coordinate_scale_factor"]["x"] == pytest.approx(2.0)
    assert meta["coordinate_scale_factor"]["y"] == pytest.approx(2.0)


def test_confirmed_synthetic_card_output_is_1000x631(tmp_path: Path) -> None:
    path = tmp_path / "synthetic_card.jpg"
    cv2.imwrite(str(path), _synthetic_cool_card())
    outcome = run_applicant_dl_opencv(path)
    assert outcome.success is True
    assert outcome.jpeg_bytes
    arr = cv2.imdecode(np.frombuffer(outcome.jpeg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert arr is not None
    assert arr.shape[1] == TARGET_W == 1000
    assert arr.shape[0] == TARGET_H == 631
    assert outcome.debug.get("final_warp_source") == "original_pixels"
    assert outcome.debug.get("final_processed_dimensions") == {"width": 1000, "height": 631}
    assert outcome.debug.get("detection_source_dimensions") == {"width": 1400, "height": 900}
    assert outcome.debug.get("dark_pixel_180_enabled") is False
    assert outcome.debug.get("original_source_dimensions") == {"width": 1400, "height": 900}
    scale = outcome.debug.get("coordinate_scale_factor") or {}
    assert scale.get("x") == pytest.approx(1.0)
    assert scale.get("y") == pytest.approx(1.0)


@pytest.mark.skipif(_private_img6446() is None, reason=_PRIVATE_SKIP)
def test_private_img6446_canny_working_scale_1544(monkeypatch) -> None:
    """Operator battery — not a hermetic CI gate. Requires private fixture. Old engine (rollback switch)."""
    monkeypatch.setenv("DL_GEOMETRY_ENGINE", "legacy")
    src = _private_img6446()
    assert src is not None
    _work, temp_path, meta = _prepare_working_copy(src)
    try:
        shape = meta["opencv_input_shape"]
        orig = meta["original_input_shape"]
        assert orig["height"] == 2400
        assert orig["width"] == 1350
        assert shape["height"] == 1544
        assert 860 <= shape["width"] <= 880
        assert meta["working_copy_downscaled"] is True
    finally:
        _cleanup_working_copy(temp_path)

    outcome = run_applicant_dl_opencv(src, "CDL_BACK")
    assert outcome.success is True
    assert outcome.debug.get("rough_locator_used") == "CANNY"
    assert outcome.debug.get("opencv_input_shape", {}).get("height") == 1544
    assert outcome.debug.get("final_warp_source") == "original_pixels"
    assert outcome.debug.get("detection_source_dimensions", {}).get("height") == 1544
    assert outcome.debug.get("original_source_dimensions") == {"width": 1350, "height": 2400}
    assert outcome.jpeg_bytes
    arr = cv2.imdecode(np.frombuffer(outcome.jpeg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert arr is not None
    assert arr.shape[1] == TARGET_W
    assert arr.shape[0] == TARGET_H
    assert outcome.debug.get("final_processed_dimensions") == {"width": TARGET_W, "height": TARGET_H}


@pytest.mark.skipif(_private_img6446() is None, reason=_PRIVATE_SKIP)
def test_private_img6446_processed_back_pdf417_fields(tmp_path: Path) -> None:
    """Operator battery — not a hermetic CI gate. Requires private fixture."""
    src = _private_img6446()
    assert src is not None
    outcome = run_applicant_dl_opencv(src, "CDL_BACK")
    assert outcome.success is True
    assert outcome.jpeg_bytes
    out = tmp_path / "processed.jpg"
    out.write_bytes(outcome.jpeg_bytes)
    from app.services.dl_pdf417 import (
        aamva_intake_from_pdf417_text,
        decode_pdf417_barcode_with_trace,
        meaningful_license_field_count,
    )

    text, _meta = decode_pdf417_barcode_with_trace(out, mode="applicant_two_phase")
    assert text
    fields = meaningful_license_field_count(aamva_intake_from_pdf417_text(text))
    assert fields >= 15
    assert outcome.debug.get("final_warp_source") == "original_pixels"
    assert outcome.debug.get("dark_pixel_180_enabled") is True


def _decode_processed_fields(jpeg_bytes: bytes, tmp_path: Path) -> tuple[int, str | None]:
    from app.services.dl_pdf417 import (
        aamva_intake_from_pdf417_text,
        decode_pdf417_barcode_with_trace,
        meaningful_license_field_count,
    )

    out = tmp_path / "processed.jpg"
    out.write_bytes(jpeg_bytes)
    text, _meta = decode_pdf417_barcode_with_trace(out, mode="applicant_two_phase")
    if not text:
        return 0, None
    return meaningful_license_field_count(aamva_intake_from_pdf417_text(text)), text


@pytest.mark.skipif(not _LIVE_0084.is_file(), reason="live 1800x2400 IMG_0084 original not on host")
def test_live_img0084_original_pixel_warp_pdf417_succeeds(tmp_path: Path) -> None:
    outcome = run_applicant_dl_opencv(_LIVE_0084, "CDL_BACK")
    assert outcome.success is True
    assert outcome.jpeg_bytes
    assert outcome.debug.get("final_warp_source") == "original_pixels"
    assert outcome.debug.get("original_source_dimensions") == {"width": 1800, "height": 2400}
    assert outcome.debug.get("detection_source_dimensions", {}).get("height") == 1544
    scale = outcome.debug.get("coordinate_scale_factor") or {}
    assert scale.get("x") == pytest.approx(1800 / 1158, rel=1e-4)
    assert scale.get("y") == pytest.approx(2400 / 1544, rel=1e-4)
    assert outcome.debug.get("final_processed_dimensions") == {"width": 1000, "height": 631}
    assert hashlib.sha256(outcome.jpeg_bytes).hexdigest() != _OLD_0084_WORKING_COPY_WARP_SHA
    arr = cv2.imdecode(np.frombuffer(outcome.jpeg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert arr is not None
    assert arr.shape[:2] == (TARGET_H, TARGET_W)
    fields, text = _decode_processed_fields(outcome.jpeg_bytes, tmp_path)
    assert text
    assert fields >= 15
    from app.services.dl_pdf417 import aamva_intake_from_pdf417_text

    payload = aamva_intake_from_pdf417_text(text)
    assert payload.get("sex") == "M"


@pytest.mark.skipif(not _LIVE_6446.is_file(), reason="live IMG_6446 original not on host")
def test_live_img6446_original_pixel_warp_pdf417_succeeds(tmp_path: Path) -> None:
    outcome = run_applicant_dl_opencv(_LIVE_6446, "CDL_BACK")
    assert outcome.success is True
    assert outcome.jpeg_bytes
    assert outcome.debug.get("final_warp_source") == "original_pixels"
    assert outcome.debug.get("rough_locator_used") == "CANNY"
    assert outcome.debug.get("final_processed_dimensions") == {"width": 1000, "height": 631}
    fields, text = _decode_processed_fields(outcome.jpeg_bytes, tmp_path)
    assert text
    assert fields >= 15
    from app.services.dl_pdf417 import aamva_intake_from_pdf417_text

    payload = aamva_intake_from_pdf417_text(text)
    assert payload.get("sex") == "F"


def _right_darker_landscape() -> np.ndarray:
    """Light left / dark right — the production FRONT false-positive pattern."""
    img = np.full((200, 400, 3), 200, dtype=np.uint8)
    img[:, 220:] = 20
    return img


def test_front_dark_pixel_180_is_not_applied() -> None:
    src = _right_darker_landscape()
    out = ensure_landscape_upright_for_dl(src, apply_dark_pixel_180=False)
    assert out.shape == src.shape
    assert np.array_equal(out, src)


def test_back_dark_pixel_180_still_applied() -> None:
    src = _right_darker_landscape()
    out = ensure_landscape_upright_for_dl(src, apply_dark_pixel_180=True)
    assert out.shape == src.shape
    assert not np.array_equal(out, src)
    assert np.array_equal(out, cv2.rotate(src, cv2.ROTATE_180))


def test_landscape_normalization_still_rotates_portrait_90() -> None:
    src = np.full((400, 200, 3), 80, dtype=np.uint8)
    out = ensure_landscape_upright_for_dl(src, apply_dark_pixel_180=False)
    assert out.shape[1] >= out.shape[0]
    assert out.shape == (200, 400, 3)


def test_manual_rotate_processed_jpeg_keeps_no_geometry_pass() -> None:
    src = np.zeros((631, 1000, 3), dtype=np.uint8)
    src[0:40, :, :] = (255, 0, 0)
    src[40:80, :, :] = (0, 255, 0)
    jpeg = encode_processed_jpeg(src)
    rot90 = rotate_processed_dl_jpeg_bytes(jpeg, 90)
    rot180 = rotate_processed_dl_jpeg_bytes(jpeg, 180)
    rot270 = rotate_processed_dl_jpeg_bytes(jpeg, 270)
    a90 = cv2.imdecode(np.frombuffer(rot90, dtype=np.uint8), cv2.IMREAD_COLOR)
    a180 = cv2.imdecode(np.frombuffer(rot180, dtype=np.uint8), cv2.IMREAD_COLOR)
    a270 = cv2.imdecode(np.frombuffer(rot270, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert a90 is not None and a180 is not None and a270 is not None
    assert a90.shape[:2] == (1000, 631)
    assert a180.shape[:2] == (631, 1000)
    assert a270.shape[:2] == (1000, 631)
    identity = rotate_processed_dl_jpeg_bytes(jpeg, 0)
    assert identity == jpeg


_WOOD_FRONT = Path("/home/admin/dl_ori_exp/front_on_wood_20260910_original.jpg")


@pytest.mark.skipif(not _WOOD_FRONT.is_file(), reason="production upright FRONT fixture not on host")
def test_production_upright_front_is_not_auto_flipped_180() -> None:
    outcome = run_applicant_dl_opencv(_WOOD_FRONT, "CDL_FRONT")
    assert outcome.success is True
    assert outcome.jpeg_bytes
    assert outcome.debug.get("dark_pixel_180_enabled") is False
    arr = cv2.imdecode(np.frombuffer(outcome.jpeg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert arr is not None
    top = float(arr[:40].mean())
    bot = float(arr[-40:].mean())
    # Upright Ontario header is the darker blue band at the top.
    assert top < bot


# ---- full-frame fallback (2026-12-07): an image that is already just the card ----------------------------------------
def _flat_card_image(w, h):
    import cv2
    import numpy as np

    img = np.full((h, w, 3), (205, 230, 215), dtype=np.uint8)
    cv2.rectangle(img, (int(w * 0.05), int(h * 0.1)), (int(w * 0.3), int(h * 0.7)), (90, 90, 90), -1)  # portrait block
    for i in range(6):
        cv2.putText(img, "SAMPLE LICENCE LINE %d" % i, (int(w * 0.35), int(h * (0.2 + i * 0.1))),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.4, (20, 20, 20), 3)
    return img


def test_full_frame_card_is_accepted_and_the_switch_restores_original_behaviour(monkeypatch):
    monkeypatch.setenv("DL_GEOMETRY_ENGINE", "legacy")  # old engine's full-frame fallback (rollback switch)
    from app.services import applicant_dl_opencv as m

    img = _flat_card_image(1800, 1129)  # ratio 1.594: the image is the card
    monkeypatch.setattr(m, "_search_confirmed_seed", lambda *a, **k: (None, None))  # both locators find nothing
    result, final = m.process_driver_license_image(img)
    assert result.post_validation_pass and result.report["full_frame_fallback"] is True
    assert final.shape[1] == m.TARGET_W and final.shape[0] == m.TARGET_H
    monkeypatch.setenv("DL_FULL_FRAME_FALLBACK", "0")
    off, _ = m.process_driver_license_image(img)
    assert not off.post_validation_pass and off.report["status"] == "FOUR_CORNERS_NOT_CONFIRMED"


def test_full_frame_fallback_refuses_a_non_card_shape_and_a_blank_image():
    from app.services import applicant_dl_opencv as m
    import numpy as np

    assert m._full_frame_card_candidate(_flat_card_image(1000, 1000)) is None  # square: not a licence shape
    assert m._full_frame_card_candidate(np.full((1129, 1800, 3), 200, dtype=np.uint8)) is None  # flat: not a card
    portrait = m._full_frame_card_candidate(_flat_card_image(1129, 1800))
    assert portrait is not None and portrait["orientation"] == "cw90"


def test_full_frame_fallback_refuses_a_three_by_two_photo():
    from app.services import applicant_dl_opencv as m

    assert m._full_frame_card_candidate(_flat_card_image(1800, 1200)) is None  # 3:2 camera photo, 5.4% off the card ratio
    assert m._full_frame_card_candidate(_flat_card_image(1800, 1129)) is not None


# ---- card-ratio refinement (2026-12-07): a box locked onto inner print lines would cut the top/bottom of the card ----------
def _card_with_inner_lines():
    import cv2
    import numpy as np
    from app.services import applicant_dl_opencv as m

    img = np.full((900, 1400, 3), 36, np.uint8)
    x0, y0, w = 200, 150, 1000
    h = int(round(w / m.DL_ASPECT))
    cv2.rectangle(img, (x0, y0), (x0 + w, y0 + h), (225, 235, 220), -1)
    cv2.line(img, (x0, y0 + 60), (x0 + w, y0 + 60), (40, 40, 40), 6)
    cv2.line(img, (x0, y0 + h - 60), (x0 + w, y0 + h - 60), (40, 40, 40), 6)
    rough = np.array([[x0, y0 + 40], [x0 + w, y0 + 40], [x0 + w, y0 + h - 40], [x0, y0 + h - 40]], np.float32)
    return img, rough


def test_ratio_refine_moves_edges_out_to_the_real_card_edges():
    from app.services import applicant_dl_opencv as m

    img, rough = _card_with_inner_lines()
    corners, diag, support = m._confirm_all_four_corners(img, rough)
    assert corners is not None and diag["ratio"] > 1.8  # locked onto the printed lines: too wide
    refined = m._refine_to_card_ratio(img, corners, diag, support)
    assert refined is not None
    assert abs(refined["diagnostics"]["ratio"] - m.DL_ASPECT) / m.DL_ASPECT < 0.02
    assert refined["diagnostics"]["ratio_refine_moved_sides"] == ["bottom", "top"]


def test_ratio_refine_leaves_a_correct_box_alone_and_the_switch_turns_it_off(monkeypatch):
    import numpy as np
    from app.services import applicant_dl_opencv as m

    img, _rough = _card_with_inner_lines()
    h = int(round(1000 / m.DL_ASPECT))
    good = np.array([[200, 150], [1200, 150], [1200, 150 + h], [200, 150 + h]], np.float32)
    corners, diag, support = m._confirm_all_four_corners(img, good)
    assert corners is not None and m._refine_to_card_ratio(img, corners, diag, support) is None  # already card-shaped
    monkeypatch.setenv("DL_RATIO_REFINE", "0")
    assert m._ratio_refine_enabled() is False


# ---- narrow edge-search fallback + OCR orientation (owner 2026-12-07) --------------------------------------------------
def test_narrow_search_runs_only_after_the_normal_path_fails(monkeypatch):
    monkeypatch.setenv("DL_GEOMETRY_ENGINE", "legacy")  # old engine's narrow search (rollback switch)
    import numpy as np
    from app.services import applicant_dl_opencv as m

    calls: list = []

    def fake_search(image, seed_fn, *, locator_name, search_px_override=None):
        calls.append((locator_name, search_px_override))
        return None, None

    monkeypatch.setattr(m, "_search_confirmed_seed", fake_search)
    monkeypatch.setenv("DL_FULL_FRAME_FALLBACK", "0")
    img = np.zeros((900, 1400, 3), np.uint8)
    result, _ = m.process_driver_license_image(img)
    assert not result.post_validation_pass
    # normal HSV, normal Canny first (no override), then the 10 px attempts
    assert calls[:2] == [("HSV", None), ("CANNY", None)]
    assert calls[2:] == [("HSV", 10), ("CANNY", 10)]
    calls.clear()
    monkeypatch.setenv("DL_NARROW_SEARCH", "0")
    m.process_driver_license_image(img)
    assert calls == [("HSV", None), ("CANNY", None)]  # switch off: original behaviour


def _text_card(w=1000, h=631):
    import cv2
    import numpy as np

    img = np.full((h, w, 3), 245, np.uint8)
    for i, word in enumerate(["DRIVER LICENCE", "SAMPLE HOLDER", "ADDRESS STREET", "EXPIRES ISSUED", "CLASS RESTRICTIONS"]):
        cv2.putText(img, word, (60, 100 + i * 100), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (10, 10, 10), 3, cv2.LINE_AA)
    return img


def _tesseract_present():
    import shutil

    return shutil.which("tesseract") is not None


import pytest as _pytest_orient


@_pytest_orient.mark.skipif(not _tesseract_present(), reason="tesseract not installed")
def test_orientation_ocr_uprights_a_sideways_card_and_keeps_landscape_and_portrait_sizes():
    import cv2
    from app.services.applicant_dl_orientation import orient_dl_front

    card = _text_card()
    same, deg, status = orient_dl_front(card)
    assert (deg, status) == (0, "already_upright") and same.shape[:2] == (631, 1000)
    sideways = cv2.rotate(card, cv2.ROTATE_90_COUNTERCLOCKWISE)  # a portrait licence read sideways
    fixed, deg, status = orient_dl_front(sideways)
    assert status == "applied" and deg == 90
    assert fixed.shape[:2] == (631, 1000)  # rotating the 631x1000 image back gives the landscape card
    upside = cv2.rotate(card, cv2.ROTATE_180)
    fixed, deg, status = orient_dl_front(upside)
    assert (deg, status) == (180, "applied")


def test_orientation_ocr_leaves_the_image_alone_when_unavailable_or_uncertain(monkeypatch):
    import numpy as np
    from app.services import applicant_dl_orientation as o

    card = _text_card()

    def boom(*a, **k):
        raise FileNotFoundError("tesseract")

    monkeypatch.setattr(o.subprocess, "run", boom)
    out, deg, status = o.orient_dl_front(card)
    assert (deg, status) == (0, "unavailable") and out is card
    blank = np.full((631, 1000, 3), 200, np.uint8)
    monkeypatch.undo()
    if _tesseract_present():
        out, deg, status = o.orient_dl_front(blank)
        assert (deg, status) == (0, "uncertain") and out is blank


@_pytest_orient.mark.parametrize("side,deg,turned", [("CDL_BACK", 180, True), ("CDL_BACK", 90, False), ("CDL_FRONT", 90, True)])
def test_ocr_orients_both_sides_but_never_turns_a_back_sideways(tmp_path, monkeypatch, side, deg, turned):
    from app.services import applicant_dl_preprocess as pre

    src = tmp_path / "card.jpg"
    cv2.imwrite(str(src), _synthetic_cool_card())
    seen = []

    def fake(image):
        seen.append(image)
        return np.rot90(image, -deg // 90).copy(), deg, "applied"

    monkeypatch.setenv("DL_OCR_ORIENTATION", "1")
    monkeypatch.setattr(pre, "orient_dl_front", fake)
    outcome = pre.run_applicant_dl_opencv(src, side)
    assert outcome.success and len(seen) == 1
    assert outcome.debug["orientation_ocr_rotate_cw_deg"] == (deg if turned else 0)
