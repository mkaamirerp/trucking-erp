"""Uploads: only JPEG, PNG, HEIC and WebP photos, plus PDF for documents (owner 2026-12-10)."""
import io

import pytest
from PIL import Image

from app.core.upload_gate import UploadRejected, check_upload, sniff


def _photo(fmt: str) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (640, 480), (30, 90, 160)).save(out, fmt)
    return out.getvalue()


@pytest.mark.parametrize("fmt,name,ctype", [("JPEG", "licence.jpg", "image/jpeg"), ("PNG", "licence.png", "image/png"),
                                             ("WEBP", "licence.webp", "image/webp")])
@pytest.mark.parametrize("allow_pdf", [True, False])
def test_phone_photos_are_accepted_as_they_are(fmt, name, ctype, allow_pdf):
    data = _photo(fmt)
    assert check_upload(data, name, allow_pdf=allow_pdf) == (data, name, ctype)


def test_iphone_heic_is_converted_to_jpeg():
    data = _photo("HEIF")
    assert sniff(data) == "heic"
    body, name, ctype = check_upload(data, "IMG_4021.HEIC", allow_pdf=False)
    assert (sniff(body), name, ctype) == ("jpeg", "IMG_4021.jpg", "image/jpeg")


def test_pdf_only_where_documents_are_expected():
    pdf = b"%PDF-1.4\n%%EOF"
    assert check_upload(pdf, "medical.pdf", allow_pdf=True)[2] == "application/pdf"
    with pytest.raises(UploadRejected):
        check_upload(pdf, "medical.pdf", allow_pdf=False)


@pytest.mark.parametrize("data", [
    _photo("GIF"), _photo("TIFF"), _photo("BMP"), b"MZ\x90\x00program", b"<html><script>x</script>", b"PK\x03\x04zip",
    b"%!PS-Adobe-3.0 EPSF-3.0", b"\xff\xd8\xff not really a photo", b"\x89PNG\r\n\x1a\n broken", b"",
])
def test_everything_else_is_refused_whatever_it_is_called(data):
    with pytest.raises(UploadRejected):
        check_upload(data, "licence.jpg", allow_pdf=True)


def test_the_name_follows_the_real_content():
    assert check_upload(_photo("PNG"), "photo.jpg", allow_pdf=False)[1] == "photo.png"


def test_too_big_is_refused():
    with pytest.raises(UploadRejected):
        check_upload(b"\xff\xd8\xff" + b"0" * (16 * 1024 * 1024), "big.jpg", allow_pdf=False)
