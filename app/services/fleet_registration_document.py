"""Fleet: keep the original registration file as a fleet_document when the truck/trailer is saved."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import get_storage
from app.models.fleet_document import FleetDocument
from app.services.fleet_registration_read import validate_upload

_CONTENT_TYPES = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg"}


async def save_registration_document(
    db: AsyncSession,
    tenant_id: int,
    tenant_slug: str,
    entity_type: str,
    entity_id: int,
    data: bytes,
    filename: str | None,
    doc_type: str = "registration",
) -> FleetDocument:
    """entity_type is 'truck' or 'trailer'; the caller has checked that the unit belongs to this tenant."""
    ext = validate_upload(data)
    stored = await get_storage().save_bytes(
        tenant_slug, "fleet", f"{entity_type}_{doc_type}", f"{entity_id}-{uuid.uuid4().hex[:12]}", data,
        filename_hint=f"{doc_type}.{ext}", content_type=_CONTENT_TYPES[ext],
    )
    doc = FleetDocument(
        tenant_id=tenant_id, entity_type=entity_type, entity_id=entity_id, doc_type=doc_type,
        storage_key=stored.storage_key, notes=(filename or "")[:200] or None,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return doc


async def latest_registration_document(db: AsyncSession, tenant_id: int, entity_type: str, entity_id: int) -> FleetDocument | None:
    return await latest_document(db, tenant_id, entity_type, entity_id, "registration")


async def latest_document(db: AsyncSession, tenant_id: int, entity_type: str, entity_id: int, doc_type: str) -> FleetDocument | None:
    """The newest saved file of this kind for the truck/trailer, or None."""
    return (await db.execute(
        select(FleetDocument).where(
            FleetDocument.tenant_id == tenant_id, FleetDocument.entity_type == entity_type,
            FleetDocument.entity_id == entity_id, FleetDocument.doc_type == doc_type,
            FleetDocument.storage_key.is_not(None),
        ).order_by(FleetDocument.id.desc()).limit(1)
    )).scalar_one_or_none()


def registration_document_info(doc: FleetDocument | None) -> dict | None:
    if doc is None:
        return None
    return {"id": doc.id, "filename": doc.notes or "registration", "created_at": doc.created_at}


def read_document_file(doc: FleetDocument, tenant_slug: str) -> tuple[bytes, str, str]:
    """(bytes, content type, download name) of a saved fleet file."""
    data = get_storage().read_bytes(doc.storage_key, "fleet", tenant_slug)
    stem = doc.doc_type or "document"
    if data[:5] == b"%PDF-":
        return data, "application/pdf", f"{stem}.pdf"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return data, "image/png", f"{stem}.png"
    return data, "image/jpeg", f"{stem}.jpg"


read_registration_file = read_document_file
