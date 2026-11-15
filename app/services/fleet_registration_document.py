"""Fleet: keep the original registration file as a fleet_document when the truck/trailer is saved."""

from __future__ import annotations

import uuid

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
) -> FleetDocument:
    """entity_type is 'truck' or 'trailer'; the caller has checked that the unit belongs to this tenant."""
    ext = validate_upload(data)
    stored = await get_storage().save_bytes(
        tenant_slug, "fleet", f"{entity_type}_registration", f"{entity_id}-{uuid.uuid4().hex[:12]}", data,
        filename_hint=f"registration.{ext}", content_type=_CONTENT_TYPES[ext],
    )
    doc = FleetDocument(
        tenant_id=tenant_id, entity_type=entity_type, entity_id=entity_id, doc_type="registration",
        storage_key=stored.storage_key, notes=(filename or "")[:200] or None,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return doc
