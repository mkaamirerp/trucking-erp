"""People-side licence replacement: the SAME DL parser as the applicant flow (OpenCV preprocess + PDF417 decode of the
back image), run on images staff upload for an existing Person.

Step 1 (read): validate the real image content, stage the files under a per-session prefix, run the parser, return the
hydrated fields and one signed token per staged side. Nothing in the database changes.
Step 2 (save): staff verify or correct the values and call POST /people/{id}/licence/renew with the tokens; the credential
and the document replacement commit together (routers/people_directory.py).

Staging security (owner 2026-12-07, 6.5): a staged file is only usable through a token signed by the server that binds
tenant, person, session, side, storage key and SHA-256 and expires; the session id is recorded in the audit trail when
consumed, so a replay is recognised; staged files are deleted after a successful commit and expired sessions are purged.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import io
import json
import os
import re
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.storage import get_durable_storage
from app.core.upload_gate import UploadRejected, heic_to_jpeg
from app.services.dl_pdf417 import apply_pdf417_to_intake, decode_pdf417_barcode_with_trace

MAX_IMAGE_BYTES = 12 * 1024 * 1024
MIN_SIDE_PX, MAX_SIDE_PX = 300, 12000
TOKEN_TTL_SECONDS = 60 * 60            # a staged licence must be saved within an hour
STAGING_PURGE_AGE_SECONDS = 24 * 60 * 60
_MODULE = "people_docs"
_FORMATS = {"JPEG": ("image/jpeg", ".jpg"), "PNG": ("image/png", ".png"), "WEBP": ("image/webp", ".webp")}
READ_KEYS = ("driver_license_number", "license_region", "license_issuing_country", "license_issue_date",
             "license_expiry", "cdl_class", "endorsements", "restrictions", "conditions")
SIDES = ("front", "back")


class StagingError(ValueError):
    """The staged image or its token cannot be used; the message is safe to show to staff."""


def staging_prefix(tenant_slug: str, person_id: int) -> str:
    return f"{tenant_slug}/{_MODULE}/person/{int(person_id)}/licence_renewal_staging/"


def _secret() -> bytes:
    if not settings.jwt_secret:
        raise StagingError("Staging is unavailable: signing secret is not configured.")
    return hmac.new(settings.jwt_secret.encode(), b"people-licence-staging-v1", hashlib.sha256).digest()


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def sign_stage(payload: dict[str, Any]) -> str:
    body = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
    return f"{body}.{_b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())}"


def open_stage(token: str | None, *, tenant_id: int, tenant_slug: str, person_id: int, side: str) -> dict[str, Any]:
    """Verify signature, expiry, tenant, person and side; the storage key must also sit under this person's prefix."""
    if not token or "." not in token:
        raise StagingError("Unknown staged licence image; read the licence images again.")
    body, sig = token.rsplit(".", 1)
    if not hmac.compare_digest(_b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest()), sig):
        raise StagingError("Unknown staged licence image; read the licence images again.")
    try:
        p = json.loads(_unb64(body))
    except (ValueError, json.JSONDecodeError):
        raise StagingError("Unknown staged licence image; read the licence images again.")
    if (p.get("t"), p.get("p"), p.get("side")) != (int(tenant_id), int(person_id), side):
        raise StagingError("This staged image does not belong to this person or side.")
    if int(p.get("e", 0)) < int(time.time()):
        raise StagingError("The staged licence image expired; read the licence images again.")
    key = str(p.get("k") or "")
    if not key.startswith(staging_prefix(tenant_slug, person_id)) or ".." in key or not re.fullmatch(r"[\w\-./]+", key):
        raise StagingError("Unknown staged licence image; read the licence images again.")
    return p


def _from_phone(data: bytes) -> bytes:
    """iPhone / Android HEIC photos are converted to JPEG before the usual checks."""
    try:
        return heic_to_jpeg(data)
    except UploadRejected as exc:
        raise StagingError(str(exc)) from exc


