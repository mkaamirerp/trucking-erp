"""Fleet routes shared by trucks and trailers (owner 2026-12-16). Registered before ``/{id}`` so fixed paths win."""

from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import CurrentUser, get_current_user
from app.deps.tenant import require_tenant, require_tenant_slug
from app.deps.tenant_db import get_tenant_db
from app.services import fleet_extras, fleet_registration_document as documents, fleet_registration_http
from app.services.company_email_settings import MailboxInvalid
from app.services.tenant_email import (
    CompanyMailNotConfigured, EmailActor, MailboxAccessDenied, TenantEmailSendFailed, send_tenant_email,
)

FileType = Literal["registration", "insurance"]


class StatusBody(BaseModel):
    status: Literal["active", "out_of_service", "in_shop", "retired"]
    reason: str = Field(max_length=1000)


class EmailFileBody(BaseModel):
    to: str = Field(min_length=3, max_length=254)
    note: str = Field(default="", max_length=2000)


def register_fleet_extras(router: APIRouter, kind: str) -> None:
    async def _unit(db: AsyncSession, tenant_id: int, unit_id: int):
        unit = await db.get(fleet_extras.MODELS[kind], unit_id)
        if unit is None or unit.tenant_id != tenant_id:
            raise HTTPException(status_code=404, detail=f"{kind.title()} not found")
        return unit

    async def _file(db, tenant_id, tenant_slug, unit_id, doc_type):
        await _unit(db, tenant_id, unit_id)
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

    @router.get("/{unit_id}/files/{doc_type}")
    async def file_info(unit_id: int, doc_type: FileType, tenant_id: int = Depends(require_tenant), _user=Depends(get_current_user),
                        db: AsyncSession = Depends(get_tenant_db)):
        await _unit(db, tenant_id, unit_id)
        return documents.registration_document_info(await documents.latest_document(db, tenant_id, kind, unit_id, doc_type))

    @router.get("/{unit_id}/files/{doc_type}/content")
    async def file_content(unit_id: int, doc_type: FileType, tenant_id: int = Depends(require_tenant),
                           tenant_slug: str = Depends(require_tenant_slug), _user=Depends(get_current_user),
                           db: AsyncSession = Depends(get_tenant_db)):
        data, content_type, name = await _file(db, tenant_id, tenant_slug, unit_id, doc_type)
        return Response(content=data, media_type=content_type, headers={"Content-Disposition": f'inline; filename="{name}"'})

    @router.post("/{unit_id}/files/{doc_type}", status_code=status.HTTP_201_CREATED)
    async def file_upload(unit_id: int, doc_type: FileType, file: UploadFile = File(...), tenant_id: int = Depends(require_tenant),
                          tenant_slug: str = Depends(require_tenant_slug), _user=Depends(get_current_user),
                          db: AsyncSession = Depends(get_tenant_db)):
        await _unit(db, tenant_id, unit_id)
        return await fleet_registration_http.registration_document(db, tenant_id, tenant_slug, kind, unit_id, file, doc_type)

    @router.post("/{unit_id}/files/{doc_type}/email")
    async def file_email(unit_id: int, doc_type: FileType, body: EmailFileBody, tenant_id: int = Depends(require_tenant),
                         tenant_slug: str = Depends(require_tenant_slug), user: CurrentUser = Depends(get_current_user),
                         db: AsyncSession = Depends(get_tenant_db)):
        unit = await _unit(db, tenant_id, unit_id)
        data, content_type, name = await _file(db, tenant_id, tenant_slug, unit_id, doc_type)
        title = f"{kind.title()} {unit.unit_number} {doc_type}"
        text = (body.note.strip() + "\n\n" if body.note.strip() else "") + f"Attached: {title}."
        try:
            await send_tenant_email(
                tenant_id=tenant_id, purpose="general", to=body.to, subject=title, body=text, event="fleet_document",
                actor=EmailActor.system("fleet_document", initiated_by_user_id=str(user.tenant_user.id) if user.tenant_user else None),
                attachments=[(name, data, content_type)])
        except MailboxInvalid as exc:
            raise HTTPException(status_code=422, detail="The email address is not valid.") from exc
        except (CompanyMailNotConfigured, MailboxAccessDenied) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except TenantEmailSendFailed as exc:
            raise HTTPException(status_code=502, detail="Your mail server did not accept the message.") from exc
        return {"sent": True}
