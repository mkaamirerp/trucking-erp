"""One scanning engine, two profiles (owner 2026-12-10). Generated images only; no database."""
import io

import cv2
import numpy as np
import pytest
from PIL import Image

from app.core.upload_gate import UploadRejected
from app.services import scanner
from app.services.scanner.paper_detect import detect_paper

CORNERS = [[200, 220], [1000, 180], [1060, 1400], [150, 1440]]  # in a 1200 x 1600 photo


def _photo(corners=CORNERS) -> np.ndarray:
    img = np.full((1600, 1200, 3), 45, np.uint8)
    cv2.fillConvexPoly(img, np.array(corners), (232, 234, 236))
    for y in range(380, 1200, 60):
        cv2.putText(img, "Item 01  Pallets 12  Weight 40197 lb", (300, y), cv2.FONT_HERSHEY_SIMPLEX, 1, (30, 30, 30), 2)
    return img


def _jpeg(img) -> bytes:
    return scanner.encode_jpeg(img)


def test_licence_uploads_use_dl_and_everything_else_uses_document():
    for purpose in ("CDL_FRONT", "CDL_BACK", "CDL_TEMPORARY"):
        assert scanner.profile_for_purpose(purpose) == "dl"
    for purpose in ("DOT_MEDICAL", "MVR", "POD", "FUEL_RECEIPT", None):
        assert scanner.profile_for_purpose(purpose) == "document"


def test_general_upload_defaults_to_document_and_unknown_profile_is_refused():
    assert scanner.parse_profile(None) == "document"
    with pytest.raises(scanner.ScanError):
        scanner.parse_profile("passport")


def test_clear_page_is_found_cropped_and_enhanced_keeping_its_own_shape():
    data = _jpeg(_photo())
    original = bytes(data)
    result = scanner.scan(data)
    assert (result.status, result.confidence, result.enhanced) == ("cropped", "high", True)
    assert np.abs(np.array(result.corners) * [1200, 1600] - CORNERS).max() < 12
    w, h = Image.open(io.BytesIO(result.jpeg)).size
    assert 1.25 < h / w < 1.6  # a page, not forced to the 1.586 landscape card
    assert data == original


def test_no_page_asks_the_user_and_crops_nothing():
    result = scanner.scan(_jpeg(np.full((900, 700, 3), 120, np.uint8)))
    assert result.status == "needs_adjustment" and result.jpeg is None and len(result.corners) == 4


def test_user_corners_recrop_and_skip():
    data = _jpeg(_photo())
    mine = [[0.1, 0.1], [0.9, 0.1], [0.9, 0.6], [0.1, 0.6]]
    assert Image.open(io.BytesIO(scanner.scan(data, corners=mine).jpeg)).size == pytest.approx((960, 800), abs=2)
    skipped = scanner.scan(data, crop=False)
    assert (skipped.status, skipped.enhanced) == ("not_cropped", False)
    assert Image.open(io.BytesIO(skipped.jpeg)).size == (1200, 1600)


@pytest.mark.parametrize("bad", [[[0, 0]] * 3, [[0, 0], [2, 0], [2, 2], [0, 2]], [[0.5, 0.5]] * 4,
                                 [[0.1, 0.1], [0.9, 0.9], [0.9, 0.1], [0.1, 0.9]]])
def test_bad_corners_are_refused(bad):
    with pytest.raises(scanner.ScanError):
        scanner.scan(_jpeg(_photo()), corners=bad)


@pytest.mark.parametrize("data", [b"not a photo", b"%PDF-1.4 hello"])
def test_files_that_are_not_photos_are_refused(data):
    with pytest.raises((UploadRejected, scanner.ScanError)):
        scanner.scan(data)


def test_page_running_off_the_photo_is_low_confidence():
    found = detect_paper(_photo([[500, 220], [1199, 180], [1199, 1400], [450, 1440]]))
    assert found["confidence"] == "low" and found["reasons"]


def test_ontario_enhancement_is_off_until_the_owner_confirms_it():
    assert scanner.DL_ENHANCE_DEFAULT is False
