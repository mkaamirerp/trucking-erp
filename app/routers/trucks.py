"""Truck API router - tenant-safe CRUD for inventory-only fleet."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field
from app.services.fleet_extras import actor_of
from fastapi import Request
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.routers.fleet_extras import register_fleet_extras
from app.deps.auth import CurrentUser, get_current_user
from app.deps.admin import has_full_access
from app.models.equipment_attachment import EquipmentCurrentAttachment
from app.models.truck import Truck
from app.services.equipment_state import (
    EquipmentStateError, EquipmentStateConflict, EquipmentStateNotFound,
    change_current_attachment,
    lock_trailer_and_truck_identities_for_eq,
)
from app.deps.tenant import require_tenant, require_tenant_slug
from app.deps.tenant_db import get_tenant_db
from app.schemas.dispatch_hints import TruckAssignmentHintsOut, TruckSuggestedTrailerOut
from app.services.equipment_assignment_context import (
    assignment_suggestion_to_hints,
    suggest_assignment_for_truck,
)
from app.schemas.truck import TruckCreate, TruckResponse, TruckUpdate
from app.services import trucks as trucks_service
from app.services.fleet_rules import list_owner_candidates
from app.services import fleet_registration_document, fleet_registration_http, fleet_vin_lookup

router = APIRouter(prefix="/trucks", tags=["trucks"])
register_fleet_extras(router, "truck")


class EquipmentStateOut(BaseModel):
    truck_id: int
    person_id: int | None = None
    trailer_id: int | None = None
    version: int = 0


class ConfirmCurrentEquipmentBody(BaseModel):
    person_id: int = Field(gt=0)
    trailer_id: int = Field(gt=0)
    expected_version: int = Field(ge=0)


class PhysicalEquipmentOperationBody(BaseModel):
    operation: Literal["confirm_driver", "release_driver", "hook_trailer", "drop_trailer"]
    expected_version: int = Field(ge=0)
    person_id: int | None = None
    trailer_id: int | None = None
    terminal_id: int | None = Field(default=None, gt=0)
    expected_trailer_placement_version: int | None = Field(default=None, ge=0)


def _equipment_out(truck_id: int, row: EquipmentCurrentAttachment | None) -> EquipmentStateOut:
    return EquipmentStateOut(
        truck_id=truck_id,
        person_id=row.person_id if row else None,
        trailer_id=row.trailer_id if row else None,
        version=int(row.version) if row else 0,
    )


def _equipment_actor(user: CurrentUser) -> dict:
    return {
        "actor_user_id": int(user.tenant_user.id) if user.tenant_user else None,
        "actor_label": None if user.tenant_user else f"platform:{user.user.id}",
    }


def _require_equipment_write(user: CurrentUser) -> None:
    if not has_full_access(user.role):
        raise HTTPException(status_code=403, detail="FULL_ACCESS required to confirm physical equipment")


async def _require_eq01(db: AsyncSession) -> None:
    available = await db.scalar(select(func.to_regclass("public.equipment_current_attachments")))
    if available is None:
        raise HTTPException(status_code=409, detail="Equipment confirmation unavailable until tenant EQ01 migration")


def _equipment_error(exc: EquipmentStateError) -> HTTPException:
    return HTTPException(
        status_code=404 if isinstance(exc, EquipmentStateNotFound)
        else 409 if isinstance(exc, EquipmentStateConflict) else 422,
        detail=str(exc),
    )


@router.get("/{truck_id}/equipment-state", response_model=EquipmentStateOut)
async def read_current_equipment(
    truck_id: int,
    tenant_id: int = Depends(require_tenant),
    _user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    await _require_eq01(db)
    if not await trucks_service.get_truck(db, tenant_id, truck_id):
        raise HTTPException(status_code=404, detail="Truck not found")
    row = await db.scalar(
        select(EquipmentCurrentAttachment).where(
            EquipmentCurrentAttachment.tenant_id == tenant_id,
            EquipmentCurrentAttachment.truck_id == truck_id,
        )
    )
    return _equipment_out(truck_id, row)


@router.post("/{truck_id}/equipment-state", response_model=EquipmentStateOut)
async def change_physical_equipment(
    truck_id: int,
    body: PhysicalEquipmentOperationBody,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    _require_equipment_write(user)
    await _require_eq01(db)
    try:
        row = await change_current_attachment(
            db,
            tenant_id=tenant_id, truck_id=truck_id,
            operation=body.operation, expected_version=body.expected_version,
            person_id=body.person_id, trailer_id=body.trailer_id,
            terminal_id=body.terminal_id,
            expected_trailer_placement_version=body.expected_trailer_placement_version,
            request_id=getattr(request.state, "request_id", None),
            **_equipment_actor(user),
        )
        result = _equipment_out(truck_id, row)
        await db.commit()
        return result
    except EquipmentStateError as exc:
        await db.rollback()
        raise _equipment_error(exc) from exc
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Equipment already confirmed on another truck") from exc
    except Exception:
        await db.rollback()
        raise


@router.post("/{truck_id}/confirm-current", response_model=EquipmentStateOut)
async def confirm_current_equipment_pair(
    truck_id: int,
    body: ConfirmCurrentEquipmentBody,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Explicit human confirmation; two strict audit steps in ONE transaction.

    Does not modify any Trip or Load. Different current driver/trailer requires
    separate explicit release/drop; never silently replace physical state.
    """
    _require_equipment_write(user)
    await _require_eq01(db)
    try:
        # Same identity lock order as EQ02 hook/yard-drop (numeric trailer/truck id).
        await lock_trailer_and_truck_identities_for_eq(
            db,
            tenant_id=tenant_id,
            trailer_id=body.trailer_id,
            truck_id=truck_id,
        )
        row = await db.scalar(
            select(EquipmentCurrentAttachment).where(
                EquipmentCurrentAttachment.tenant_id == tenant_id,
                EquipmentCurrentAttachment.truck_id == truck_id,
            ).with_for_update()
        )
        if row and int(row.version) != body.expected_version:
            raise EquipmentStateConflict("Equipment state version mismatch")
        if not row and body.expected_version != 0:
            raise EquipmentStateConflict("Equipment state version mismatch")
        if row and (
            row.person_id not in (None, body.person_id)
            or row.trailer_id not in (None, body.trailer_id)
        ):
            raise EquipmentStateConflict("Different equipment already confirmed: release/drop first")
        version = body.expected_version
        if row is None or row.person_id is None:
            row = await change_current_attachment(
                db, tenant_id=tenant_id, truck_id=truck_id,
                operation="confirm_driver", expected_version=version,
                person_id=body.person_id,
                request_id=getattr(request.state, "request_id", None),
                **_equipment_actor(user),
            )
            version = int(row.version)
        if row.trailer_id is None:
            row = await change_current_attachment(
                db, tenant_id=tenant_id, truck_id=truck_id,
                operation="hook_trailer", expected_version=version,
                trailer_id=body.trailer_id,
                request_id=getattr(request.state, "request_id", None),
                **_equipment_actor(user),
            )
        result = _equipment_out(truck_id, row)
        await db.commit()
        return result
    except EquipmentStateError as exc:
        await db.rollback()
        raise _equipment_error(exc) from exc
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Driver or trailer is confirmed on another truck") from exc
    except Exception:
        await db.rollback()
        raise



