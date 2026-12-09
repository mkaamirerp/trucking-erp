"""V3 mixed detector as the primary DL geometry engine (owner instruction 2026-12-08).

Hermetic tests: V3 runs on every photo without the old engine, honest failure on no-card images, ratio alone never
accepts a full frame, the outer-boundary rule (specimen front: whole card with its header band, not the white body),
the rollback switch, coordinate helpers.
Private battery tests (skip when the private fixtures are not installed): IMG_8820 whole card, IMG_6446 same card as
the old engine.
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
_SPECIMEN = Path(__file__).parent / "fixtures/dl/specimen"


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


def _plain_rectangle_on_desk() -> np.ndarray:
    rng = np.random.default_rng(3)
    p = (np.full((1158, 1544, 3), (60, 90, 120), np.float32) + rng.normal(0, 3, (1158, 1544, 3))).clip(0, 255).astype(np.uint8)
    cv2.rectangle(p, (420, 330), (1120, 771), (60, 140, 210), -1)  # card-shaped (1.587), nothing printed on it
    return p


@pytest.fixture(autouse=True)
def _v3_engine(monkeypatch):
    monkeypatch.setenv("DL_GEOMETRY_ENGINE", "v3")


@pytest.mark.parametrize("make", [_blank_licence_shaped, _wood_no_card, _printed_form, _plain_rectangle_on_desk])
def test_no_card_images_fail_honestly(make):
    result, _ = process_driver_license_image(make())
    assert result.post_validation_pass is False
    assert result.report["geometry_engine"] == "v3"
    assert result.report["hsv_locator_attempted"] is False  # the old engine is not consulted


def test_ratio_alone_never_accepts_a_full_frame():
    blank = _blank_licence_shaped()
    rows, lab = mixed.v3_candidates(blank)
    assert any(r["name"] == "full-frame" for r in rows)  # the sandbox still proposes it
    card, info = mixed.select_card(rows, blank, lab)
    assert card is None and "full_frame" not in info["selection_path"]


def test_full_frame_needs_print_in_every_quarter_and_no_card_box():
    img = np.full((631, 1000, 3), 225, np.uint8)
    ff = {"q": np.float32([[0, 0], [999, 0], [999, 630], [0, 630]]), "name": "full-frame", "ratio": 1.585, "area": 0.997, "wide": 0.0}
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    assert mixed.select_card([ff], img, lab)[0] is None  # licence-shaped but nothing printed
    for y in range(60, 600, 45):
        cv2.putText(img, "DL 0123 4567 CLASS A EXP 2030 01 01", (30, y), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (40, 40, 40), 2)
    card, info = mixed.select_card([ff], img, lab)
    assert card is ff and info["selection_path"] == ["full_frame"]
    half = img.copy()
    half[:, 500:] = 225  # print on the left half only
    assert mixed.select_card([ff], half, lab)[0] is None


def test_outer_boundary_takes_the_whole_card_not_the_white_body():
    """Specimen front: the sandbox's top box is the white body under the blue header band (ratio 1.85)."""
    out = run_applicant_dl_opencv(_SPECIMEN / "alex_citydriver_front_photo.jpg", "CDL_FRONT")
    assert out.success
    assert out.debug["rough_locator_used"] == "V3"
    assert 0.30 < out.debug["confirmed_polygon_area"] < 0.36
    assert 1.50 < out.debug["final_ratio"] < 1.66
    assert out.debug["final_processed_dimensions"] == {"width": 1000, "height": 631}
    assert out.debug["final_warp_source"] == "original_pixels"


def test_specimen_back_photo_card_and_barcode():
    from app.services.dl_pdf417 import aamva_intake_from_pdf417_text, decode_pdf417_barcode_with_trace, meaningful_license_field_count

    out = run_applicant_dl_opencv(_SPECIMEN / "alex_citydriver_back_photo.jpg", "CDL_BACK")
    assert out.success and out.debug["rough_locator_used"] == "V3"
    assert out.debug["final_processed_dimensions"] == {"width": 1000, "height": 631}
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".jpg") as f:
        f.write(out.jpeg_bytes)
        f.flush()
        r = decode_pdf417_barcode_with_trace(Path(f.name))
    text = r[0] if isinstance(r, tuple) else r
    assert text and meaningful_license_field_count(aamva_intake_from_pdf417_text(text)) >= 20


