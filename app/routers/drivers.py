import logging
from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.dependencies.authz import require_tenant_admin
from app.deps.auth import get_current_user

logger = logging.getLogger(__name__)
from app.models.driver import Driver
from app.models.load import Load, LoadStop
from app.models.person import DriverProfile
from app.schemas.dispatch_hints import DriverAssignmentHintsOut
from app.services.equipment_assignment_context import (
    assignment_suggestion_to_hints,
    suggest_assignment_for_driver,
)
from app.schemas.driver import DriverCreate, DriverOut, DriverUpdate, DriverListOut, DriverOperationalFields, driver_row_to_list_out, driver_row_to_out
from app.models.person import Person
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.policies.people_first_operational_projection import (
    drivers_patch_blocked_canonical_fields,
    people_first_operational_patch_conflict_detail,
)
from app.services.people_workspace import (
    apply_people_first_dispatch_roster_filters,
    batch_driver_profiles_for_people,
    batch_people_for_operational_drivers,
)
from app.models.person_credential import CREDENTIAL_TYPE_CDL
from app.services.person_credentials import current_credential


async def _current_cdl_for_person(db: AsyncSession, tenant_id: int, person_id: int):
    return await current_credential(
        db, tenant_id=tenant_id, person_id=person_id, credential_type=CREDENTIAL_TYPE_CDL
    )

router = APIRouter(prefix="/drivers", tags=["drivers"])


def _normalize_load_stop_type(stop_type: str | None) -> str:
    return (stop_type or "").strip().upper()


def _find_load_stop(stops, *types: str, reverse: bool = False):
    """First matching stop by type; null-safe when stops empty or stop_type is NULL."""
    want = {t.upper() for t in types}
    ordered = list(stops or [])
    if reverse:
        ordered = list(reversed(ordered))
    for stop in ordered:
        if _normalize_load_stop_type(stop.stop_type) in want:
            return stop
    return None
# Operational dispatch roster: projection rows for dispatch (see people-first rule:
# `app/policies/people_first_operational_projection.py` and `.cursor/rules/people-first-operational-projections.mdc`).
# Materialized via onboarding/workflow or explicit POST; not a second master for person truth when person_id is set.

