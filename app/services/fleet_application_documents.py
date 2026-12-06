"""Attach an Owner-Operator application's equipment file to the registered truck/trailer without re-uploading.

The file stays with the application as evidence; Fleet gets its own copy in ``fleet_documents`` (same storage and
upload validation as the normal registration upload). Ownership is checked: the unit's owner must be the person the
application created, and the slot must belong to the same kind of unit.
"""

from __future__ import annotations

import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.equipment_documents import APPLICANT_EQUIPMENT_DOC_SLOTS
from app.core.storage import get_storage
from app.models.fleet_document import FleetDocument
from app.models.person_application import PersonApplication
from app.services.fleet_registration_read import validate_upload

_CONTENT_TYPES = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg"}


class AttachError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code, self.detail = status_code, detail


async def attach_from_application(
    db: AsyncSession, tenant_id: int, tenant_slug: str, entity_type: str, unit, application_id: int, slot: str
) -> FleetDocument:
    unit_kind, doc_type = APPLICANT_EQUIPMENT_DOC_SLOTS.get(slot, (None, None))
    if unit_kind is None:
        raise AttachError(422, "Unknown equipment document slot.")
    if unit_kind != entity_type:
        raise AttachError(422, f"{slot} is a {unit_kind} document, not a {entity_type} document.")
    app = await db.scalar(select(PersonApplication).where(PersonApplication.tenant_id == tenant_id, PersonApplication.id == application_id))
    if app is None or app.application_type != "OWNER_OPERATOR" or app.status != "APPROVED":
        raise AttachError(404, "No approved Owner-Operator application with that id.")
    if app.person_id is None or getattr(unit, "owner_person_id", None) != app.person_id:
        raise AttachError(409, "This unit is not owned by the person of that application.")
    meta = ((app.intake_payload or {}).get("documents") or {}).get(slot)
    key = meta.get("storage_key") if isinstance(meta, dict) else None
    # Same binding the admin file route enforces: the key must sit under this tenant's folder for this application.
    if not isinstance(key, str) or not re.fullmatch(rf"{re.escape(tenant_slug)}/applicant_docs/application/{application_id}/[\w.\-]+", key):
        raise AttachError(404, "That document was not uploaded with the application.")
    marker = f"from application {application_id} ({slot})"
    existing = await db.scalar(select(FleetDocument).where(
        FleetDocument.tenant_id == tenant_id, FleetDocument.entity_type == entity_type, FleetDocument.entity_id == unit.id,
        FleetDocument.doc_type == doc_type, FleetDocument.notes.like(f"{marker}%")))
    if existing is not None:
        raise AttachError(409, "This application document is already attached to the unit.")
    try:
        data = get_storage().read_bytes(key, "applicant_docs", tenant_slug)
    except (FileNotFoundError, OSError) as exc:
        raise AttachError(404, "The application file could not be found.") from exc
    ext = validate_upload(data)
    stored = await get_storage().save_bytes(
        tenant_slug, "fleet", f"{entity_type}_{doc_type}", f"{unit.id}-{uuid.uuid4().hex[:12]}", data,
        filename_hint=f"{doc_type}.{ext}", content_type=_CONTENT_TYPES[ext],
    )
    note = f"{marker}: {meta.get('original_filename') or meta.get('filename') or ''}"[:200]
    doc = FleetDocument(tenant_id=tenant_id, entity_type=entity_type, entity_id=unit.id, doc_type=doc_type, storage_key=stored.storage_key, notes=note)
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return doc
