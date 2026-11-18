"""Trip container reads (Phase 3A). Membership is always from trip_loads — not loads.active_trip_id."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.future_movement import (
    LOAD_FUTURE_MOVEMENT_RESERVED,
)
from app.constants.trip_dispatch import (
    ALLOWED_TRIP_JOB_TYPES,
    JOB_TYPE_FREIGHT_LOAD,
    INVALID_TRIP_JOB_TYPE,
    LOADS_NOT_ALLOWED_FOR_MOVEMENT_TRIP,
    MOVEMENT_ORIGIN_DESTINATION_REQUIRED,
    OPERATIONAL_MOVEMENT_JOB_TYPES,
    TRIP_MOVEMENT_PLAN_AUDIT_ACTION,
    TRIP_CONTAINER_STATUS_ASSIGNED,
    TRIP_CONTAINER_STATUS_CANCELLED,
    TRIP_CONTAINER_STATUS_COMPLETED,
    TRIP_CONTAINER_STATUS_IN_PROGRESS,
    TRIP_CONTAINER_STATUS_PLANNED,
    TRIP_LOAD_OPEN_STATUSES,
    TRIP_LOAD_STATUS_WITHIN_ACTIVE,
    TRIP_LOAD_STATUS_WITHIN_COMPLETED,
    TRIP_LOAD_STATUS_WITHIN_PLANNED,
    TRIP_LOAD_STATUS_WITHIN_REMOVED,
    LOAD_COMMERCIALLY_CANCELLED,
    LOAD_NOT_READY_FOR_TRIP,
    TRIP_ASSIGNMENT_LOCKED_IN_PROGRESS,
    TRIP_ASSIGNMENT_SCHEDULE_OVERLAP,
    TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP,
    TRIP_EXECUTION_RESOURCE_CONFLICT,
    TRIP_ASSIGNMENT_OPERATIONAL_OVERRIDE_ELIGIBLE_CODES,
    TRIP_ASSIGNMENT_OVERRIDE_AUDIT_ACTION,
    TRIP_TRAILER_PEER_ASSIGNMENT,
    TRAILER_PHYSICAL_PLANNING_MISMATCH,
    OPERATIONAL_OVERRIDE_STALE,
)
from app.models.driver import Driver  # equipment seam only (operational_driver_id), removed with module 2
from app.models.person import Person
from app.models.equipment_attachment import EquipmentCurrentAttachment
from app.models.future_movement_plan import FutureMovementPlanLoad
from app.models.load import Load, LoadStop
from app.models.trip import Trip, TripLoad
from app.models.trailer import Trailer
from app.models.truck import Truck
from app.schemas.load import NestedDriver, NestedTrailer, NestedTruck
from app.schemas.trip_read import (
    TripAssignmentBody,
    TripDetailResponse,
    TripDispatcherOperationalOverride,
    TripFirstMemberSummary,
    TripListItemResponse,
    TripMemberLoadSummary,
    TripMovementPlanBody,
    TripScheduleBody,
)
from app.utils.pagination import paginate
from app.services.dispatch_trips import mint_next_trip_number


def _normalize_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    s = value.strip()
    return s or None


def _normalize_job_type(job_type: str | None) -> str:
    jt = (job_type or JOB_TYPE_FREIGHT_LOAD).strip() or JOB_TYPE_FREIGHT_LOAD
    if jt not in ALLOWED_TRIP_JOB_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "detail": f"Unsupported job_type '{jt}'",
                "code": INVALID_TRIP_JOB_TYPE,
            },
        )
    return jt


def _validate_movement_trip_create(
    job_type: str,
    load_ids: list[int] | None,
    *,
    movement_origin: str | None,
    movement_destination: str | None,
) -> None:
    if job_type in OPERATIONAL_MOVEMENT_JOB_TYPES:
        if load_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "detail": "Operational movement trips cannot attach commercial loads at create",
                    "code": LOADS_NOT_ALLOWED_FOR_MOVEMENT_TRIP,
                },
            )
        if not _normalize_optional_text(movement_origin) or not _normalize_optional_text(movement_destination):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "detail": "movement_origin and movement_destination are required for this job_type",
                    "code": MOVEMENT_ORIGIN_DESTINATION_REQUIRED,
                },
            )


async def _write_trip_movement_plan_audit(
    db: AsyncSession,
    tenant_id: int,
    trip: Trip,
    *,
    movement_origin: str | None,
    movement_destination: str | None,
    snapshot_before: dict[str, Any] | None = None,
    actor_user_id: int | None = None,
    actor_label: str | None = None,
    request_id: str | None = None,
) -> None:
    from app.services.audit_events import write_audit_event

    origin = _normalize_optional_text(movement_origin)
    dest = _normalize_optional_text(movement_destination)
    if origin is None and dest is None:
        return
    await write_audit_event(
        db,
        tenant_id=int(tenant_id),
        module="trips",
        entity_type="trip",
        entity_id=str(int(trip.id)),
        entity_label=str(trip.trip_number),
        action=TRIP_MOVEMENT_PLAN_AUDIT_ACTION,
        source="api",
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=request_id,
        correlation_id=request_id,
        snapshot_before=snapshot_before,
        snapshot_after={
            "movement_origin": origin,
            "movement_destination": dest,
            "job_type": trip.job_type,
        },
        best_effort=True,
    )


def _movement_plan_snapshot(trip: Trip) -> dict[str, Any]:
    return {
        "movement_origin": _normalize_optional_text(trip.movement_origin),
        "movement_destination": _normalize_optional_text(trip.movement_destination),
        "job_type": trip.job_type,
    }


def _trip_load_is_open_clause():
    """OPEN = planned|active AND completed_at IS NULL AND removed_at IS NULL."""
    return and_(
        TripLoad.status_within_trip.in_(TRIP_LOAD_OPEN_STATUSES),
        TripLoad.completed_at.is_(None),
        TripLoad.removed_at.is_(None),
    )


def _trip_load_is_open_active_clause():
    return and_(
        TripLoad.status_within_trip == TRIP_LOAD_STATUS_WITHIN_ACTIVE,
        TripLoad.completed_at.is_(None),
        TripLoad.removed_at.is_(None),
    )


def _trip_load_is_open_planned_clause():
    return and_(
        TripLoad.status_within_trip == TRIP_LOAD_STATUS_WITHIN_PLANNED,
        TripLoad.completed_at.is_(None),
        TripLoad.removed_at.is_(None),
    )


def _fmpl_is_open_clause():
    return and_(
        FutureMovementPlanLoad.released_at.is_(None),
        FutureMovementPlanLoad.converted_at.is_(None),
    )


async def assert_load_reservation_clear(
    db: AsyncSession,
    tenant_id: int,
    load_id: int,
    *,
    converting_plan_id: int | None = None,
) -> None:
    """One open FMP reservation OR one open planned TripLoad — not both; not a foreign FMP."""
    from app.services.future_movement_plans import tenant_has_fmp_schema

    if await tenant_has_fmp_schema(db):
        open_fmpl = await db.scalar(
            select(FutureMovementPlanLoad).where(
                FutureMovementPlanLoad.tenant_id == tenant_id,
                FutureMovementPlanLoad.load_id == load_id,
                _fmpl_is_open_clause(),
            )
        )
        if open_fmpl is not None:
            if converting_plan_id is not None and int(open_fmpl.plan_id) == int(converting_plan_id):
                pass
            else:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "detail": "Load has an open future movement plan reservation",
                        "code": LOAD_FUTURE_MOVEMENT_RESERVED,
                    },
                )

    other_planned = await db.scalar(
        select(TripLoad).where(
            TripLoad.tenant_id == tenant_id,
            TripLoad.load_id == load_id,
            _trip_load_is_open_planned_clause(),
        )
    )
    if other_planned is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Load already has an open planned membership on another trip",
                "code": "LOAD_PLANNED_ON_OTHER_TRIP",
            },
        )


def _num(v: Any) -> float | None:
    if v is None:
        return None
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (int, float)):
        return float(v)
    return float(v)


def _one_stop_line(st: LoadStop) -> str:
    city = (st.city or "").strip()
    stp = (st.state_or_province or "").strip()
    if city and stp:
        return f"{city}, {stp}"
    if city:
        return city
    if st.facility_name and str(st.facility_name).strip():
        return str(st.facility_name).strip()[:80]
    return "—"


async def _stop_route_summary_map(
    db: AsyncSession, tenant_id: int, load_ids: list[int]
) -> dict[int, str]:
    if not load_ids:
        return {}
    res = await db.execute(
        select(LoadStop)
        .where(
            LoadStop.tenant_id == tenant_id,
            LoadStop.load_id.in_(load_ids),
        )
        .order_by(LoadStop.load_id, LoadStop.sequence)
    )
    by_load: dict[int, list[LoadStop]] = {}
    for row in res.scalars():
        st = row
        by_load.setdefault(st.load_id, []).append(st)
    out: dict[int, str] = {}
    for lid, stops in by_load.items():
        parts: list[str] = []
        for s in stops:
            line = _one_stop_line(s)
            if line != "—":
                parts.append(line)
        if parts:
            out[lid] = " → ".join(parts)
    return out


def _nd_from_person(person: Person) -> NestedDriver:
    """Nested read model of the assigned Person (has the driver role); ``id`` is the person id."""
    from app.schemas.driver import _person_primary_phone_for_overlay

    return NestedDriver(
        id=int(person.id),
        first_name=str(person.first_name or "").strip() or " ",
        last_name=str(person.last_name or "").strip() or " ",
        phone=_person_primary_phone_for_overlay(person),
        email=(str(person.email).strip() or None) if person.email else None,
    )


async def list_trips(
    db: AsyncSession,
    tenant_id: int,
    *,
    search: str | None = None,
    status: str | None = None,
    page: int = 1,
    size: int = 25,
) -> dict[str, Any]:
    """List trips: member_load_count and first_member are derived from trip_loads (active rows only), not loads.active_trip_id."""
    stmt = select(Trip).where(Trip.tenant_id == tenant_id)
    st = (status or "").strip()
    if st:
        stmt = stmt.where(Trip.status == st)
    q = (search or "").strip()
    if q:
        pat = f"%{q}%"
        load_match = (
            select(TripLoad.trip_id)
            .join(
                Load,
                and_(TripLoad.tenant_id == Load.tenant_id, TripLoad.load_id == Load.id),
            )
            .where(
                TripLoad.tenant_id == tenant_id,
                or_(
                    Load.load_number.ilike(pat),
                    Load.broker_name_snapshot.ilike(pat),
                    Load.broker_load_reference.ilike(pat),
                ),
            )
            .distinct()
        )
        stmt = stmt.where(or_(Trip.trip_number.ilike(pat), Trip.id.in_(load_match)))

    stmt = stmt.order_by(Trip.id.desc())
    paged = await paginate(db, stmt, page=page, size=size)
    trips: list[Trip] = paged["items"]
    tids = [int(t.id) for t in trips]
    if not tids:
        return {"items": [], "page": paged["page"], "size": paged["size"], "total": paged["total"]}

    cnt_rows = await db.execute(
        select(TripLoad.trip_id, func.count().label("cnt"))
        .where(
            TripLoad.tenant_id == tenant_id,
            TripLoad.trip_id.in_(tids),
            _trip_load_is_open_clause(),
        )
        .group_by(TripLoad.trip_id)
    )
    count_map: dict[int, int] = {int(r[0]): int(r[1]) for r in cnt_rows.all()}

    mrows = (
        await db.execute(
            select(TripLoad, Load)
            .join(
                Load,
                and_(TripLoad.tenant_id == Load.tenant_id, TripLoad.load_id == Load.id),
            )
            .where(
                TripLoad.tenant_id == tenant_id,
                TripLoad.trip_id.in_(tids),
                _trip_load_is_open_clause(),
            )
        )
    ).all()

    by_trip: dict[int, list[tuple[TripLoad, Load]]] = {}
    for tl, lo in mrows:
        by_trip.setdefault(int(tl.trip_id), []).append((tl, lo))
    first_by_trip: dict[int, tuple[TripLoad, Load]] = {}
    for tid, pairs in by_trip.items():
        pairs.sort(
            key=lambda p: (p[0].sequence_hint is None, p[0].sequence_hint or 0, p[0].added_at),
        )
        first_by_trip[tid] = pairs[0]

    first_load_ids = [int(lo.id) for _, lo in first_by_trip.values()]
    route_by = await _stop_route_summary_map(db, tenant_id, first_load_ids)

    person_ids = {t.person_id for t in trips if t.person_id is not None}
    truck_ids = {t.truck_id for t in trips if t.truck_id is not None}
    trailer_ids = {t.trailer_id for t in trips if t.trailer_id is not None}
    people_by_id: dict[int, Person] = {}
    if person_ids:
        res = await db.execute(select(Person).where(Person.tenant_id == tenant_id, Person.id.in_(person_ids)))
        for pr in res.scalars():
            people_by_id[int(pr.id)] = pr
    tk_map: dict[int, Truck] = {}
    if truck_ids:
        res = await db.execute(select(Truck).where(Truck.tenant_id == tenant_id, Truck.id.in_(truck_ids)))
        for t in res.scalars():
            tk_map[int(t.id)] = t
    trr_map: dict[int, Trailer] = {}
    if trailer_ids:
        res = await db.execute(select(Trailer).where(Trailer.tenant_id == tenant_id, Trailer.id.in_(trailer_ids)))
        for t in res.scalars():
            trr_map[int(t.id)] = t

    items: list[TripListItemResponse] = []
    for tr in trips:
        tid = int(tr.id)
        p_obj = people_by_id.get(int(tr.person_id)) if tr.person_id is not None else None
        nd = _nd_from_person(p_obj) if p_obj else None
        t_obj = tk_map.get(tr.truck_id) if tr.truck_id is not None else None
        nt = NestedTruck.model_validate(t_obj) if t_obj else None
        r_obj = trr_map.get(tr.trailer_id) if tr.trailer_id is not None else None
        ntr = NestedTrailer.model_validate(r_obj) if r_obj else None

        fm: TripFirstMemberSummary | None = None
        if tid in first_by_trip:
            _, lo = first_by_trip[tid]
            lid = int(lo.id)
            fm = TripFirstMemberSummary(
                load_number=lo.load_number,
                broker_name_snapshot=lo.broker_name_snapshot,
                broker_load_reference=lo.broker_load_reference,
                stop_route_summary=route_by.get(lid),
            )

        items.append(
            TripListItemResponse(
                id=tid,
                trip_number=tr.trip_number,
                status=tr.status,
                job_type=tr.job_type,
                person_id=tr.person_id,
                driver=nd,
                truck_id=tr.truck_id,
                truck=nt,
                trailer_id=tr.trailer_id,
                trailer=ntr,
                assigned_at=tr.assigned_at,
                completed_at=tr.completed_at,
                cancelled_at=tr.cancelled_at,
                planned_start_at=tr.planned_start_at,
                expected_completion_at=tr.expected_completion_at,
                movement_origin=_normalize_optional_text(tr.movement_origin),
                movement_destination=_normalize_optional_text(tr.movement_destination),
                created_at=tr.created_at,
                updated_at=tr.updated_at,
                member_load_count=count_map.get(tid, 0),
                first_member=fm,
            )
        )

    return {"items": items, "page": paged["page"], "size": paged["size"], "total": paged["total"]}


async def get_trip_detail(db: AsyncSession, tenant_id: int, trip_id: int) -> TripDetailResponse | None:
    tr = await db.get(Trip, trip_id)
    if tr is None or tr.tenant_id != tenant_id:
        return None

    members_stmt: Select[tuple[TripLoad, Load]] = (
        select(TripLoad, Load)
        .join(
            Load,
            and_(TripLoad.tenant_id == Load.tenant_id, TripLoad.load_id == Load.id),
        )
        .where(
            TripLoad.tenant_id == tenant_id,
            TripLoad.trip_id == trip_id,
        )
        .order_by(TripLoad.added_at)
    )
    mrows = (await db.execute(members_stmt)).all()

    load_ids = [int(row[1].id) for row in mrows]
    route_by_load = await _stop_route_summary_map(db, tenant_id, load_ids)

    member_loads: list[TripMemberLoadSummary] = []
    for tl, lo in mrows:
        lo_id = int(lo.id)
        member_loads.append(
            TripMemberLoadSummary(
                trip_load_id=int(tl.id),
                load_id=lo_id,
                status_within_trip=tl.status_within_trip,
                sequence_hint=tl.sequence_hint,
                added_at=tl.added_at,
                completed_at=tl.completed_at,
                removed_at=tl.removed_at,
                load_number=lo.load_number,
                broker_name_snapshot=lo.broker_name_snapshot,
                broker_load_reference=lo.broker_load_reference,
                commodity=lo.commodity,
                rate=_num(lo.rate),
                customer_rate=_num(lo.customer_rate),
                stop_route_summary=route_by_load.get(lo_id),
            )
        )
    # Optional: re-order by sequence_hint (nulls last) then added_at
    member_loads.sort(
        key=lambda m: (m.sequence_hint is None, m.sequence_hint or 0, m.added_at),
    )

    assignee: Person | None = None
    if tr.person_id is not None:
        assignee = await db.get(Person, tr.person_id)
        if assignee and int(assignee.tenant_id) != tenant_id:
            assignee = None
    truck: Truck | None = None
    if tr.truck_id is not None:
        truck = await db.get(Truck, tr.truck_id)
        if truck and truck.tenant_id != tenant_id:
            truck = None
    trailer: Trailer | None = None
    if tr.trailer_id is not None:
        trailer = await db.get(Trailer, tr.trailer_id)
        if trailer and trailer.tenant_id != tenant_id:
            trailer = None

    nd = _nd_from_person(assignee) if assignee else None
    operational_driver_id = (
        await db.scalar(
            select(Driver.id)
            .where(Driver.tenant_id == tenant_id, Driver.person_id == tr.person_id)
            .order_by(Driver.is_active.desc(), Driver.id.asc())
            .limit(1)
        )
        if tr.person_id is not None
        else None
    )
    nt = NestedTruck.model_validate(truck) if truck else None
    ntr = NestedTrailer.model_validate(trailer) if trailer else None

    return TripDetailResponse(
        id=int(tr.id),
        operational_driver_id=int(operational_driver_id) if operational_driver_id is not None else None,
        tenant_id=int(tr.tenant_id),
        trip_number=tr.trip_number,
        status=tr.status,
        job_type=tr.job_type,
        person_id=tr.person_id,
        driver=nd,
        truck_id=tr.truck_id,
        truck=nt,
        trailer_id=tr.trailer_id,
        trailer=ntr,
        assigned_at=tr.assigned_at,
        completed_at=tr.completed_at,
        cancelled_at=tr.cancelled_at,
        planned_start_at=tr.planned_start_at,
        expected_completion_at=tr.expected_completion_at,
        movement_origin=_normalize_optional_text(tr.movement_origin),
        movement_destination=_normalize_optional_text(tr.movement_destination),
        created_at=tr.created_at,
        updated_at=tr.updated_at,
        legacy_dispatch_trip_id=tr.legacy_dispatch_trip_id,
        member_loads=member_loads,
    )


DRIVER_NOT_ASSIGNABLE = "DRIVER_NOT_ASSIGNABLE"


async def person_assignment_block_reason(db: AsyncSession, tenant_id: int, person_id: int) -> str | None:
    """Why a Person cannot take a new driver assignment on a Trip, or None when assignable.

    Assignable: the Person is ACTIVE, holds an active DRIVER role, is not terminated on or before today, and has
    either an APPROVED DRIVER application or no DRIVER application at all. Pay readiness is not checked here.
    """
    from app.models.person import PEOPLE_STATUS_ACTIVE
    from app.models.person_application import PersonApplication
    from app.schemas.application_onboarding import ApplicationOnboardingStatus
    from app.services.people_workspace import person_has_active_driver_role

    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if person is None or str(person.status or "") != PEOPLE_STATUS_ACTIVE:
        # SUSPENDED and DISABLED cannot receive new operational assignments.
        return "Person record is not ACTIVE"
    if not await person_has_active_driver_role(db, tenant_id=tenant_id, person_id=person_id):
        return "Person does not have an active DRIVER role"
    term = getattr(person, "termination_date", None)
    if term is not None and term <= datetime.now(timezone.utc).date():
        return "Person is terminated"
    statuses = set(
        (
            await db.scalars(
                select(PersonApplication.status).where(
                    PersonApplication.tenant_id == tenant_id,
                    PersonApplication.person_id == person_id,
                    func.upper(func.coalesce(PersonApplication.requested_role_code, "DRIVER")) == "DRIVER",
                )
            )
        ).all()
    )
    if statuses and ApplicationOnboardingStatus.APPROVED.value not in statuses:
        return "Onboarding application is not approved"
    return None


async def _validate_assignment_targets(
    db: AsyncSession,
    tenant_id: int,
    *,
    person_id: int | None,
    truck_id: int | None,
    trailer_id: int | None,
    current_person_id: int | None = None,
) -> None:
    """Existence + tenant checks; eligibility only for a newly assigned driver (not current_person_id)."""
    if person_id is not None:
        pr = await db.get(Person, person_id)
        if pr is None or int(pr.tenant_id) != tenant_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
        if person_id != current_person_id:
            reason = await person_assignment_block_reason(db, tenant_id, person_id)
            if reason:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={"detail": reason, "code": DRIVER_NOT_ASSIGNABLE},
                )
    if truck_id is not None:
        t = await db.get(Truck, truck_id)
        if t is None or t.tenant_id != tenant_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Truck not found")
    if trailer_id is not None:
        r = await db.get(Trailer, trailer_id)
        if r is None or r.tenant_id != tenant_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trailer not found")


async def _lock_load_for_membership(db: AsyncSession, tenant_id: int, load_id: int) -> Load:
    """Lock the Load row so concurrent membership writes serialize per Load."""
    load = await db.scalar(
        select(Load)
        .where(Load.tenant_id == tenant_id, Load.id == load_id)
        .with_for_update()
    )
    if load is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Load not found")
    return load


async def _lock_trip_for_mutation(db: AsyncSession, tenant_id: int, trip_id: int) -> Trip:
    """Lock Trip row (FOR UPDATE). Call before status checks / membership insert on this trip."""
    trip = await db.scalar(
        select(Trip)
        .where(Trip.tenant_id == tenant_id, Trip.id == trip_id)
        .with_for_update()
    )
    if trip is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return trip


def _raise_if_trip_already_completed(trip: Trip) -> None:
    if trip.status == TRIP_CONTAINER_STATUS_COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip is already completed", "code": "TRIP_ALREADY_COMPLETED"},
        )


async def _sync_load_active_trip_pointer(db: AsyncSession, tenant_id: int, load_id: int) -> None:
    """Set loads.active_trip_id from the open ACTIVE trip_loads row only (compatibility mirror)."""
    load = await db.scalar(select(Load).where(Load.tenant_id == tenant_id, Load.id == load_id))
    if load is None:
        return
    other = await db.scalar(
        select(TripLoad)
        .where(
            TripLoad.tenant_id == tenant_id,
            TripLoad.load_id == load_id,
            _trip_load_is_open_active_clause(),
        )
        .order_by(TripLoad.id.asc())
        .limit(1)
    )
    if other is not None:
        load.active_trip_id = int(other.trip_id)
    else:
        load.active_trip_id = None
    await db.flush()


async def _insert_trip_load_row(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    load_id: int,
    *,
    sequence_hint: int | None,
    status_within: str = TRIP_LOAD_STATUS_WITHIN_PLANNED,
    converting_fmp_plan_id: int | None = None,
) -> None:
    """Insert TripLoad. ``converting_fmp_plan_id`` may only be set by FMP convert (self-reservation)."""
    # Lock order: Trip then Load (serialize vs Trip /complete).
    trip = await _lock_trip_for_mutation(db, tenant_id, trip_id)
    if trip.status == TRIP_CONTAINER_STATUS_CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip is cancelled", "code": "TRIP_CANCELLED"},
        )
    _raise_if_trip_already_completed(trip)

    load = await _lock_load_for_membership(db, tenant_id, load_id)

    if status_within == TRIP_LOAD_STATUS_WITHIN_PLANNED:
        await assert_load_reservation_clear(
            db,
            tenant_id,
            load_id,
            converting_plan_id=converting_fmp_plan_id,
        )
        if (load.status or "").strip().lower() != "ready":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "detail": "Load must be ready before planned trip membership",
                    "code": LOAD_NOT_READY_FOR_TRIP,
                },
            )

    same = await db.scalar(
        select(TripLoad).where(
            TripLoad.tenant_id == tenant_id,
            TripLoad.trip_id == trip_id,
            TripLoad.load_id == load_id,
            _trip_load_is_open_clause(),
        )
    )
    if same is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Load already on this trip", "code": "DUPLICATE_TRIP_LOAD_MEMBERSHIP"},
        )

    if status_within == TRIP_LOAD_STATUS_WITHIN_PLANNED:
        other_planned = await db.scalar(
            select(TripLoad).where(
                TripLoad.tenant_id == tenant_id,
                TripLoad.load_id == load_id,
                _trip_load_is_open_planned_clause(),
                TripLoad.trip_id != trip_id,
            )
        )
        if other_planned is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "detail": "Load already has an open planned membership on another trip",
                    "code": "LOAD_PLANNED_ON_OTHER_TRIP",
                },
            )
    elif status_within == TRIP_LOAD_STATUS_WITHIN_ACTIVE:
        other_active = await db.scalar(
            select(TripLoad).where(
                TripLoad.tenant_id == tenant_id,
                TripLoad.load_id == load_id,
                _trip_load_is_open_active_clause(),
                TripLoad.trip_id != trip_id,
            )
        )
        if other_active is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"detail": "Load already active on another trip", "code": "LOAD_ACTIVE_ON_OTHER_TRIP"},
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"detail": "Unsupported trip_load status for insert", "code": "INVALID_TRIP_LOAD_STATUS"},
        )

    now = datetime.now(timezone.utc)
    db.add(
        TripLoad(
            tenant_id=tenant_id,
            trip_id=trip_id,
            load_id=load_id,
            status_within_trip=status_within,
            sequence_hint=sequence_hint,
            added_at=now,
            completed_at=None,
            removed_at=None,
        )
    )
    try:
        await db.flush()
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Open TripLoad membership uniqueness violated",
                "code": "LOAD_ACTIVE_ON_OTHER_TRIP"
                if status_within == TRIP_LOAD_STATUS_WITHIN_ACTIVE
                else "LOAD_PLANNED_ON_OTHER_TRIP",
            },
        ) from exc

    if status_within == TRIP_LOAD_STATUS_WITHIN_ACTIVE:
        await _sync_load_active_trip_pointer(db, tenant_id, load_id)
    # PLANNED: never set or sync active_trip_id to the planned trip.


async def create_planned_trip(
    db: AsyncSession,
    tenant_id: int,
    *,
    status: str | None = None,
    job_type: str | None = None,
    person_id: int | None = None,
    truck_id: int | None = None,
    trailer_id: int | None = None,
    load_ids: list[int] | None = None,
    planned_start_at: datetime | None = None,
    expected_completion_at: datetime | None = None,
    movement_origin: str | None = None,
    movement_destination: str | None = None,
    actor_user_id: int | None = None,
    actor_label: str | None = None,
    request_id: str | None = None,
) -> TripDetailResponse:
    # POST /trips creates planned Trips only; promotion is PUT …/assignment (Decision 14).
    st = (status or TRIP_CONTAINER_STATUS_PLANNED).strip() or TRIP_CONTAINER_STATUS_PLANNED
    if st != TRIP_CONTAINER_STATUS_PLANNED:
        raise HTTPException(
            status_code=400,
            detail={
                "detail": "Trip create only allows status 'planned' (or omit)",
                "code": "INVALID_TRIP_STATUS",
            },
        )
    jt = _normalize_job_type(job_type)
    if len(st) > 32:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="status/job_type too long")

    lids = [int(x) for x in (load_ids or [])]
    _validate_movement_trip_create(
        jt,
        lids,
        movement_origin=movement_origin,
        movement_destination=movement_destination,
    )

    await _validate_assignment_targets(db, tenant_id, person_id=person_id, truck_id=truck_id, trailer_id=trailer_id)

    origin_norm = _normalize_optional_text(movement_origin) if jt in OPERATIONAL_MOVEMENT_JOB_TYPES else None
    dest_norm = _normalize_optional_text(movement_destination) if jt in OPERATIONAL_MOVEMENT_JOB_TYPES else None

    trip_number = await mint_next_trip_number(db, tenant_id)
    trip = Trip(
        tenant_id=tenant_id,
        trip_number=trip_number,
        status=st,
        job_type=jt,
        trailer_move_id=None,
        legacy_dispatch_trip_id=None,
        person_id=person_id,
        truck_id=truck_id,
        trailer_id=trailer_id,
        assigned_at=None,
        cancelled_at=None,
        planned_start_at=planned_start_at,
        expected_completion_at=expected_completion_at,
        movement_origin=origin_norm,
        movement_destination=dest_norm,
    )
    db.add(trip)
    await db.flush()

    if jt in OPERATIONAL_MOVEMENT_JOB_TYPES:
        await _write_trip_movement_plan_audit(
            db,
            tenant_id,
            trip,
            movement_origin=origin_norm,
            movement_destination=dest_norm,
            snapshot_before=None,
            actor_user_id=actor_user_id,
            actor_label=actor_label,
            request_id=request_id,
        )

    for lid in sorted(lids, key=int):
        await assert_load_reservation_clear(db, tenant_id, int(lid))
        await _insert_trip_load_row(db, tenant_id, int(trip.id), int(lid), sequence_hint=None)

    detail = await get_trip_detail(db, tenant_id, int(trip.id))
    assert detail is not None
    return detail


async def add_load_to_trip(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    load_id: int,
    *,
    sequence_hint: int | None = None,
) -> TripDetailResponse:
    await _insert_trip_load_row(db, tenant_id, trip_id, load_id, sequence_hint=sequence_hint)
    detail = await get_trip_detail(db, tenant_id, trip_id)
    assert detail is not None
    return detail


async def remove_load_from_trip(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    load_id: int,
) -> TripDetailResponse:
    trip = await _lock_trip_for_mutation(db, tenant_id, trip_id)
    if trip.status == TRIP_CONTAINER_STATUS_CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip is cancelled", "code": "TRIP_CANCELLED"},
        )
    _raise_if_trip_already_completed(trip)

    await _lock_load_for_membership(db, tenant_id, load_id)

    tl = await db.scalar(
        select(TripLoad).where(
            TripLoad.tenant_id == tenant_id,
            TripLoad.trip_id == trip_id,
            TripLoad.load_id == load_id,
            _trip_load_is_open_clause(),
        )
    )
    if tl is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"detail": "No active trip_load membership for this load", "code": "TRIP_LOAD_NOT_FOUND"},
        )

    now = datetime.now(timezone.utc)
    tl.status_within_trip = TRIP_LOAD_STATUS_WITHIN_REMOVED
    tl.removed_at = now
    tl.completed_at = None
    await db.flush()

    await _sync_load_active_trip_pointer(db, tenant_id, load_id)

    detail = await get_trip_detail(db, tenant_id, trip_id)
    assert detail is not None
    return detail


async def close_open_trip_load_memberships_for_commercial_cancel(
    db: AsyncSession,
    tenant_id: int,
    load_id: int,
) -> int:
    """Mark OPEN TripLoad rows removed for a commercially cancelled Load.

    Preserves trip_loads rows and Trip/custody history. Does not cancel the Trip.
    """
    trows = (
        await db.scalars(
            select(TripLoad).where(
                TripLoad.tenant_id == tenant_id,
                TripLoad.load_id == load_id,
                _trip_load_is_open_clause(),
            )
        )
    ).all()
    if not trows:
        return 0

    now = datetime.now(timezone.utc)
    for tl in trows:
        tl.status_within_trip = TRIP_LOAD_STATUS_WITHIN_REMOVED
        tl.removed_at = now
        tl.completed_at = None
    await db.flush()
    await _sync_load_active_trip_pointer(db, tenant_id, load_id)
    return len(trows)


def raise_membership_transition_requires_custody(*, action: str) -> None:
    """Public bare /activate and /complete are closed after Custody Slice 2."""
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "detail": (
                f"Bare membership {action} is closed. Use the custody transition endpoint "
                f"(accept-custody, yard-handoff, or take-custody) instead."
            ),
            "code": "MEMBERSHIP_TRANSITION_REQUIRES_CUSTODY",
        },
    )


async def _get_trip_load_row(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    load_id: int,
    *,
    open_only: bool = False,
) -> TripLoad | None:
    """Issue I17: prefer the latest open membership when multiple historical rows exist."""
    clauses = [
        TripLoad.tenant_id == tenant_id,
        TripLoad.trip_id == trip_id,
        TripLoad.load_id == load_id,
    ]
    if open_only:
        clauses.append(_trip_load_is_open_clause())
    stmt = (
        select(TripLoad)
        .where(and_(*clauses))
        .order_by(TripLoad.id.desc())
        .limit(1)
    )
    return await db.scalar(stmt)


async def get_open_planned_trip_for_load(
    db: AsyncSession, tenant_id: int, load_id: int
) -> tuple[int, str] | None:
    """Issue I13: canonical open PLANNED membership (not active_trip_id)."""
    row = await db.execute(
        select(Trip.id, Trip.trip_number)
        .select_from(TripLoad)
        .join(
            Trip,
            and_(Trip.tenant_id == TripLoad.tenant_id, Trip.id == TripLoad.trip_id),
        )
        .where(
            TripLoad.tenant_id == tenant_id,
            TripLoad.load_id == load_id,
            _trip_load_is_open_planned_clause(),
        )
        .order_by(TripLoad.id.desc())
        .limit(1)
    )
    hit = row.first()
    if hit is None:
        return None
    return int(hit[0]), str(hit[1] or "")


async def _activate_trip_load_membership_locked(
    db: AsyncSession,
    tenant_id: int,
    trip: Trip,
    load: Load,
    *,
    require_trailer: bool = False,
) -> TripLoad:
    """planned → active. Assumes Trip and Load rows are already locked (Trip then Load)."""
    trip_id = int(trip.id)
    load_id = int(load.id)
    load_status = (load.status or "").strip().lower()
    if load_status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Commercially cancelled loads cannot be activated on a Trip",
                "code": LOAD_COMMERCIALLY_CANCELLED,
            },
        )
    if load_status != "ready":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Load must be ready before membership activation",
                "code": LOAD_NOT_READY_FOR_TRIP,
            },
        )
    _raise_if_trip_already_completed(trip)
    if trip.status == TRIP_CONTAINER_STATUS_CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip is cancelled", "code": "TRIP_CANCELLED"},
        )

    tl = await _get_trip_load_row(db, tenant_id, trip_id, load_id, open_only=True)
    if tl is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"detail": "No open trip_load membership for this load", "code": "TRIP_LOAD_NOT_FOUND"},
        )

    # Idempotent: already open ACTIVE on this membership.
    if (
        tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_ACTIVE
        and tl.completed_at is None
        and tl.removed_at is None
    ):
        return tl

    if tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_COMPLETED or tl.completed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Completed membership cannot be activated",
                "code": "MEMBERSHIP_ALREADY_COMPLETED",
            },
        )
    if tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_REMOVED or tl.removed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Removed membership cannot be activated",
                "code": "MEMBERSHIP_ALREADY_REMOVED",
            },
        )
    if tl.status_within_trip != TRIP_LOAD_STATUS_WITHIN_PLANNED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Membership is not planned",
                "code": "MEMBERSHIP_NOT_PLANNED",
            },
        )

    if trip.status not in (TRIP_CONTAINER_STATUS_ASSIGNED, TRIP_CONTAINER_STATUS_IN_PROGRESS):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": f"Trip status '{trip.status}' cannot activate membership",
                "code": "INVALID_TRIP_STATUS_FOR_ACTIVATE",
            },
        )

    if trip.status == TRIP_CONTAINER_STATUS_ASSIGNED and (
        trip.person_id is None or trip.truck_id is None or trip.trailer_id is None
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Driver, truck, and trailer must be assigned before activating a Load membership",
                "code": "TRIP_ASSIGNMENT_INCOMPLETE",
            },
        )

    if require_trailer and trip.trailer_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Trip trailer is required for custody transitions",
                "code": "TRIP_TRAILER_REQUIRED",
            },
        )

    other_active = await db.scalar(
        select(TripLoad).where(
            TripLoad.tenant_id == tenant_id,
            TripLoad.load_id == load_id,
            _trip_load_is_open_active_clause(),
            TripLoad.id != tl.id,
        )
    )
    if other_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Load already active on another trip", "code": "LOAD_ACTIVE_ON_OTHER_TRIP"},
        )

    tl.status_within_trip = TRIP_LOAD_STATUS_WITHIN_ACTIVE
    tl.completed_at = None
    tl.removed_at = None
    try:
        await db.flush()
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Load already active on another trip", "code": "LOAD_ACTIVE_ON_OTHER_TRIP"},
        ) from exc

    await _sync_load_active_trip_pointer(db, tenant_id, load_id)
    return tl


async def _complete_trip_load_membership_locked(
    db: AsyncSession,
    tenant_id: int,
    trip: Trip,
    load: Load,
) -> TripLoad:
    """active → completed. Assumes Trip and Load rows are already locked (Trip then Load)."""
    trip_id = int(trip.id)
    load_id = int(load.id)

    tl = await _get_trip_load_row(db, tenant_id, trip_id, load_id, open_only=True)
    if tl is None:
        tl = await db.scalar(
            select(TripLoad)
            .where(
                TripLoad.tenant_id == tenant_id,
                TripLoad.trip_id == trip_id,
                TripLoad.load_id == load_id,
                TripLoad.status_within_trip == TRIP_LOAD_STATUS_WITHIN_COMPLETED,
            )
            .order_by(TripLoad.id.desc())
            .limit(1)
        )
    if tl is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"detail": "No open trip_load membership for this load", "code": "TRIP_LOAD_NOT_FOUND"},
        )

    # Idempotent: already completed on this membership (allowed even if Trip is completed).
    if tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_COMPLETED and tl.completed_at is not None:
        return tl

    # Parent Trip already completed: do not mutate remaining memberships via product API.
    if trip.status == TRIP_CONTAINER_STATUS_COMPLETED:
        if (
            tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_ACTIVE
            and tl.completed_at is None
            and tl.removed_at is None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"detail": "Trip is already completed", "code": "TRIP_ALREADY_COMPLETED"},
            )
        if tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_REMOVED or tl.removed_at is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "detail": "Removed membership cannot be completed",
                    "code": "MEMBERSHIP_ALREADY_REMOVED",
                },
            )
        if tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_PLANNED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "detail": "Planned membership cannot be completed",
                    "code": "MEMBERSHIP_NOT_ACTIVE",
                },
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip is already completed", "code": "TRIP_ALREADY_COMPLETED"},
        )

    if trip.status == TRIP_CONTAINER_STATUS_CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip is cancelled", "code": "TRIP_CANCELLED"},
        )

    if tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_REMOVED or tl.removed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Removed membership cannot be completed",
                "code": "MEMBERSHIP_ALREADY_REMOVED",
            },
        )
    if tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_PLANNED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Planned membership cannot be completed",
                "code": "MEMBERSHIP_NOT_ACTIVE",
            },
        )
    if not (
        tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_ACTIVE
        and tl.completed_at is None
        and tl.removed_at is None
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Membership is not active",
                "code": "MEMBERSHIP_NOT_ACTIVE",
            },
        )

    now = datetime.now(timezone.utc)
    tl.status_within_trip = TRIP_LOAD_STATUS_WITHIN_COMPLETED
    tl.completed_at = now
    # removed_at remains NULL for normal completion.
    await db.flush()

    await _sync_load_active_trip_pointer(db, tenant_id, load_id)
    return tl


async def activate_trip_load_membership(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    load_id: int,
) -> TripDetailResponse:
    """Public bare activate is closed (Custody Slice 2). Use accept-custody / take-custody."""
    raise_membership_transition_requires_custody(action="activate")
    raise AssertionError("unreachable")


async def complete_trip_load_membership(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    load_id: int,
) -> TripDetailResponse:
    """Public bare complete is closed (Custody Slice 2). Use yard-handoff."""
    raise_membership_transition_requires_custody(action="complete")
    raise AssertionError("unreachable")


def _assignment_snapshot(trip: Trip) -> dict[str, object | None]:
    return {
        "person_id": trip.person_id,
        "truck_id": trip.truck_id,
        "trailer_id": trip.trailer_id,
        "status": trip.status,
        "assigned_at": trip.assigned_at.isoformat() if trip.assigned_at else None,
    }


def _half_open_intervals_overlap(
    start_a: datetime | None,
    end_a: datetime | None,
    start_b: datetime | None,
    end_b: datetime | None,
) -> bool:
    """True when [start_a, end_a) and [start_b, end_b) overlap; missing bounds → no overlap (F-01-D1)."""
    if start_a is None or end_a is None or start_b is None or end_b is None:
        return False
    return start_a < end_b and start_b < end_a


async def _lock_person_identity(db: AsyncSession, tenant_id: int, person_id: int) -> None:
    found = await db.scalar(
        select(Person.id)
        .where(Person.tenant_id == tenant_id, Person.id == person_id)
        .with_for_update()
    )
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")


async def _lock_truck_identity(db: AsyncSession, tenant_id: int, truck_id: int) -> None:
    found = await db.scalar(
        select(Truck.id)
        .where(Truck.tenant_id == tenant_id, Truck.id == truck_id)
        .with_for_update()
    )
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Truck not found")


async def _lock_trailer_identity(db: AsyncSession, tenant_id: int, trailer_id: int) -> None:
    found = await db.scalar(
        select(Trailer.id)
        .where(Trailer.tenant_id == tenant_id, Trailer.id == trailer_id)
        .with_for_update()
    )
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trailer not found")


def _assignment_resource_id_sets(
    trip: Trip,
    *,
    person_id: int | None,
    truck_id: int | None,
    trailer_id: int | None,
) -> tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]:
    """Collect prior + proposed resource IDs for F-01 locking (reassignment)."""
    drivers: set[int] = set()
    trucks: set[int] = set()
    trailers: set[int] = set()
    for d in (trip.person_id, person_id):
        if d is not None:
            drivers.add(int(d))
    for t in (trip.truck_id, truck_id):
        if t is not None:
            trucks.add(int(t))
    for r in (trip.trailer_id, trailer_id):
        if r is not None:
            trailers.add(int(r))
    return (tuple(sorted(drivers)), tuple(sorted(trucks)), tuple(sorted(trailers)))


async def _lock_trip_assignment_resource_identities(
    db: AsyncSession,
    tenant_id: int,
    trip: Trip,
    *,
    person_id: int | None,
    truck_id: int | None,
    trailer_id: int | None,
) -> None:
    """F-01-TX: deterministic driver → truck → trailer identity locks (ascending id within each kind)."""
    person_ids, truck_ids, trailer_ids = _assignment_resource_id_sets(
        trip,
        person_id=person_id,
        truck_id=truck_id,
        trailer_id=trailer_id,
    )
    for did in person_ids:
        await _lock_person_identity(db, tenant_id, did)
    for tid in truck_ids:
        await _lock_truck_identity(db, tenant_id, tid)
    for rid in trailer_ids:
        await _lock_trailer_identity(db, tenant_id, rid)


async def _lock_trip_current_resource_identities(
    db: AsyncSession, tenant_id: int, trip: Trip
) -> None:
    await _lock_trip_assignment_resource_identities(
        db,
        tenant_id,
        trip,
        person_id=trip.person_id,
        truck_id=trip.truck_id,
        trailer_id=trip.trailer_id,
    )


async def _assert_f01_committed_assignment_gates(
    db: AsyncSession,
    tenant_id: int,
    trip: Trip,
    *,
    person_id: int | None,
    truck_id: int | None,
    trailer_id: int | None,
    conflicts: list[dict[str, Any]] | None = None,
) -> None:
    """F-01: lock resource identity rows, then Decision 10 + committed interval exclusivity."""
    await _lock_trip_assignment_resource_identities(
        db,
        tenant_id,
        trip,
        person_id=person_id,
        truck_id=truck_id,
        trailer_id=trailer_id,
    )
    await _validate_decision10_schedule_overlap(
        db,
        tenant_id,
        trip=trip,
        person_id=person_id,
        truck_id=truck_id,
        trailer_id=trailer_id,
        conflicts=conflicts,
    )
    await _validate_committed_assignment_schedule_exclusivity(
        db,
        tenant_id,
        trip=trip,
        person_id=person_id,
        truck_id=truck_id,
        trailer_id=trailer_id,
        conflicts=conflicts,
    )
    await _collect_trailer_peer_assignment_conflicts(
        db,
        tenant_id,
        trip=trip,
        trailer_id=trailer_id,
        conflicts=conflicts,
    )
    await _collect_trailer_physical_planning_mismatch(
        db,
        tenant_id,
        truck_id=truck_id,
        trailer_id=trailer_id,
        conflicts=conflicts,
    )


def _assignment_conflict_key(code: str, **parts: int | str | None) -> str:
    items = sorted((k, str(v) if v is not None else "") for k, v in parts.items())
    return f"{code}:" + "|".join(f"{k}={v}" for k, v in items)


def _conflict_record(
    *,
    code: str,
    message: str,
    resource: str,
    resource_id: int | None = None,
    peer_trip_id: int | None = None,
    peer_trip_number: str | None = None,
    physical_truck_id: int | None = None,
    **key_parts: int | str | None,
) -> dict[str, Any]:
    return {
        "conflict_key": _assignment_conflict_key(code, **key_parts),
        "code": code,
        "message": message,
        "resource": resource,
        "resource_id": resource_id,
        "peer_trip_id": peer_trip_id,
        "peer_trip_number": peer_trip_number,
        "physical_truck_id": physical_truck_id,
    }


def _raise_assignment_conflicts(conflicts: list[dict[str, Any]]) -> None:
    if not conflicts:
        return
    primary = conflicts[0]
    eligible = all(c.get("code") in TRIP_ASSIGNMENT_OPERATIONAL_OVERRIDE_ELIGIBLE_CODES for c in conflicts)
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "detail": primary["message"],
            "code": primary["code"],
            "override_eligible": eligible,
            "conflicts": conflicts,
        },
    )


async def _collect_trailer_peer_assignment_conflicts(
    db: AsyncSession,
    tenant_id: int,
    *,
    trip: Trip,
    trailer_id: int | None,
    conflicts: list[dict[str, Any]] | None,
) -> None:
    """Same trailer on another assigned/in_progress trip (operational visibility; override-eligible)."""
    if trailer_id is None:
        return
    if conflicts is None:
        return
    peers = await db.execute(
        select(Trip).where(
            Trip.tenant_id == tenant_id,
            Trip.status.in_(
                (TRIP_CONTAINER_STATUS_ASSIGNED, TRIP_CONTAINER_STATUS_IN_PROGRESS)
            ),
            Trip.id != trip.id,
            Trip.trailer_id == trailer_id,
        )
    )
    for peer in peers.scalars():
        # Schedule overlap is reported separately; this catches missing/incomplete schedule bounds.
        start_self = trip.planned_start_at
        end_self = trip.expected_completion_at
        if (
            start_self is not None
            and end_self is not None
            and peer.planned_start_at is not None
            and peer.expected_completion_at is not None
            and _half_open_intervals_overlap(
                start_self, end_self, peer.planned_start_at, peer.expected_completion_at
            )
        ):
            continue
        conflicts.append(
            _conflict_record(
                code=TRIP_TRAILER_PEER_ASSIGNMENT,
                message=(
                    f"Trailer is already on trip {peer.trip_number or peer.id} "
                    f"({peer.status}). This assignment is a separate operational plan."
                ),
                resource="trailer",
                resource_id=int(trailer_id),
                peer_trip_id=int(peer.id),
                peer_trip_number=str(peer.trip_number or ""),
                trip_id=int(trip.id),
                peer_id=int(peer.id),
            )
        )


async def _collect_trailer_physical_planning_mismatch(
    db: AsyncSession,
    tenant_id: int,
    *,
    truck_id: int | None,
    trailer_id: int | None,
    conflicts: list[dict[str, Any]] | None,
) -> None:
    """Trip plan truck differs from confirmed physical hook — plan override only (not EQ02)."""
    if conflicts is None or truck_id is None or trailer_id is None:
        return
    hooked_truck_id = await db.scalar(
        select(EquipmentCurrentAttachment.truck_id).where(
            EquipmentCurrentAttachment.tenant_id == tenant_id,
            EquipmentCurrentAttachment.trailer_id == trailer_id,
        )
    )
    if hooked_truck_id is None or int(hooked_truck_id) == int(truck_id):
        return
    conflicts.append(
        _conflict_record(
            code=TRAILER_PHYSICAL_PLANNING_MISMATCH,
            message=(
                f"Trailer is physically hooked to truck {hooked_truck_id}, not truck {truck_id}. "
                "Proceeding updates this trip plan only — use equipment confirm to change physical hook."
            ),
            resource="trailer",
            resource_id=int(trailer_id),
            physical_truck_id=int(hooked_truck_id),
            planned_truck_id=int(truck_id),
            trailer_id=int(trailer_id),
        )
    )


async def _gather_trip_assignment_operational_conflicts(
    db: AsyncSession,
    tenant_id: int,
    trip: Trip,
    *,
    person_id: int | None,
    truck_id: int | None,
    trailer_id: int | None,
) -> list[dict[str, Any]]:
    conflicts: list[dict[str, Any]] = []
    await _assert_f01_committed_assignment_gates(
        db,
        tenant_id,
        trip,
        person_id=person_id,
        truck_id=truck_id,
        trailer_id=trailer_id,
        conflicts=conflicts,
    )
    return conflicts


def _validate_dispatcher_override_keys(
    override: TripDispatcherOperationalOverride,
    conflicts: list[dict[str, Any]],
) -> None:
    eligible = [c for c in conflicts if c.get("code") in TRIP_ASSIGNMENT_OPERATIONAL_OVERRIDE_ELIGIBLE_CODES]
    if not eligible:
        _raise_assignment_conflicts(conflicts)
    expected = {c["conflict_key"] for c in eligible}
    submitted = set(override.conflict_keys)
    if submitted != expected:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Operational conflict changed since confirmation; review and try again",
                "code": OPERATIONAL_OVERRIDE_STALE,
                "override_eligible": True,
                "conflicts": conflicts,
            },
        )


async def _validate_committed_assignment_schedule_exclusivity(
    db: AsyncSession,
    tenant_id: int,
    *,
    trip: Trip,
    person_id: int | None,
    truck_id: int | None,
    trailer_id: int | None,
    conflicts: list[dict[str, Any]] | None = None,
) -> None:
    """F-01 committed assignment: block overlapping bounded intervals on shared resources (assigned peers).

    Planned-only trips (incomplete assignment) skip this check. Missing schedule bounds do not block (F-01-D1).
    """
    if person_id is None or truck_id is None or trailer_id is None:
        return

    start_self = trip.planned_start_at
    end_self = trip.expected_completion_at
    if start_self is None or end_self is None:
        return

    asset_filters = []
    if person_id is not None:
        asset_filters.append(Trip.person_id == person_id)
    if truck_id is not None:
        asset_filters.append(Trip.truck_id == truck_id)
    if trailer_id is not None:
        asset_filters.append(Trip.trailer_id == trailer_id)
    if not asset_filters:
        return

    peers = await db.execute(
        select(Trip).where(
            Trip.tenant_id == tenant_id,
            Trip.status.in_(
                (TRIP_CONTAINER_STATUS_ASSIGNED, TRIP_CONTAINER_STATUS_IN_PROGRESS)
            ),
            Trip.id != trip.id,
            or_(*asset_filters),
        )
    )
    for peer in peers.scalars():
        if not _half_open_intervals_overlap(
            start_self,
            end_self,
            peer.planned_start_at,
            peer.expected_completion_at,
        ):
            continue
        resource = "trailer"
        resource_id = trailer_id
        if peer.person_id == person_id and person_id is not None:
            resource = "driver"
            resource_id = person_id
        elif peer.truck_id == truck_id and truck_id is not None:
            resource = "truck"
            resource_id = truck_id
        entry = _conflict_record(
            code=TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP,
            message="Committed trip schedule overlaps another trip on the same resource",
            resource=resource,
            resource_id=int(resource_id) if resource_id is not None else None,
            peer_trip_id=int(peer.id),
            peer_trip_number=str(peer.trip_number or ""),
            trip_id=int(trip.id),
            peer_id=int(peer.id),
            resource_kind=resource,
        )
        if conflicts is not None:
            conflicts.append(entry)
            continue
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": entry["message"],
                "code": TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP,
                "override_eligible": True,
                "conflicts": [entry],
            },
        )


async def _assert_no_conflicting_in_progress_execution(
    db: AsyncSession, tenant_id: int, trip: Trip
) -> None:
    """F-01 T2: at most one in_progress trip per driver/truck/trailer."""
    asset_filters = []
    if trip.person_id is not None:
        asset_filters.append(Trip.person_id == trip.person_id)
    if trip.truck_id is not None:
        asset_filters.append(Trip.truck_id == trip.truck_id)
    if trip.trailer_id is not None:
        asset_filters.append(Trip.trailer_id == trip.trailer_id)
    if not asset_filters:
        return

    conflict = await db.scalar(
        select(Trip.id).where(
            Trip.tenant_id == tenant_id,
            Trip.status == TRIP_CONTAINER_STATUS_IN_PROGRESS,
            Trip.id != trip.id,
            or_(*asset_filters),
        )
    )
    if conflict is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Another trip is already in progress on the same driver, truck, or trailer",
                "code": TRIP_EXECUTION_RESOURCE_CONFLICT,
            },
        )


async def _validate_decision10_schedule_overlap(
    db: AsyncSession,
    tenant_id: int,
    *,
    trip: Trip,
    person_id: int | None,
    truck_id: int | None,
    trailer_id: int | None,
    conflicts: list[dict[str, Any]] | None = None,
) -> None:
    """Issue I16 — Decision 10 (MASTER Appendix G): overlap only when both bounds exist.

    Missing planned_start_at or missing expected_completion_at on the in_progress Trip
    does not hard-block (no invented dates).
    """
    if trip.planned_start_at is None:
        return
    asset_filters = []
    if person_id is not None:
        asset_filters.append(Trip.person_id == person_id)
    if truck_id is not None:
        asset_filters.append(Trip.truck_id == truck_id)
    if trailer_id is not None:
        asset_filters.append(Trip.trailer_id == trailer_id)
    if not asset_filters:
        return
    others = await db.execute(
        select(Trip)
        .where(
            Trip.tenant_id == tenant_id,
            Trip.status == TRIP_CONTAINER_STATUS_IN_PROGRESS,
            Trip.id != trip.id,
            or_(*asset_filters),
        )
    )
    for other in others.scalars():
        if other.expected_completion_at is None:
            continue
        if trip.planned_start_at < other.expected_completion_at:
            entry = _conflict_record(
                code=TRIP_ASSIGNMENT_SCHEDULE_OVERLAP,
                message="Planned start overlaps current in-progress trip expected completion",
                resource="driver" if person_id == other.person_id else "truck",
                resource_id=int(person_id or truck_id or trailer_id or 0) or None,
                peer_trip_id=int(other.id),
                peer_trip_number=str(other.trip_number or ""),
                trip_id=int(trip.id),
                peer_id=int(other.id),
            )
            if conflicts is not None:
                conflicts.append(entry)
                continue
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "detail": entry["message"],
                    "code": TRIP_ASSIGNMENT_SCHEDULE_OVERLAP,
                    "override_eligible": True,
                    "conflicts": [entry],
                },
            )


async def update_trip_assignment(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    body: TripAssignmentBody,
    *,
    actor_user_id: int | None,
    actor_label: str | None,
    request_id: str | None = None,
) -> TripDetailResponse:
    """Decision 14A: update trip driver/truck/trailer; optional planned→assigned; audit only (no loads/dispatch_trips)."""
    trip = await _lock_trip_for_mutation(db, tenant_id, trip_id)
    if trip.status == TRIP_CONTAINER_STATUS_CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip is cancelled", "code": "TRIP_CANCELLED"},
        )
    _raise_if_trip_already_completed(trip)

    if trip.status == TRIP_CONTAINER_STATUS_IN_PROGRESS and (
        body.person_id == trip.person_id
        and body.truck_id == trip.truck_id
        and body.trailer_id == trip.trailer_id
    ):
        detail = await get_trip_detail(db, tenant_id, trip_id)
        assert detail is not None
        return detail

    if trip.status == TRIP_CONTAINER_STATUS_IN_PROGRESS and (
        body.person_id != trip.person_id
        or body.truck_id != trip.truck_id
        or body.trailer_id != trip.trailer_id
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Assignment cannot change while trip is in progress; use the approved recovery path",
                "code": TRIP_ASSIGNMENT_LOCKED_IN_PROGRESS,
            },
        )

    await _validate_assignment_targets(
        db,
        tenant_id,
        person_id=body.person_id,
        truck_id=body.truck_id,
        trailer_id=body.trailer_id,
        current_person_id=trip.person_id,
    )

    before = _assignment_snapshot(trip)

    conflicts = await _gather_trip_assignment_operational_conflicts(
        db,
        tenant_id,
        trip,
        person_id=body.person_id,
        truck_id=body.truck_id,
        trailer_id=body.trailer_id,
    )
    override = body.dispatcher_operational_override
    if conflicts:
        if override is None:
            _raise_assignment_conflicts(conflicts)
        _validate_dispatcher_override_keys(override, conflicts)
        from app.services.audit_events import write_audit_event

        await write_audit_event(
            db,
            tenant_id=int(tenant_id),
            module="trips",
            entity_type="trip",
            entity_id=str(int(trip.id)),
            entity_label=str(trip.trip_number),
            action=TRIP_ASSIGNMENT_OVERRIDE_AUDIT_ACTION,
            source="api",
            actor_user_id=actor_user_id,
            actor_label=actor_label,
            request_id=request_id,
            correlation_id=request_id,
            snapshot_before={"assignment": dict(before), "conflicts": conflicts},
            snapshot_after={
                "assignment": {
                    "person_id": body.person_id,
                    "truck_id": body.truck_id,
                    "trailer_id": body.trailer_id,
                },
                "override_reason": override.reason.strip(),
                "conflict_keys": list(override.conflict_keys),
            },
            context_json={"trip_number": trip.trip_number},
            best_effort=False,
        )
    elif override is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "No operational conflict remains for this override",
                "code": OPERATIONAL_OVERRIDE_STALE,
                "override_eligible": False,
            },
        )

    trip.person_id = body.person_id
    trip.truck_id = body.truck_id
    trip.trailer_id = body.trailer_id

    complete = (
        body.person_id is not None and body.truck_id is not None and body.trailer_id is not None
    )
    now = datetime.now(timezone.utc)
    if complete:
        if trip.assigned_at is None:
            trip.assigned_at = now
        if trip.status == TRIP_CONTAINER_STATUS_PLANNED:
            trip.status = TRIP_CONTAINER_STATUS_ASSIGNED
    else:
        if trip.status == TRIP_CONTAINER_STATUS_ASSIGNED:
            trip.status = TRIP_CONTAINER_STATUS_PLANNED

    trip.updated_at = now
    await db.flush()

    after = _assignment_snapshot(trip)
    if before != after:
        from app.services.audit_events import write_audit_event

        await write_audit_event(
            db,
            tenant_id=int(tenant_id),
            module="trips",
            entity_type="trip",
            entity_id=str(int(trip.id)),
            entity_label=str(trip.trip_number),
            action="trip_assignment_updated",
            source="api",
            actor_user_id=actor_user_id,
            actor_label=actor_label,
            request_id=request_id,
            correlation_id=request_id,
            snapshot_before=dict(before),
            snapshot_after=dict(after),
            context_json={"trip_number": trip.trip_number},
            best_effort=True,
        )

    detail = await get_trip_detail(db, tenant_id, trip_id)
    assert detail is not None
    return detail


async def update_trip_schedule(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    body: TripScheduleBody,
) -> TripDetailResponse:
    """COMMIT 4a: update planned_start_at / expected_completion_at only (no assignment/status/LoadStop)."""
    trip = await _lock_trip_for_mutation(db, tenant_id, trip_id)
    if trip.status == TRIP_CONTAINER_STATUS_CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip is cancelled", "code": "TRIP_CANCELLED"},
        )
    _raise_if_trip_already_completed(trip)

    if trip.person_id is not None or trip.truck_id is not None or trip.trailer_id is not None:
        await _lock_trip_assignment_resource_identities(
            db,
            tenant_id,
            trip,
            person_id=trip.person_id,
            truck_id=trip.truck_id,
            trailer_id=trip.trailer_id,
        )

    now = datetime.now(timezone.utc)
    trip.planned_start_at = body.planned_start_at
    trip.expected_completion_at = body.expected_completion_at
    trip.updated_at = now

    await _validate_decision10_schedule_overlap(
        db,
        tenant_id,
        trip=trip,
        person_id=trip.person_id,
        truck_id=trip.truck_id,
        trailer_id=trip.trailer_id,
    )

    await _validate_committed_assignment_schedule_exclusivity(
        db,
        tenant_id,
        trip=trip,
        person_id=trip.person_id,
        truck_id=trip.truck_id,
        trailer_id=trip.trailer_id,
    )

    await db.flush()

    detail = await get_trip_detail(db, tenant_id, trip_id)
    assert detail is not None
    return detail


async def update_trip_movement_plan(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    body: TripMovementPlanBody,
    *,
    actor_user_id: int | None = None,
    actor_label: str | None = None,
    request_id: str | None = None,
) -> TripDetailResponse:
    """Dispatch CP3: operational origin/destination + schedule for non-freight trips."""
    trip = await _lock_trip_for_mutation(db, tenant_id, trip_id)
    if trip.status == TRIP_CONTAINER_STATUS_CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip is cancelled", "code": "TRIP_CANCELLED"},
        )
    _raise_if_trip_already_completed(trip)

    if trip.job_type not in OPERATIONAL_MOVEMENT_JOB_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "detail": "Movement plan updates apply to operational movement job types only",
                "code": INVALID_TRIP_JOB_TYPE,
            },
        )

    origin = _normalize_optional_text(body.movement_origin)
    dest = _normalize_optional_text(body.movement_destination)
    if not origin or not dest:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "detail": "movement_origin and movement_destination are required",
                "code": MOVEMENT_ORIGIN_DESTINATION_REQUIRED,
            },
        )

    if trip.person_id is not None or trip.truck_id is not None or trip.trailer_id is not None:
        await _lock_trip_assignment_resource_identities(
            db,
            tenant_id,
            trip,
            person_id=trip.person_id,
            truck_id=trip.truck_id,
            trailer_id=trip.trailer_id,
        )

    before = _movement_plan_snapshot(trip)
    now = datetime.now(timezone.utc)
    trip.movement_origin = origin
    trip.movement_destination = dest
    trip.planned_start_at = body.planned_start_at
    trip.expected_completion_at = body.expected_completion_at
    trip.updated_at = now

    await _validate_decision10_schedule_overlap(
        db,
        tenant_id,
        trip=trip,
        person_id=trip.person_id,
        truck_id=trip.truck_id,
        trailer_id=trip.trailer_id,
    )

    await _validate_committed_assignment_schedule_exclusivity(
        db,
        tenant_id,
        trip=trip,
        person_id=trip.person_id,
        truck_id=trip.truck_id,
        trailer_id=trip.trailer_id,
    )

    await _write_trip_movement_plan_audit(
        db,
        tenant_id,
        trip,
        movement_origin=origin,
        movement_destination=dest,
        snapshot_before=before,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=request_id,
    )

    await db.flush()

    detail = await get_trip_detail(db, tenant_id, trip_id)
    assert detail is not None
    return detail


async def cancel_trip_manual(db: AsyncSession, tenant_id: int, trip_id: int) -> TripDetailResponse:
    trip = await _lock_trip_for_mutation(db, tenant_id, trip_id)
    _raise_if_trip_already_completed(trip)
    if trip.status == TRIP_CONTAINER_STATUS_CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip already cancelled", "code": "TRIP_ALREADY_CANCELLED"},
        )

    now = datetime.now(timezone.utc)
    trip.status = TRIP_CONTAINER_STATUS_CANCELLED
    trip.cancelled_at = now
    # completed_at must remain NULL on cancel path.
    trip.updated_at = now

    trows = (
        await db.scalars(
            select(TripLoad).where(
                TripLoad.tenant_id == tenant_id,
                TripLoad.trip_id == trip_id,
                _trip_load_is_open_clause(),
            )
        )
    ).all()

    affected: set[int] = set()
    for tl in trows:
        affected.add(int(tl.load_id))
        tl.status_within_trip = TRIP_LOAD_STATUS_WITHIN_REMOVED
        tl.removed_at = now
        tl.completed_at = None

    await db.flush()

    for lid in affected:
        await _sync_load_active_trip_pointer(db, tenant_id, lid)

    drift = (
        await db.scalars(select(Load).where(Load.tenant_id == tenant_id, Load.active_trip_id == trip_id))
    ).all()
    for load in drift:
        await _sync_load_active_trip_pointer(db, tenant_id, int(load.id))

    detail = await get_trip_detail(db, tenant_id, trip_id)
    assert detail is not None
    return detail


async def complete_trip_container(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    *,
    actor_user_id: int | None,
    actor_label: str | None,
    request_id: str | None = None,
) -> TripDetailResponse:
    """Close Trip container: in_progress → completed when zero OPEN TripLoads remain.

    Does not mutate TripLoads, Load.status, active_trip_id, custody, payroll, or dispatch_trips.
    """
    trip = await _lock_trip_for_mutation(db, tenant_id, trip_id)

    # Idempotent: already completed — do not rewrite completed_at / updated_at / audit.
    if trip.status == TRIP_CONTAINER_STATUS_COMPLETED:
        detail = await get_trip_detail(db, tenant_id, trip_id)
        assert detail is not None
        return detail

    if trip.status == TRIP_CONTAINER_STATUS_CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip is cancelled", "code": "TRIP_CANCELLED"},
        )

    if trip.status != TRIP_CONTAINER_STATUS_IN_PROGRESS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": f"Trip status '{trip.status}' cannot be completed",
                "code": "INVALID_TRIP_STATUS_FOR_COMPLETE",
            },
        )

    open_rows = (
        await db.scalars(
            select(TripLoad).where(
                TripLoad.tenant_id == tenant_id,
                TripLoad.trip_id == trip_id,
                _trip_load_is_open_clause(),
            )
        )
    ).all()

    if open_rows:
        has_active = any(
            tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_ACTIVE for tl in open_rows
        )
        if has_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "detail": "Trip still has open active Load membership(s)",
                    "code": "OPEN_ACTIVE_MEMBERSHIP_REMAINS",
                },
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": "Trip still has open planned Load membership(s)",
                "code": "OPEN_PLANNED_MEMBERSHIP_REMAINS",
            },
        )

    now = datetime.now(timezone.utc)
    before_status = trip.status
    trip.status = TRIP_CONTAINER_STATUS_COMPLETED
    trip.completed_at = now
    trip.updated_at = now
    await db.flush()

    from app.services.audit_events import write_audit_event

    await write_audit_event(
        db,
        tenant_id=int(tenant_id),
        module="trips",
        entity_type="trip",
        entity_id=str(int(trip.id)),
        entity_label=str(trip.trip_number),
        action="trip_completed",
        source="api",
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=request_id,
        correlation_id=request_id,
        snapshot_before={"status": before_status, "completed_at": None},
        snapshot_after={
            "status": TRIP_CONTAINER_STATUS_COMPLETED,
            "completed_at": now.isoformat(),
            "trip_number": trip.trip_number,
        },
        context_json={"trip_number": trip.trip_number},
        best_effort=True,
    )

    detail = await get_trip_detail(db, tenant_id, trip_id)
    assert detail is not None
    return detail


def _validate_execution_signal_source(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"detail": "source is required", "code": "EXECUTION_SIGNAL_SOURCE_REQUIRED"},
        )
    if s == "future_geofence":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "detail": "source 'future_geofence' is reserved for a future implementation",
                "code": "EXECUTION_SIGNAL_SOURCE_RESERVED",
            },
        )
    if s not in {"dispatcher_manual", "driver_app"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "detail": "Invalid source. Allowed: dispatcher_manual, driver_app",
                "code": "EXECUTION_SIGNAL_SOURCE_INVALID",
            },
        )
    return s


async def start_trip_execution_from_signal(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    *,
    signal_source: str,
    reason_note: str | None,
    signal_at: datetime | None,
    actor_user_id: int | None,
    actor_label: str | None,
    request_id: str | None = None,
) -> TripDetailResponse:
    """Decision 7 slice: move Trip.status assigned→in_progress from an accepted real signal.

    Guardrails (explicit):
    - No Load.status writes
    - No dispatch_trips writes
    - No custody/terminal/payroll/board side effects
    """
    trip = await _lock_trip_for_mutation(db, tenant_id, trip_id)

    if trip.status == TRIP_CONTAINER_STATUS_CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip is cancelled", "code": "TRIP_CANCELLED"},
        )
    if trip.status == TRIP_CONTAINER_STATUS_COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip is already completed", "code": "TRIP_ALREADY_COMPLETED"},
        )
    if trip.status == TRIP_CONTAINER_STATUS_PLANNED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Trip must be assigned before starting execution", "code": "TRIP_NOT_ASSIGNED"},
        )

    src = _validate_execution_signal_source(signal_source)
    accepted_at = signal_at or datetime.now(timezone.utc)

    # Idempotency: already in_progress returns current detail without duplicate audit row.
    if trip.status == TRIP_CONTAINER_STATUS_IN_PROGRESS:
        detail = await get_trip_detail(db, tenant_id, trip_id)
        assert detail is not None
        return detail

    if trip.status != TRIP_CONTAINER_STATUS_ASSIGNED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "detail": f"Trip status '{trip.status}' cannot start execution",
                "code": "TRIP_INVALID_STATUS_FOR_EXECUTION_START",
            },
        )

    await _lock_trip_current_resource_identities(db, tenant_id, trip)
    await _assert_no_conflicting_in_progress_execution(db, tenant_id, trip)

    before = _assignment_snapshot(trip)

    trip.status = TRIP_CONTAINER_STATUS_IN_PROGRESS
    trip.updated_at = accepted_at
    await db.flush()

    after = _assignment_snapshot(trip)
    if before != after:
        from app.services.audit_events import write_audit_event

        await write_audit_event(
            db,
            tenant_id=int(tenant_id),
            module="trips",
            entity_type="trip",
            entity_id=str(int(trip.id)),
            entity_label=str(trip.trip_number),
            action="trip_execution_started",
            source="api",
            actor_user_id=actor_user_id,
            actor_label=actor_label,
            request_id=request_id,
            correlation_id=request_id,
            snapshot_before=dict(before),
            snapshot_after=dict(after),
            context_json={
                "signal_source": src,
                "reason_note": (reason_note or None),
                "signal_at": accepted_at.isoformat(),
            },
            event_at=accepted_at,
            best_effort=True,
        )

    detail = await get_trip_detail(db, tenant_id, trip_id)
    assert detail is not None
    return detail