@router.post(
    "",
    response_model=DriverOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_tenant_admin)],
)
async def create_driver(
    payload: DriverCreate,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Explicit operational admin create for the dispatch roster (`drivers` table).

    Requires an existing ``people`` row (``person_id``). Contact is not stored on ``drivers`` (D1).
    """
    person = await db.scalar(
        select(Person).where(Person.tenant_id == tenant_id, Person.id == payload.person_id)
    )
    if person is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    driver = Driver(
        tenant_id=tenant_id,
        person_id=int(payload.person_id),
        **payload.model_dump(exclude={"person_id"}),
    )
    db.add(driver)
    await db.commit()
    await db.refresh(driver)
    profile = await db.scalar(
        select(DriverProfile).where(
            DriverProfile.tenant_id == tenant_id,
            DriverProfile.person_id == int(payload.person_id),
        )
    )
    cdl = await _current_cdl_for_person(db, tenant_id, int(payload.person_id))
    return driver_row_to_out(driver, person=person, profile=profile, cdl=cdl)

@router.get("", response_model=list[DriverListOut])
async def list_drivers(
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    limit: int = 50,
    offset: int = 0,
    q: str | None = None,
    include_inactive: bool = False,
):
    """Dispatch roster: operational ``drivers.id`` with People ACTIVE + DRIVER role when linked."""
    stmt = select(Driver).where(Driver.tenant_id == tenant_id).order_by(Driver.id.desc())
    stmt = apply_people_first_dispatch_roster_filters(
        stmt, tenant_id=tenant_id, include_inactive=include_inactive
    )

    if q:
        qq = f"%{q.strip()}%"
        linked_people_driver_ids = (
            select(Driver.id)
            .join(
                Person,
                and_(
                    Person.tenant_id == Driver.tenant_id,
                    Person.id == Driver.person_id,
                ),
            )
            .where(
                Driver.tenant_id == tenant_id,
                or_(
                    Person.first_name.ilike(qq),
                    Person.last_name.ilike(qq),
                    Person.email.ilike(qq),
                    Person.phone.ilike(qq),
                ),
            )
        )
        stmt = stmt.where(Driver.id.in_(linked_people_driver_ids))

    stmt = stmt.offset(offset).limit(limit)

    try:
        result = await db.execute(stmt)
    except SQLAlchemyError as e:
        logger.exception("list_drivers database error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "detail": "Driver list could not be loaded (database error).",
                "code": "DRIVERS_LIST_DB_ERROR",
            },
        ) from e

    rows = list(result.scalars().all())
    people_by_id = await batch_people_for_operational_drivers(db, tenant_id, rows)
    person_ids = {int(d.person_id) for d in rows if d.person_id is not None}
    profiles_by_person = await batch_driver_profiles_for_people(db, tenant_id, person_ids)
    from app.services.person_credentials import batch_current_cdl_for_people

    cdl_by_person = await batch_current_cdl_for_people(db, tenant_id=tenant_id, person_ids=person_ids)
    try:
        return [
            driver_row_to_list_out(
                d,
                person=people_by_id.get(int(d.person_id)) if d.person_id is not None else None,
                profile=profiles_by_person.get(int(d.person_id)) if d.person_id is not None else None,
                cdl=cdl_by_person.get(int(d.person_id)) if d.person_id is not None else None,
            )
            for d in rows
        ]
    except ValidationError as e:
        logger.exception("list_drivers serialization failed: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "detail": "Driver list could not be serialized.",
                "code": "DRIVERS_LIST_SERIALIZE_ERROR",
            },
        ) from e


@router.get("/{driver_id}/assignment-hints", response_model=DriverAssignmentHintsOut)
async def get_driver_assignment_hints(
    driver_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Suggest truck/trailer for a driver via shared equipment assignment policy."""
    result = await db.execute(select(Driver).where(Driver.id == driver_id, Driver.tenant_id == tenant_id))
    driver = result.scalar_one_or_none()
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")

    suggestion = await suggest_assignment_for_driver(db, tenant_id, driver_id)
    payload = assignment_suggestion_to_hints(suggestion, anchor_driver_id=driver_id)
    return DriverAssignmentHintsOut(**payload)


@router.get("/{driver_id}", response_model=DriverOut)
async def get_driver(
    driver_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    result = await db.execute(select(Driver).where(Driver.id == driver_id, Driver.tenant_id == tenant_id))
    driver = result.scalar_one_or_none()
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
    person: Person | None = None
    profile: DriverProfile | None = None
    if driver.person_id is not None:
        person = await db.scalar(
            select(Person).where(
                Person.tenant_id == tenant_id,
                Person.id == driver.person_id,
            )
        )
        profile = await db.scalar(
            select(DriverProfile).where(
                DriverProfile.tenant_id == tenant_id,
                DriverProfile.person_id == driver.person_id,
            )
        )
    cdl = (
        await _current_cdl_for_person(db, tenant_id, int(driver.person_id))
        if driver.person_id is not None
        else None
    )
    return driver_row_to_out(driver, person=person, profile=profile, cdl=cdl)

@router.patch("/{driver_id}", response_model=DriverOut, dependencies=[Depends(require_tenant_admin)])
async def update_driver(
    driver_id: int,
    payload: DriverUpdate,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Update dispatch roster fields. If ``person_id`` is set, master-data fields are blocked (People workspace)."""
    result = await db.execute(select(Driver).where(Driver.id == driver_id, Driver.tenant_id == tenant_id))
    driver = result.scalar_one_or_none()
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")

    data = payload.model_dump(exclude_unset=True)

    contact_patch = {"first_name", "last_name", "email", "phone"} & set(data.keys())
    if contact_patch:
        if driver.person_id is not None:
            blocked = drivers_patch_blocked_canonical_fields(contact_patch)
            if blocked:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=people_first_operational_patch_conflict_detail(
                        person_id=int(driver.person_id),
                        blocked_fields=blocked,
                        operational_table="drivers",
                        workspace_edit_hint="person core fields and driver profile (license)",
                        operational_fields_hint="is_active, hire_date, termination_date",
                        stable_api_code="use_people_workspace_for_driver_master_data",
                    ),
                )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "driver_contact_not_on_operational_row",
                    "message": "Name and contact are not stored on drivers. Link a Person or edit the People workspace.",
                    "blocked_fields": sorted(contact_patch),
                },
            )

    if driver.person_id is not None:
        blocked = drivers_patch_blocked_canonical_fields(set(data.keys()) - contact_patch)
        if blocked:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=people_first_operational_patch_conflict_detail(
                    person_id=int(driver.person_id),
                    blocked_fields=blocked,
                    operational_table="drivers",
                    workspace_edit_hint="person core fields and driver profile (license)",
                    operational_fields_hint="is_active, hire_date, termination_date",
                    stable_api_code="use_people_workspace_for_driver_master_data",
                ),
            )

    # ✅ Cross-field validation with existing DB values (important for PATCH)
    merged = {
        "hire_date": data.get("hire_date", driver.hire_date),
        "is_active": data.get("is_active", driver.is_active),
        "termination_date": data.get("termination_date", driver.termination_date),
    }

    try:
        DriverOperationalFields(**merged)
    except (ValueError, RequestValidationError) as e:
        # Return a proper 422 instead of 500
        raise HTTPException(status_code=422, detail=str(e))

    for k, v in data.items():
        if k in contact_patch:
            continue
        setattr(driver, k, v)

    await db.commit()
    await db.refresh(driver)
    person: Person | None = None
    profile: DriverProfile | None = None
    if driver.person_id is not None:
        person = await db.scalar(
            select(Person).where(Person.tenant_id == tenant_id, Person.id == driver.person_id)
        )
        profile = await db.scalar(
            select(DriverProfile).where(
                DriverProfile.tenant_id == tenant_id,
                DriverProfile.person_id == driver.person_id,
            )
        )
    cdl = (
        await _current_cdl_for_person(db, tenant_id, int(driver.person_id))
        if driver.person_id is not None
        else None
    )
    return driver_row_to_out(driver, person=person, profile=profile, cdl=cdl)

@router.api_route("/{driver_id}", methods=["DELETE"], include_in_schema=False)
async def delete_driver(driver_id: int):
    raise HTTPException(
        status_code=status.HTTP_405_METHOD_NOT_ALLOWED,
        detail="Hard delete is not supported. Use PATCH to deactivate/terminate the driver."
    )


@router.get("/{driver_id}/summary")
async def driver_summary(
    driver_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    driver = await db.scalar(select(Driver).where(Driver.id == driver_id, Driver.tenant_id == tenant_id))
    if not driver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver not found")

    today = date.today()
    week_start = today - timedelta(days=today.weekday())

    pickup_in_week = select(Load.id).join(
        LoadStop, and_(Load.id == LoadStop.load_id, LoadStop.stop_type == "PICKUP", LoadStop.appointment_date >= week_start)
    ).where(Load.tenant_id == tenant_id, Load.driver_id == driver_id)
    miles_week = await db.scalar(
        select(func.coalesce(func.sum(Load.miles), 0)).where(
            Load.tenant_id == tenant_id,
            Load.driver_id == driver_id,
            Load.id.in_(pickup_in_week),
        )
    )
    revenue_week = await db.scalar(
        select(func.coalesce(func.sum(Load.rate), 0)).where(
            Load.tenant_id == tenant_id,
            Load.driver_id == driver_id,
            Load.id.in_(pickup_in_week),
        )
    )
    active_loads = await db.scalar(
        select(func.count()).where(
            Load.tenant_id == tenant_id,
            Load.driver_id == driver_id,
            Load.status.in_(["assigned", "dispatched", "arrived_pickup", "in_transit", "arrived_delivery"]),
        )
    )
    first_pu = select(Load.id, func.min(LoadStop.appointment_date).label("pu_date")).select_from(Load).join(
        LoadStop, and_(Load.id == LoadStop.load_id, LoadStop.stop_type == "PICKUP")
    ).where(
        Load.tenant_id == tenant_id,
        Load.driver_id == driver_id,
        ~Load.status.in_(["delivered", "issue_hold"]),
    ).group_by(Load.id).subquery()
    upcoming_stmt = (
        select(Load)
        .options(selectinload(Load.stops))
        .join(first_pu, Load.id == first_pu.c.id)
        .where(first_pu.c.pu_date >= today)
        .order_by(first_pu.c.pu_date.asc())
        .limit(10)
    )
    upcoming_result = await db.execute(upcoming_stmt)
    upcoming_loads = list(upcoming_result.scalars().unique().all())

    def _pickup_display(load):
        pu = _find_load_stop(load.stops, "PICKUP")
        return pu.appointment_date if pu else None

    def _delivery_display(load):
        dr = _find_load_stop(load.stops, "DROP", reverse=True)
        return dr.appointment_date if dr else None

    def _pickup_loc(load):
        pu = _find_load_stop(load.stops, "PICKUP")
        if pu and (pu.facility_name or pu.city):
            return pu.facility_name or f"{pu.city or ''}, {pu.state_or_province or ''}".strip(", ")
        return None

    def _delivery_loc(load):
        dr = _find_load_stop(load.stops, "DROP", reverse=True)
        if dr and (dr.facility_name or dr.city):
            return dr.facility_name or f"{dr.city or ''}, {dr.state_or_province or ''}".strip(", ")
        return None

    person: Person | None = None
    profile: DriverProfile | None = None
    if driver.person_id is not None:
        person = await db.scalar(
            select(Person).where(Person.tenant_id == tenant_id, Person.id == driver.person_id)
        )
        profile = await db.scalar(
            select(DriverProfile).where(
                DriverProfile.tenant_id == tenant_id,
                DriverProfile.person_id == driver.person_id,
            )
        )
    contact = driver_row_to_list_out(driver, person=person, profile=profile)
    driver_data = {
        "id": driver.id,
        "license_number": contact.license_number,
        "license_expiry": contact.license_expiry_date,
        "notes": None,
        "is_active": driver.is_active,
        "first_name": contact.first_name,
        "last_name": contact.last_name,
        "phone": contact.phone,
        "email": contact.email,
    }

    upcoming_items = [
        {
            "id": l.id,
            "load_number": l.load_number,
            "pickup_date": _pickup_display(l),
            "delivery_date": _delivery_display(l),
            "pickup_location": _pickup_loc(l),
            "delivery_location": _delivery_loc(l),
            "status": l.status,
        }
        for l in upcoming_loads
    ]

    return {
        "driver": driver_data,
        "stats": {
            "miles_this_week": int(miles_week or 0),
            "revenue_this_week": float(revenue_week or 0),
            "active_loads": int(active_loads or 0),
        },
        "upcoming_loads": upcoming_items,
    }
