"""Fleet: shared request handling for the registration read and document routes (trucks and trailers)."""

from __future__ import annotations

from fastapi import HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.upload_gate import UploadRejected, check_upload, sniff, webp_to_jpeg
from app.services import fleet_registration_read as reader
from app.services.fleet_registration_document import save_registration_document


async def _read_limited(file: UploadFile) -> bytes:
    data = await file.read(reader.MAX_UPLOAD_BYTES + 1)
    try:
        if len(data) <= reader.MAX_UPLOAD_BYTES and sniff(data) in ("heic", "webp"):
            data = check_upload(data, file.filename, allow_pdf=False)[0]
            if sniff(data) == "webp":
                data = webp_to_jpeg(data)
        reader.validate_upload(data)
    except (reader.UploadRejected, UploadRejected) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return data


async def registration_read(file: UploadFile, tenant_id: int, kind: reader.Kind) -> dict:
    data = await _read_limited(file)
    if not reader.registration_read_per_tenant.allow(f"registration_read:{tenant_id}"):
        raise HTTPException(status_code=429, detail="Too many registration uploads. Try again later.")
    return await reader.read_registration(data, file.filename or "registration", kind)


async def registration_document(
    db: AsyncSession, tenant_id: int, tenant_slug: str, entity_type: str, entity_id: int, file: UploadFile,
    doc_type: str = "registration",
) -> dict:
    data = await _read_limited(file)
    doc = await save_registration_document(db, tenant_id, tenant_slug, entity_type, entity_id, data, file.filename, doc_type)
    return {"id": doc.id, "doc_type": doc.doc_type, "entity_type": doc.entity_type, "entity_id": doc.entity_id}