@router.get("/owner-candidates", response_model=list[dict])
async def owner_candidates(
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Active owner-operators who can be picked as owner of an owner-operator truck or trailer (person ids)."""
    rows = await list_owner_candidates(db, tenant_id)
    return [{"person_id": p.id, "first_name": p.first_name, "last_name": p.last_name} for p in rows]


@router.get("/application-equipment", response_model=list[dict])
async def application_equipment(
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Truck/trailer details submitted by approved Owner-Operator applications (read-only prefill source for the
    create forms; odometer is given in the applicant's own unit and converted to km). Creates nothing."""
    from app.services.owner_operator_intake import list_application_equipment

    return await list_application_equipment(db, tenant_id)


@router.get("/asset-type-suggestions", response_model=list[str])
async def asset_type_suggestions(
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Autocomplete list for the truck asset type: starters plus values already saved for this company."""
    return await trucks_service.asset_type_suggestions(db, tenant_id)


@router.get("/vin-lookup/{vin}")
async def vin_lookup(
    vin: str,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
):
    """Suggest year/make/model/engine from the NHTSA VIN decoder. Only the VIN is sent out."""
    clean = fleet_vin_lookup.normalize_vin(vin)
    problem = fleet_vin_lookup.vin_format_error(clean)
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    if not fleet_vin_lookup.vin_lookup_per_tenant.allow(f"vin_lookup:{tenant_id}"):
        raise HTTPException(status_code=429, detail="Too many VIN lookups. Try again in a few minutes.")
    return await fleet_vin_lookup.lookup_vin(clean)


@router.post("/registration-read")
async def registration_read(
    file: UploadFile = File(...),
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
):
    """Read an uploaded registration with the Claude API; returns form suggestions only, saves nothing."""
    return await fleet_registration_http.registration_read(file, tenant_id, "truck")


@router.get("/{truck_id}/registration-document")
async def registration_document_info(
    truck_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """The saved registration file of this truck (id, name, date), or null when none is saved."""
    if await trucks_service.get_truck(db, tenant_id, truck_id) is None:
        raise HTTPException(status_code=404, detail="Truck not found")
    return fleet_registration_document.registration_document_info(
        await fleet_registration_document.latest_registration_document(db, tenant_id, "truck", truck_id)
    )


@router.get("/{truck_id}/registration-document/file")
async def registration_document_file(
    truck_id: int,
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """View / download the saved registration file."""
    if await trucks_service.get_truck(db, tenant_id, truck_id) is None:
        raise HTTPException(status_code=404, detail="Truck not found")
    doc = await fleet_registration_document.latest_registration_document(db, tenant_id, "truck", truck_id)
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


@router.post("/{truck_id}/documents/from-application", status_code=status.HTTP_201_CREATED)
async def attach_document_from_application(
    truck_id: int,
    body: AttachFromApplicationBody,
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Attach an approved Owner-Operator application's equipment file to this truck without uploading it again."""
    from app.services.fleet_application_documents import AttachError, attach_from_application

    unit = await trucks_service.get_truck(db, tenant_id, truck_id)
    if unit is None:
        raise HTTPException(status_code=404, detail="Truck not found")
    try:
        doc = await attach_from_application(db, tenant_id, tenant_slug, "truck", unit, body.application_id, body.slot)
    except AttachError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return {"id": doc.id, "doc_type": doc.doc_type, "notes": doc.notes}


@router.post("/{truck_id}/registration-document", status_code=status.HTTP_201_CREATED)
async def registration_document(
    truck_id: int,
    file: UploadFile = File(...),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Keep the original registration file on the truck (called after the truck is saved)."""
    if await trucks_service.get_truck(db, tenant_id, truck_id) is None:
        raise HTTPException(status_code=404, detail="Truck not found")
    return await fleet_registration_http.registration_document(db, tenant_id, tenant_slug, "truck", truck_id, file)


@router.post("", response_model=TruckResponse, status_code=status.HTTP_201_CREATED)
async def create_truck(
    payload: TruckCreate,
    tenant_id: int = Depends(require_tenant),
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    return await trucks_service.create_truck(db, tenant_id, payload, actor_of(user))


@router.get("", response_model=dict)
async def list_trucks(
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
    paged = await trucks_service.list_trucks(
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
    items = [TruckResponse.model_validate(item) for item in paged["items"]]
    return {**paged, "items": items}


@router.get("/{truck_id}/assignment-hints", response_model=TruckAssignmentHintsOut)
async def get_truck_assignment_hints(
    truck_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    truck = await trucks_service.get_truck(db, tenant_id, truck_id)
    if not truck:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Truck not found")
    suggestion = await suggest_assignment_for_truck(db, tenant_id, truck_id)
    payload = assignment_suggestion_to_hints(suggestion, anchor_truck_id=truck_id)
    return TruckAssignmentHintsOut(**payload)


@router.get("/{truck_id}/suggested-trailer", response_model=TruckSuggestedTrailerOut)
async def get_truck_suggested_trailer(
    truck_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    truck = await trucks_service.get_truck(db, tenant_id, truck_id)
    if not truck:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Truck not found")

    # A prior Load does not prove the trailer is still physically hooked.
    suggestion = await suggest_assignment_for_truck(db, tenant_id, truck_id)
    return TruckSuggestedTrailerOut(trailer_id=suggestion.trailer_id)



@router.get("/{truck_id}", response_model=TruckResponse)
async def get_truck(
    truck_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    truck = await trucks_service.get_truck(db, tenant_id, truck_id)
    if not truck:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Truck not found")
    return truck


@router.patch("/{truck_id}", response_model=TruckResponse)
async def update_truck(
    truck_id: int,
    payload: TruckUpdate,
    tenant_id: int = Depends(require_tenant),
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    return await trucks_service.update_truck(db, tenant_id, truck_id, payload, actor_of(user))
