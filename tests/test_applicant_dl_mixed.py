"""Mixed-method DL detector (docs/dl V3 port) behind the existing engine.

Hermetic tests: no-card images still fail honestly, the kill switch restores the previous result, coordinate helpers.
Private battery tests (skip when the private fixtures are not installed): IMG_8820 inner-panel correction and
IMG_6446 unchanged.
"""
from __future__ import annotations

import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from app.services import applicant_dl_mixed as mixed
from app.services.applicant_dl_opencv import process_driver_license_image, rotate_image
from app.services.applicant_dl_preprocess import run_applicant_dl_opencv

_PRIVATE = Path((os.environ.get("DL_PRIVATE_FIXTURE_DIR") or "/home/admin/private_test_fixtures/dl").strip())


def _private(name: str) -> Path:
    path = _PRIVATE / name
    if not path.is_file():
        pytest.skip("private DL regression fixture not installed")
    return path


def _blank_licence_shaped() -> np.ndarray:
    return np.full((631, 1000, 3), 128, np.uint8)


def _wood_no_card() -> np.ndarray:
    yy, xx = np.mgrid[0:1200, 0:1600]
    g = (np.sin(xx / 9 + np.sin(yy / 60) * 3) * 25 + 130).astype(np.float32)
    return np.dstack([g * 0.55, g * 0.75, g]).clip(0, 255).astype(np.uint8)


def _printed_form() -> np.ndarray:
    rng = np.random.default_rng(7)
    p = (np.full((1600, 1200, 3), 235, np.float32) + rng.normal(0, 4, (1600, 1200, 3))).clip(0, 255).astype(np.uint8)
    for x, y, w, h in [(100, 150, 1000, 300), (100, 520, 480, 303), (620, 520, 480, 303), (100, 900, 1000, 500)]:
        cv2.rectangle(p, (x, y), (x + w, y + h), (40, 40, 40), 4)
        for k in range(5):
            cv2.line(p, (x + 30, y + 40 + k * 50), (x + w - 60, y + 40 + k * 50), (120, 120, 120), 3)
    return p


@pytest.mark.parametrize("make", [_blank_licence_shaped, _wood_no_card, _printed_form])
def test_no_card_images_still_fail_honestly(make, monkeypatch):
    monkeypatch.setenv("DL_MIXED_DETECTOR", "1")
    result, _ = process_driver_license_image(make())
    assert result.post_validation_pass is False
    assert result.report["mixed_detector_check"]["ran"] is False  # never a last resort


def test_mixed_boxes_on_no_card_images_fail_the_gates():
    for img in (_blank_licence_shaped(), _wood_no_card(), _printed_form()):
        top, _ = mixed.detect_mixed(img)
        assert top is None or mixed.passes_gates(top)[0] is False


def test_kill_switch_skips_the_mixed_detector(monkeypatch):
    monkeypatch.setenv("DL_MIXED_DETECTOR", "0")
    result, _ = process_driver_license_image(_blank_licence_shaped())
    assert result.report["mixed_detector_check"] == {"enabled": False, "ran": False, "result": None}


def test_detector_never_returns_a_full_frame_candidate():
    top, info = mixed.detect_mixed(_blank_licence_shaped())
    assert top is None or top["name"] != "full-frame"
    assert info["mixed_version"] == mixed.MIXED_VERSION


def test_gates_reject_bad_shapes():
    base = {"q": np.float32([[0, 0], [1586, 0], [1586, 1000], [0, 1000]]), "ratio": 1.586, "area": 0.3, "wide": 50.0}
    assert mixed.passes_gates(base) == (True, "ok")
    assert mixed.passes_gates({**base, "ratio": 1.98})[1] == "ratio"
    assert mixed.passes_gates({**base, "area": 0.9})[1] == "area"
    assert mixed.passes_gates({**base, "wide": 5.0})[1] == "weak_edges"


@pytest.mark.parametrize("orientation", ["original", "cw90", "ccw90", "rotate180"])
def test_from_oriented_inverts_rotate_image(orientation):
    h, w = 300, 500
    img = np.zeros((h, w), np.uint8)
    img[40, 70] = 255
    rotated = rotate_image(img, orientation)
    ys, xs = np.nonzero(rotated)
    back = mixed.from_oriented([[xs[0], ys[0]]] * 4, orientation, w, h)
    assert back[0].tolist() == [70.0, 40.0]


def test_to_oriented_puts_the_long_side_across():
    tall = np.float32([[100, 100], [400, 100], [400, 576], [100, 576]])  # card standing upright in a portrait photo
    orientation, q = mixed.to_oriented(tall, 600, 800)
    assert orientation == "cw90"
    top = np.linalg.norm(q[1] - q[0])
    side = np.linalg.norm(q[2] - q[1])
    assert top > side


def test_img8820_inner_panel_is_replaced_by_the_whole_card(monkeypatch):
    path = _private("IMG_8820_ontario_back_velvet.jpg")
    monkeypatch.setenv("DL_MIXED_DETECTOR", "1")
    out = run_applicant_dl_opencv(path, "CDL_BACK")
    assert out.success
    assert out.debug["rough_locator_used"] == "MIXED"
    assert out.debug["mixed_detector_used"] == "inner_panel_correction"
    assert 0.20 < out.debug["confirmed_polygon_area"] < 0.30
    assert 1.55 < out.debug["final_ratio"] < 1.65
    assert out.debug["final_processed_dimensions"] == {"width": 1000, "height": 631}
    assert out.debug["final_warp_source"] == "original_pixels"


def test_img6446_unchanged_by_the_mixed_detector(monkeypatch):
    path = _private("IMG_6446_normalized.jpg")
    results = {}
    for mode in ("0", "1"):
        monkeypatch.setenv("DL_MIXED_DETECTOR", mode)
        out = run_applicant_dl_opencv(path, "CDL_FRONT")
        assert out.success
        results[mode] = (out.debug["rough_locator_used"], out.debug["corners_tl_tr_br_bl"])
    assert results["0"] == results["1"]
    assert results["1"][0] == "CANNY"


def test_an_error_in_the_mixed_check_keeps_the_existing_result(monkeypatch):
    from app.services import applicant_dl_opencv as m

    img = cv2.imread(str(Path(__file__).parent / "fixtures/dl/specimen/alex_citydriver_back_photo.jpg"))
    s = 1544 / max(img.shape[:2])
    img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    monkeypatch.setenv("DL_MIXED_DETECTOR", "1")
    monkeypatch.setattr(mixed, "box_features", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    broken, _ = m.process_driver_license_image(img)
    monkeypatch.setenv("DL_MIXED_DETECTOR", "0")
    off, _ = m.process_driver_license_image(img)
    assert broken.post_validation_pass and broken.report["mixed_detector_check"]["result"] == "error:RuntimeError"
    assert broken.report["corners_tl_tr_br_bl"] == off.report["corners_tl_tr_br_bl"]
