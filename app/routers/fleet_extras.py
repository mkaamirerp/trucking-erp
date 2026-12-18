"""Fleet routes shared by trucks and trailers (owner 2026-12-16). Registered before ``/{id}`` so fixed paths win."""

from __future__ import annotations

import re
from typing import Literal, Optional

from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import CurrentUser, get_current_user
from app.deps.tenant import require_tenant, require_tenant_slug
from app.deps.tenant_db import get_tenant_db
from app.services import fleet_extras, fleet_permits, fleet_registration_document as documents, fleet_registration_http
from app.services.email_send.department import queue_department_email, unique

_ADDRESS = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")


class StatusBody(BaseModel):
    status: Literal["active", "out_of_service", "in_shop", "retired", "sold"]
    reason: str = Field(max_length=1000)


class PermitItem(BaseModel):
    permit_type: str = Field(min_length=1, max_length=100)
    expiry_date: Optional[date] = None


class PermitsBody(BaseModel):
    items: list[PermitItem] = Field(max_length=60)


class EmailFileBody(BaseModel):
    to: str = Field(min_length=3, max_length=254)
    note: str = Field(default="", max_length=2000)


def register_fleet_extras(router: APIRouter, kind: str) -> None:
    async def _unit(db: AsyncSession, tenant_id: int, unit_id: int):
        unit = await db.get(fleet_extras.MODELS[kind], unit_id)
        if unit is None or unit.tenant_id != tenant_id:
            raise HTTPException(status_code=404, detail=f"{kind.title()} not found")
        return unit

    async def _checked(db: AsyncSession, tenant_id: int, unit_id: int, doc_type: str):
        """registration, insurance, or permit_<id> of THIS unit. Returns (unit, permit or None)."""
        unit = await _unit(db, tenant_id, unit_id)
        if doc_type in ("registration", "insurance"):
            return unit, None
        permit = await fleet_permits.permit_of_doc_type(db, tenant_id, kind, unit_id, doc_type)
        if permit is None:
            raise HTTPException(status_code=404, detail="Unknown document type")
        return unit, permit

    async def _file(db, tenant_id, tenant_slug, unit_id, doc_type):
        await _checked(db, tenant_id, unit_id, doc_type)
        doc = await documents.latest_document(db, tenant_id, kind, unit_id, doc_type)
        if doc is None:
            raise HTTPException(status_code=404, detail=f"No {doc_type} file saved")
        try:
            return documents.read_document_file(doc, tenant_slug)
        except (FileNotFoundError, OSError) as exc:
            raise HTTPException(status_code=404, detail="The file was not found") from exc

    @router.get("/duplicate-check", response_model=list[dict])
    async def duplicate_check(vin: Optional[str] = Query(None, max_length=50), plate: Optional[str] = Query(None, max_length=50),
                              exclude_id: Optional[int] = Query(None), tenant_id: int = Depends(require_tenant),
                              _user=Depends(get_current_user), db: AsyncSession = Depends(get_tenant_db)):
        return await fleet_extras.find_duplicates(db, tenant_id, kind, vin=vin, plate=plate, exclude_id=exclude_id)

    @router.post("/{unit_id}/status")
    async def change_status(unit_id: int, body: StatusBody, tenant_id: int = Depends(require_tenant),
                            user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_tenant_db)):
        return await fleet_extras.change_status(
            db, tenant_id, kind, unit_id, new_status=body.status, reason=body.reason,
            actor_user_id=int(user.tenant_user.id) if user.tenant_user else None,
            actor_label=getattr(user.tenant_user or user.user, "email", None))

    @router.get("/{unit_id}/status-history", response_model=list[dict])
    async def status_history(unit_id: int, tenant_id: int = Depends(require_tenant), _user=Depends(get_current_user),
                             db: AsyncSession = Depends(get_tenant_db)):
        await _unit(db, tenant_id, unit_id)
        return await fleet_extras.status_history(db, tenant_id, kind, unit_id)

    @router.get("/{unit_id}/permits", response_model=list[dict])
    async def permits_list(unit_id: int, tenant_id: int = Depends(require_tenant), _user=Depends(get_current_user),
                           db: AsyncSession = Depends(get_tenant_db)):
        await _unit(db, tenant_id, unit_id)
        return await fleet_permits.list_permits(db, tenant_id, kind, unit_id)

    @router.put("/{unit_id}/permits", response_model=list[dict])
    async def permits_save(unit_id: int, body: PermitsBody, tenant_id: int = Depends(require_tenant),
                           user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_tenant_db)):
        unit = await _unit(db, tenant_id, unit_id)
        return await fleet_permits.save_permits(db, tenant_id, kind, unit_id, [(i.permit_type, i.expiry_date) for i in body.items],
                                                unit.unit_number, fleet_extras.actor_of(user))

    @router.get("/{unit_id}/files/{doc_type}")
    async def file_info(unit_id: int, doc_type: str, tenant_id: int = Depends(require_tenant), _user=Depends(get_current_user),
                        db: AsyncSession = Depends(get_tenant_db)):
        await _checked(db, tenant_id, unit_id, doc_type)
        return documents.registration_document_info(await documents.latest_document(db, tenant_id, kind, unit_id, doc_type))

    @router.get("/{unit_id}/files/{doc_type}/content")
    async def file_content(unit_id: int, doc_type: str, tenant_id: int = Depends(require_tenant),
                           tenant_slug: str = Depends(require_tenant_slug), _user=Depends(get_current_user),
                           db: AsyncSession = Depends(get_tenant_db)):
        data, content_type, name = await _file(db, tenant_id, tenant_slug, unit_id, doc_type)
        return Response(content=data, media_type=content_type, headers={"Content-Disposition": f'inline; filename="{name}"'})

    @router.post("/{unit_id}/files/{doc_type}", status_code=status.HTTP_201_CREATED)
    async def file_upload(unit_id: int, doc_type: str, file: UploadFile = File(...), tenant_id: int = Depends(require_tenant),
                          tenant_slug: str = Depends(require_tenant_slug), _user=Depends(get_current_user),
                          db: AsyncSession = Depends(get_tenant_db)):
        await _checked(db, tenant_id, unit_id, doc_type)
        return await fleet_registration_http.registration_document(db, tenant_id, tenant_slug, kind, unit_id, file, doc_type)

    @router.post("/{unit_id}/files/{doc_type}/email")
    async def file_email(unit_id: int, doc_type: str, body: EmailFileBody, tenant_id: int = Depends(require_tenant),
                         tenant_slug: str = Depends(require_tenant_slug), user: CurrentUser = Depends(get_current_user),
                         db: AsyncSession = Depends(get_tenant_db)):
        unit, permit = await _checked(db, tenant_id, unit_id, doc_type)
        doc = await documents.latest_document(db, tenant_id, kind, unit_id, doc_type)
        await _file(db, tenant_id, tenant_slug, unit_id, doc_type)  # 404 now, not later in the sender
        to = body.to.strip()
        if not _ADDRESS.match(to):
            raise HTTPException(status_code=422, detail="Enter a valid email address.")
        title = f"{kind.title()} {unit.unit_number} {permit.permit_type if permit else doc_type}"
        note = body.note.strip()
        queued = await queue_department_email(
            tenant_id=tenant_id, module="general", template_key="fleet_document", to=to,
            params={"subject": title, "body": (note + "\n\n" if note else "") + f"Attached: {title}.",
                    "attachment": {"fleet_document_id": doc.id, "tenant_slug": tenant_slug}},
            event="fleet_document", source_type=kind, source_id=unit_id, event_unique=unique(), actor_system="fleet",
            actor_user_id=int(user.tenant_user.id) if user.tenant_user else None)
        if not queued.accepted_for_sending:
            raise HTTPException(status_code=409, detail=queued.message)
        return {"queued": True}
