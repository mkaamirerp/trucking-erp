"""People-side licence replacement: the SAME DL parser as the applicant flow (OpenCV preprocess + PDF417 decode of the
back image), run on files staff upload for an existing Person.

Step 1 (read): store the uploaded images under a staging prefix, preprocess them and decode the back barcode, return the
hydrated fields. Nothing in the database changes.
Step 2 (save): staff verify/correct the values and call POST /people/{id}/licence/renew with the staged keys; the
renewal and the image replacement happen in one transaction (see routers/people_directory.py).
"""
from __future__ import annotations

import asyncio
import os
import re
import tempfile
import uuid
from pathlib import Path
from typing import Any

from app.core.storage import StoredFile, get_durable_storage
from app.services.dl_pdf417 import apply_pdf417_to_intake, decode_pdf417_barcode_with_trace

MAX_IMAGE_BYTES = 12 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
_MODULE = "people_docs"
READ_KEYS = ("driver_license_number", "license_region", "license_issue_date", "license_expiry", "cdl_class",
             "endorsements", "restrictions", "conditions")


def staging_prefix(tenant_slug: str, person_id: int) -> str:
    return f"{tenant_slug}/{_MODULE}/person/{int(person_id)}/licence_renewal_staging/"


def staged_key_is_valid(tenant_slug: str, person_id: int, key: str | None) -> bool:
    """A staged key must live under THIS tenant's and THIS person's staging prefix (no traversal)."""
    return bool(key) and key.startswith(staging_prefix(tenant_slug, person_id)) and ".." not in key and re.fullmatch(r"[\w\-./]+", key) is not None


async def _stage(tenant_slug: str, person_id: int, side: str, data: bytes, content_type: str) -> StoredFile:
    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[content_type]
    return await get_durable_storage().save_bytes(
        tenant_slug, _MODULE, "person", f"{int(person_id)}/licence_renewal_staging/{uuid.uuid4().hex}",
        data, filename_hint=f"{side.lower()}{ext}", content_type=content_type,
    )


def _with_temp_file(data: bytes, suffix: str):
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.write(fd, data)
    os.close(fd)
    return Path(path)


async def read_licence_images(
    *, tenant_slug: str, person_id: int, back: tuple[bytes, str] | None, front: tuple[bytes, str] | None
) -> dict[str, Any]:
    """Stage both sides, run the existing parser on the back, return hydrated fields (never writes to the database)."""
    from app.services.applicant_dl_preprocess import run_applicant_dl_opencv

    out: dict[str, Any] = {"staged_front_key": None, "staged_back_key": None, "fields": {}, "extract_status": "NOT_READ"}
    for side, item in (("CDL_BACK", back), ("CDL_FRONT", front)):
        if item is None:
            continue
        data, ctype = item
        stored = await _stage(tenant_slug, person_id, side, data, ctype)
        key_name = "staged_back_key" if side == "CDL_BACK" else "staged_front_key"
        out[key_name] = stored.storage_key
        tmp = _with_temp_file(data, Path(stored.storage_key).suffix or ".jpg")
        try:
            processed = await asyncio.to_thread(run_applicant_dl_opencv, str(tmp), side)
            out[f"{side.lower()}_preprocess"] = "PROCESSED" if processed.success else "FAILED"
            if side == "CDL_BACK":
                raw, meta = await asyncio.to_thread(decode_pdf417_barcode_with_trace, tmp, mode="applicant_two_phase")
                if not raw and processed.success and processed.jpeg_bytes:  # second attempt on the dewarped image
                    tmp2 = _with_temp_file(processed.jpeg_bytes, ".jpg")
                    try:
                        raw, meta = await asyncio.to_thread(decode_pdf417_barcode_with_trace, tmp2, mode="applicant_two_phase")
                    finally:
                        tmp2.unlink(missing_ok=True)
                hydrated = apply_pdf417_to_intake({}, raw_barcode_text=raw, decode_meta=meta)
                out["extract_status"] = hydrated.get("license_extract_status", "FAILED")
                out["fields"] = {k: hydrated.get(k) for k in READ_KEYS if hydrated.get(k) not in (None, "")}
        finally:
            tmp.unlink(missing_ok=True)
    return out