def validate_image_bytes(data: bytes) -> tuple[str, str]:
    """Decode the real content (not the declared type): returns (content_type, extension)."""
    from PIL import Image, UnidentifiedImageError

    if not data or len(data) > MAX_IMAGE_BYTES:
        raise StagingError("The image must be under 12 MB.")
    try:
        with Image.open(io.BytesIO(data), formats=list(_FORMATS)) as im:
            fmt = im.format
            w, h = im.size
            im.verify()
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
        raise StagingError("The file is not a readable image.")
    if fmt not in _FORMATS:
        raise StagingError("The image must be a JPEG, PNG or WebP.")
    if not (MIN_SIDE_PX <= w <= MAX_SIDE_PX and MIN_SIDE_PX <= h <= MAX_SIDE_PX):
        raise StagingError("The image size is not usable for a licence photo (too small or too large).")
    return _FORMATS[fmt]


def validate_evidence_bytes(data: bytes) -> tuple[str, str]:
    """Temporary-licence evidence: a real image, or a PDF (checked by its header and trailer, not by the declared type)."""
    if data[:5] == b"%PDF-":
        if len(data) > MAX_IMAGE_BYTES or b"%%EOF" not in data[-2048:]:
            raise StagingError("The PDF is damaged or over 12 MB.")
        return "application/pdf", ".pdf"
    return validate_image_bytes(data)


async def read_barcode_fields(data: bytes, ext: str) -> tuple[str, dict[str, Any], list[dict[str, str]]]:
    """Run the existing DL parser (OpenCV preprocess + PDF417) on one image: (extract status, licence fields to review,
    informational parser warnings). A picture without a readable licence barcode gives no fields; the administrator
    then types them."""
    from app.services.applicant_dl_preprocess import run_applicant_dl_opencv

    tmp = _with_temp_file(data, ext)
    try:
        processed = await asyncio.to_thread(run_applicant_dl_opencv, str(tmp), "CDL_BACK")
        raw, meta = await asyncio.to_thread(decode_pdf417_barcode_with_trace, tmp, mode="applicant_two_phase")
        if not raw and processed.success and processed.jpeg_bytes:
            tmp2 = _with_temp_file(processed.jpeg_bytes, ".jpg")
            try:
                raw, meta = await asyncio.to_thread(decode_pdf417_barcode_with_trace, tmp2, mode="applicant_two_phase")
            finally:
                tmp2.unlink(missing_ok=True)
        hydrated = apply_pdf417_to_intake({}, raw_barcode_text=raw, decode_meta=meta)
    finally:
        tmp.unlink(missing_ok=True)
    fields = {k: hydrated.get(k) for k in READ_KEYS if hydrated.get(k) not in (None, "")}
    return hydrated.get("license_extract_status", "FAILED"), fields, list(hydrated.get("license_extract_warnings") or [])


async def stage_temporary_evidence(*, tenant_id: int, tenant_slug: str, person_id: int, data: bytes) -> dict[str, Any]:
    """Stage the temporary-licence document (image or PDF) under a signed token; licence fields are read from it when it
    carries a licence barcode. No database writes."""
    purge_expired_staging(tenant_slug, person_id)
    data = _from_phone(data)
    ctype, ext = validate_evidence_bytes(data)
    fields: dict[str, Any] = {}
    warnings: list[dict[str, str]] = []
    status = "NOT_READ"
    if ctype != "application/pdf":
        status, fields, warnings = await read_barcode_fields(data, ext)
    now = int(time.time())
    session = f"{now}-{uuid.uuid4().hex[:12]}"
    stored = await get_durable_storage().save_bytes(
        tenant_slug, _MODULE, "person", f"{int(person_id)}/licence_renewal_staging/{session}", data,
        filename_hint=f"temporary{ext}", content_type=ctype)
    token = sign_stage({"t": int(tenant_id), "p": int(person_id), "s": session, "side": "temporary", "k": stored.storage_key,
                        "h": stored.sha256, "e": now + TOKEN_TTL_SECONDS})
    return {"session": session, "staged_token": token, "extract_status": status, "fields": fields,
            "warnings": warnings}


def _with_temp_file(data: bytes, suffix: str) -> Path:
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.write(fd, data)
    os.close(fd)
    return Path(path)