def test_rollback_switch_runs_the_old_engine_only(monkeypatch):
    img = cv2.imread(str(_SPECIMEN / "alex_citydriver_back_photo.jpg"))
    monkeypatch.setenv("DL_GEOMETRY_ENGINE", "legacy")
    old, _ = process_driver_license_image(img)
    assert old.report["geometry_engine"] == "legacy" and old.report["v3"] == {}
    assert old.report["rough_locator_used"] in {"HSV", "CANNY"}
    monkeypatch.setenv("DL_GEOMETRY_ENGINE", "v3")
    new, _ = process_driver_license_image(img)
    assert new.report["geometry_engine"] == "v3" and new.report["v3"]["v3_version"] == mixed.MIXED_VERSION
    a = mixed._order(np.float32(old.report["corners_tl_tr_br_bl"]))
    b = mixed._order(np.float32(new.report["corners_tl_tr_br_bl"]))
    assert mixed.polygon_iou(a, b) > 0.95  # same card; corners are in each engine's own rotated frame


def _back_on_light_background() -> tuple[np.ndarray, np.ndarray]:
    """Licence back 800x504 on a light desk, white margin under the barcode. Returns (photo, box stopped at the barcode)."""
    rng = np.random.default_rng(11)
    p = np.full((900, 1200, 3), 218, np.float32)
    p[200:704, 200:1000] = 238
    for x in range(230, 970, 9):
        p[560:668, x:x + 5] = 20  # barcode ending 36 px above the card's bottom edge
    p = (p + rng.normal(0, 1.5, p.shape)).clip(0, 255).astype(np.uint8)
    return p, np.float32([[200, 200], [999, 200], [999, 668], [200, 668]])


def test_ratio_refine_finds_the_faint_bottom_edge_below_the_barcode():
    img, short_box = _back_on_light_background()
    moved = mixed.refine_to_card_ratio(cv2.cvtColor(img, cv2.COLOR_BGR2LAB), short_box)
    assert moved is not None
    assert abs(float(moved["q"][:, 1].max()) - 704) <= 4
    assert abs(float(moved["q"][:, 1].min()) - 200) <= 1  # the good top edge does not move
    assert abs(moved["ratio"] - mixed.DL_ASPECT_SANDBOX) < 0.03


def test_ratio_refine_never_stretches_without_a_real_edge():
    img, short_box = _back_on_light_background()
    img[668:, :] = 238  # nothing below: no edge to find
    img[:200, :] = 238
    assert mixed.refine_to_card_ratio(cv2.cvtColor(img, cv2.COLOR_BGR2LAB), short_box) is None


def test_ratio_refine_leaves_a_card_shaped_box_alone():
    img, _ = _back_on_light_background()
    good = np.float32([[200, 200], [999, 200], [999, 703], [200, 703]])
    assert mixed.refine_to_card_ratio(cv2.cvtColor(img, cv2.COLOR_BGR2LAB), good) is None


def test_card_check_rejects_bad_shapes():
    img = np.full((800, 1200, 3), 200, np.uint8)
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    pm = np.zeros(img.shape[:2], bool)
    base = {"q": np.float32([[100, 100], [735, 100], [735, 500], [100, 500]]), "name": "x", "ratio": 1.586, "area": 0.26, "wide": 50.0}
    assert mixed.card_check({**base, "ratio": 1.30}, lab, pm) == "ratio"  # face-photo shape
    assert mixed.card_check({**base, "ratio": 1.85}, lab, pm) == "ratio"  # white body without its header band
    assert mixed.card_check({**base, "area": 0.05}, lab, pm) == "small"
    assert mixed.card_check({**base, "wide": 5.0}, lab, pm) == "weak_edges"
    assert mixed.card_check({**base, "name": "full-frame"}, lab, pm) == "full_frame"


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


def test_img8820_whole_card_not_the_printed_panel():
    path = _private("IMG_8820_ontario_back_velvet.jpg")
    out = run_applicant_dl_opencv(path, "CDL_BACK")
    assert out.success
    assert out.debug["rough_locator_used"] == "V3"
    assert 0.20 < out.debug["confirmed_polygon_area"] < 0.30
    assert 1.55 < out.debug["final_ratio"] < 1.65
    assert out.debug["final_processed_dimensions"] == {"width": 1000, "height": 631}
    assert out.debug["final_warp_source"] == "original_pixels"


def test_img6446_same_card_as_the_old_engine(monkeypatch):
    path = _private("IMG_6446_normalized.jpg")
    boxes = {}
    for engine in ("legacy", "v3"):
        monkeypatch.setenv("DL_GEOMETRY_ENGINE", engine)
        out = run_applicant_dl_opencv(path, "CDL_FRONT")
        assert out.success and out.debug["final_processed_dimensions"] == {"width": 1000, "height": 631}
        boxes[engine] = out.debug["confirmed_polygon_area"]
    assert abs(boxes["legacy"] - boxes["v3"]) < 0.01
