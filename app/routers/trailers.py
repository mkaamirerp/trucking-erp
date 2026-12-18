"""Trailer API router - tenant-safe CRUD for inventory-only fleet."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field
from app.services.fleet_extras import actor_of
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.routers.fleet_extras import register_fleet_extras
from app.deps.auth import get_current_user
from app.deps.tenant import require_tenant, require_tenant_slug
from app.deps.tenant_db import get_tenant_db
from app.schemas.trailer import TrailerCreate, TrailerResponse, TrailerUpdate
from app.services import fleet_registration_document, fleet_registration_http
from app.services import trailers as trailers_service

router = APIRouter(prefix="/trailers", tags=["trailers"])
register_fleet_extras(router, "trailer")


@router.post("/registration-read")
async def registration_read(
    file: UploadFile = File(...),
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
):
    """Read an uploaded registration with the Claude API; returns form suggestions only, saves nothing."""
    return await fleet_registration_http.registration_read(file, tenant_id, "trailer")


@router.get("/{trailer_id}/registration-document")
async def registration_document_info(
    trailer_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """The saved registration file of this trailer (id, name, date), or null when none is saved."""
    if await trailers_service.get_trailer(db, tenant_id, trailer_id) is None:
        raise HTTPException(status_code=404, detail="Trailer not found")
    return fleet_registration_document.registration_document_info(
        await fleet_registration_document.latest_registration_document(db, tenant_id, "trailer", trailer_id)
    )


@router.get("/{trailer_id}/registration-document/file")
async def registration_document_file(
    trailer_id: int,
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """View / download the saved registration file."""
    if await trailers_service.get_trailer(db, tenant_id, trailer_id) is None:
        raise HTTPException(status_code=404, detail="Trailer not found")
    doc = await fleet_registration_document.latest_registration_document(db, tenant_id, "trailer", trailer_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="No registration saved")
    try:
        data, content_type, name = fleet_registration_document.read_registration_file(doc, tenant_slug)
    except (FileNotFoundError, OSError) as exc:
        raise HTTPException(status_code=404, detail="Registration file not found") from exc
    return Response(content=data, media_type=content_type, headers={"Content-Disposition": f'inline; filename="{name}"'})


class AttachFromApplicationBody(BaseModel):
    application_id: int = Field(gt=0)
    slot: str = Field(min_length=1, max_length=60)


@router.post("/{trailer_id}/documents/from-application", status_code=status.HTTP_201_CREATED)
async def attach_document_from_application(
    trailer_id: int,
    body: AttachFromApplicationBody,
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Attach an approved Owner-Operator application's equipment file to this trailer without uploading it again."""
    from app.services.fleet_application_documents import AttachError, attach_from_application

    unit = await trailers_service.get_trailer(db, tenant_id, trailer_id)
    if unit is None:
        raise HTTPException(status_code=404, detail="Trailer not found")
    try:
        doc = await attach_from_application(db, tenant_id, tenant_slug, "trailer", unit, body.application_id, body.slot)
    except AttachError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return {"id": doc.id, "doc_type": doc.doc_type, "notes": doc.notes}


@router.post("/{trailer_id}/registration-document", status_code=status.HTTP_201_CREATED)
async def registration_document(
    trailer_id: int,
    file: UploadFile = File(...),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Keep the original registration file on the trailer (called after the trailer is saved)."""
    if await trailers_service.get_trailer(db, tenant_id, trailer_id) is None:
        raise HTTPException(status_code=404, detail="Trailer not found")
    return await fleet_registration_http.registration_document(db, tenant_id, tenant_slug, "trailer", trailer_id, file)


@router.post("", response_model=TrailerResponse, status_code=status.HTTP_201_CREATED)
async def create_trailer(
    payload: TrailerCreate,
    tenant_id: int = Depends(require_tenant),
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    return await trailers_service.create_trailer(db, tenant_id, payload, actor_of(user))


@router.get("", response_model=dict)
async def list_trailers(
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    status_filter: Optional[list[str]] = Query(None, alias="status"),
    ownership_type: Optional[str] = Query(None),
    unit_number: Optional[str] = Query(None),
    vin: Optional[str] = Query(None),
    plate_number: Optional[str] = Query(None),
    q: Optional[str] = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=200),
):
    paged = await trailers_service.list_trailers(
        db,
        tenant_id=tenant_id,
        status_filter=status_filter,
        ownership_type=ownership_type,
        unit_number=unit_number,
        vin=vin,
        plate_number=plate_number,
        q=q,
        page=page,
        size=size,
    )
    items = [TrailerResponse.model_validate(item) for item in paged["items"]]
    return {**paged, "items": items}


@router.get("/{trailer_id}", response_model=TrailerResponse)
async def get_trailer(
    trailer_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    trailer = await trailers_service.get_trailer(db, tenant_id, trailer_id)
    if not trailer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trailer not found")
    return trailer


@router.patch("/{trailer_id}", response_model=TrailerResponse)
async def update_trailer(
    trailer_id: int,
    payload: TrailerUpdate,
    tenant_id: int = Depends(require_tenant),
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    return await trailers_service.update_trailer(db, tenant_id, trailer_id, payload, actor_of(user))