def purge_expired_staging(tenant_slug: str, person_id: int, now: float | None = None) -> int:
    """Delete this person's staged files older than the purge age (session ids start with their epoch seconds).
    Only the staging prefix is ever listed, so stored business documents cannot be touched."""
    backend = get_durable_storage()
    prefix = staging_prefix(tenant_slug, person_id)
    cutoff = (now or time.time()) - STAGING_PURGE_AGE_SECONDS
    n = 0
    try:
        keys = backend.list_keys(prefix)
    except Exception:  # noqa: BLE001 — cleanup must never break the request
        return 0
    for k in keys:
        m = re.search(r"/licence_renewal_staging/(\d{9,11})-", k)
        if k.startswith(prefix) and m and int(m.group(1)) < cutoff:
            backend.delete(k, _MODULE, tenant_slug)
            n += 1
    return n


async def read_licence_images(
    *, tenant_id: int, tenant_slug: str, person_id: int, back: bytes | None, front: bytes | None
) -> dict[str, Any]:
    """Stage the sides, run the parser on the back, return hydrated fields and signed tokens (no database writes)."""
    from app.services.applicant_dl_preprocess import run_applicant_dl_opencv

    if back is None and front is None:
        raise StagingError("Upload at least one image of the new licence.")
    purge_expired_staging(tenant_slug, person_id)
    now = int(time.time())
    session = f"{now}-{uuid.uuid4().hex[:12]}"
    out: dict[str, Any] = {"session": session, "fields": {}, "extract_status": "NOT_READ", "warnings": [],
                           "staged_front_token": None, "staged_back_token": None}
    for side, data in (("back", back), ("front", front)):
        if data is None:
            continue
        data = _from_phone(data)
        ctype, ext = validate_image_bytes(data)
        stored = await get_durable_storage().save_bytes(
            tenant_slug, _MODULE, "person", f"{int(person_id)}/licence_renewal_staging/{session}", data,
            filename_hint=f"{side}{ext}", content_type=ctype)
        tmp = _with_temp_file(data, ext)
        try:
            cdl_side = "CDL_BACK" if side == "back" else "CDL_FRONT"
            processed = await asyncio.to_thread(run_applicant_dl_opencv, str(tmp), cdl_side)
            out[f"{side}_preprocess"] = "PROCESSED" if processed.success else "FAILED"
            if side == "back":
                raw, meta = await asyncio.to_thread(decode_pdf417_barcode_with_trace, tmp, mode="applicant_two_phase")
                if not raw and processed.success and processed.jpeg_bytes:
                    tmp2 = _with_temp_file(processed.jpeg_bytes, ".jpg")
                    try:
                        raw, meta = await asyncio.to_thread(decode_pdf417_barcode_with_trace, tmp2, mode="applicant_two_phase")
                    finally:
                        tmp2.unlink(missing_ok=True)
                hydrated = apply_pdf417_to_intake({}, raw_barcode_text=raw, decode_meta=meta)
                out["extract_status"] = hydrated.get("license_extract_status", "FAILED")
                out["fields"] = {k: hydrated.get(k) for k in READ_KEYS if hydrated.get(k) not in (None, "")}
                out["warnings"] = list(hydrated.get("license_extract_warnings") or [])
        finally:
            tmp.unlink(missing_ok=True)
        out[f"staged_{side}_token"] = sign_stage({
            "t": int(tenant_id), "p": int(person_id), "s": session, "side": side, "k": stored.storage_key,
            "h": stored.sha256, "e": now + TOKEN_TTL_SECONDS})
    return out


def load_staged(token: dict[str, Any], tenant_slug: str, *, evidence: bool = False) -> bytes:
    """Read a verified staged file and prove it is the exact bytes that were staged."""
    backend = get_durable_storage()
    try:
        data = backend.read_bytes(token["k"], _MODULE, tenant_slug)
    except Exception:  # noqa: BLE001
        raise StagingError("The staged licence image is no longer available (already used or expired); read the licence images again.")
    if hashlib.sha256(data).hexdigest() != token.get("h"):
        raise StagingError("The staged licence image changed after it was read; read the licence images again.")
    (validate_evidence_bytes if evidence else validate_image_bytes)(data)
    return data


def discard_staged(tenant_slug: str, keys: list[str]) -> None:
    backend = get_durable_storage()
    for k in keys:
        try:
            backend.delete(k, _MODULE, tenant_slug)
        except Exception:  # noqa: BLE001 — leftovers are purged by age
            pass
