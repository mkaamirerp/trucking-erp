"""The one gate for uploaded photos and documents (owner 2026-12-10).

Accepted: JPEG, PNG, HEIC/HEIF (iPhone and Android) and WebP photos, plus PDF where a document is expected. The file's
own bytes decide, never its name or the type the browser claims, and a photo must really decode. Only those four image
decoders are ever tried. HEIC is converted to JPEG so every reader and browser can open it.
"""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()

MAX_BYTES = 15 * 1024 * 1024
MAX_PIXELS = 80_000_000
PHOTO_MESSAGE = "Only photos are accepted here: JPEG, PNG, HEIC (iPhone/Android) or WebP."
DOCUMENT_MESSAGE = "Only a PDF or a photo (JPEG, PNG, HEIC or WebP) is accepted."

_HEIF_BRANDS = {b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"mif1", b"msf1", b"heif"}
#: kind -> (Pillow format, extensions that already match, content type)
_KINDS = {
    "jpeg": ("JPEG", (".jpg", ".jpeg"), "image/jpeg"),
    "png": ("PNG", (".png",), "image/png"),
    "webp": ("WEBP", (".webp",), "image/webp"),
    "heic": ("HEIF", (".heic", ".heif"), "image/heic"),
}


class UploadRejected(ValueError):
    """The file is not accepted; the message is safe to show to the user."""


def sniff(data: bytes) -> str | None:
    """'jpeg' | 'png' | 'webp' | 'heic' | 'pdf' from the file's first bytes, else None."""
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[4:8] == b"ftyp" and data[8:12] in _HEIF_BRANDS:
        return "heic"
    if data[:5] == b"%PDF-":
        return "pdf"
    return None


def _decode(data: bytes, kind: str) -> Image.Image:
    try:
        im = Image.open(io.BytesIO(data), formats=[_KINDS[kind][0]])
        if im.width * im.height > MAX_PIXELS:
            raise UploadRejected("The photo is too large.")
        im.load()
    except UploadRejected:
        raise
    except Exception as exc:  # any decoder failure means the file is not a usable photo
        raise UploadRejected("The photo is damaged or cannot be read.") from exc
    return im


def _to_jpeg(data: bytes, kind: str) -> bytes:
    out = io.BytesIO()
    ImageOps.exif_transpose(_decode(data, kind)).convert("RGB").save(out, "JPEG", quality=95)
    return out.getvalue()


def heic_to_jpeg(data: bytes) -> bytes:
    """HEIC/HEIF bytes become an upright JPEG; anything else is returned unchanged."""
    return _to_jpeg(data, "heic") if sniff(data) == "heic" else data


def webp_to_jpeg(data: bytes) -> bytes:
    """For readers that only take JPEG and PNG."""
    return _to_jpeg(data, "webp") if sniff(data) == "webp" else data


def check_upload(data: bytes, filename: str | None, *, allow_pdf: bool) -> tuple[bytes, str, str]:
    """(bytes to store, file name, content type) of an accepted upload, else UploadRejected."""
    message = DOCUMENT_MESSAGE if allow_pdf else PHOTO_MESSAGE
    if not data:
        raise UploadRejected("The file is empty.")
    if len(data) > MAX_BYTES:
        raise UploadRejected("The file is too large. The limit is 15 MB.")
    kind = sniff(data)
    name = Path(filename or "upload").name or "upload"
    if kind == "pdf" and allow_pdf:
        return data, name if name.lower().endswith(".pdf") else f"{Path(name).stem}.pdf", "application/pdf"
    if kind not in _KINDS:
        raise UploadRejected(message)
    if kind == "heic":
        data, kind = heic_to_jpeg(data), "jpeg"
    else:
        _decode(data, kind)
    _, extensions, content_type = _KINDS[kind]
    if Path(name).suffix.lower() not in extensions:
        name = f"{Path(name).stem}{extensions[0]}"
    return data, name, content_type
