from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.enforce import require_dispatch_pilot_capability
from app.deps.auth import CurrentUser, get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.schemas.custody import (
    AcceptCustodyBody,
    CustodyTransitionResponse,
    FinalDeliveryBody,
    TakeCustodyBody,
    YardHandoffBody,
)
from app.schemas.load_stop_execution import (
    StopExecutionBody,
    StopExecutionResponse,
    UnloadingExecutionResponse,
)
from app.schemas.trip_read import (
    AddTripLoadBody,
    CreatePlannedTripBody,
    TripAssignmentBody,
    TripExecutionSignalBody,
    TripDetailResponse,
    TripListPageResponse,
    TripMovementPlanBody,
    TripScheduleBody,
)
from app.services import load_stop_execution
from app.services import trips as trips_service
from app.services import load_custody_transitions as custody_transitions

router = APIRouter(prefix="/trips", tags=["trips"])


@router.post("", response_model=TripDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_planned_trip(
    body: CreatePlannedTripBody,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(require_dispatch_pilot_capability("trips.records", "create")),
    db: AsyncSession = Depends(get_tenant_db),
) -> TripDetailResponse:
    actor_user_id = int(user.tenant_user.id) if user.tenant_user else None
    actor_label = None if user.tenant_user else f"platform:{user.user.id}"
    rid = getattr(request.state, "request_id", None)
    detail = await trips_service.create_planned_trip(
        db,
        tenant_id,
        status=body.status,
        job_type=body.job_type,
        driver_id=body.driver_id,
        truck_id=body.truck_id,
        trailer_id=body.trailer_id,
        load_ids=body.load_ids,
        planned_start_at=body.planned_start_at,
        expected_completion_at=body.expected_completion_at,
        movement_origin=body.movement_origin,
        movement_destination=body.movement_destination,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=str(rid) if rid else None,
    )
    await db.commit()
    return detail


@router.post("/{trip_id}/cancel", response_model=TripDetailResponse)
async def cancel_trip(
    trip_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> TripDetailResponse:
    detail = await trips_service.cancel_trip_manual(db, tenant_id, trip_id)
    await db.commit()
    return detail


@router.post("/{trip_id}/complete", response_model=TripDetailResponse)
async def complete_trip(
    trip_id: int,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> TripDetailResponse:
    """Close Trip container (in_progress → completed) when zero OPEN TripLoads remain."""
    actor_user_id = int(user.tenant_user.id) if user.tenant_user else None
    actor_label = None if user.tenant_user else f"platform:{user.user.id}"
    rid = getattr(request.state, "request_id", None)
    detail = await trips_service.complete_trip_container(
        db,
        tenant_id,
        trip_id,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=str(rid) if rid else None,
    )
    await db.commit()
    return detail


@router.post("/{trip_id}/loads", response_model=TripDetailResponse)
async def add_load_to_trip(
    trip_id: int,
    body: AddTripLoadBody,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> TripDetailResponse:
    detail = await trips_service.add_load_to_trip(
        db, tenant_id, trip_id, body.load_id, sequence_hint=body.sequence_hint
    )
    await db.commit()
    return detail


@router.post("/{trip_id}/loads/{load_id}/remove", response_model=TripDetailResponse)
async def remove_load_from_trip(
    trip_id: int,
    load_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> TripDetailResponse:
    detail = await trips_service.remove_load_from_trip(db, tenant_id, trip_id, load_id)
    await db.commit()
    return detail


@router.post("/{trip_id}/loads/{load_id}/activate", response_model=TripDetailResponse)
async def activate_trip_load(
    trip_id: int,
    load_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> TripDetailResponse:
    """Closed after Custody Slice 2 — use accept-custody / take-custody."""
    detail = await trips_service.activate_trip_load_membership(db, tenant_id, trip_id, load_id)
    await db.commit()
    return detail


@router.post("/{trip_id}/loads/{load_id}/complete", response_model=TripDetailResponse)
async def complete_trip_load(
    trip_id: int,
    load_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> TripDetailResponse:
    """Closed after Custody Slice 2 — use yard-handoff."""
    detail = await trips_service.complete_trip_load_membership(db, tenant_id, trip_id, load_id)
    await db.commit()
    return detail


@router.post(
    "/{trip_id}/loads/{load_id}/accept-custody",
    response_model=CustodyTransitionResponse,
)
async def accept_load_custody(
    trip_id: int,
    load_id: int,
    body: AcceptCustodyBody | None = None,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> CustodyTransitionResponse:
    """Initial pickup: unknown custody → Trip custody + planned→active."""
    out = await custody_transitions.accept_load_custody(
        db,
        tenant_id,
        trip_id,
        load_id,
        body,
        actor_user_id=int(user.tenant_user.id) if user.tenant_user else None,
    )
    await db.commit()
    return out


@router.post(
    "/{trip_id}/loads/{load_id}/yard-handoff",
    response_model=CustodyTransitionResponse,
)
async def yard_handoff_load_custody(
    trip_id: int,
    load_id: int,
    body: YardHandoffBody,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> CustodyTransitionResponse:
    """Yard handoff: trip custody → terminal custody + active→completed."""
    out = await custody_transitions.yard_handoff_load_custody(
        db,
        tenant_id,
        trip_id,
        load_id,
        body,
        actor_user_id=int(user.tenant_user.id) if user.tenant_user else None,
    )
    await db.commit()
    return out


@router.post(
    "/{trip_id}/loads/{load_id}/final-delivery",
    response_model=CustodyTransitionResponse,
)
async def final_delivery_load_custody(
    trip_id: int,
    load_id: int,
    body: FinalDeliveryBody | None = None,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> CustodyTransitionResponse:
    """Consignee/receiver final delivery: trip custody → delivered + active→completed."""
    out = await custody_transitions.final_delivery_load_custody(
        db,
        tenant_id,
        trip_id,
        load_id,
        body,
        actor_user_id=int(user.tenant_user.id) if user.tenant_user else None,
    )
    await db.commit()
    return out


@router.post(
    "/{trip_id}/loads/{load_id}/take-custody",
    response_model=CustodyTransitionResponse,
)
async def take_load_custody(
    trip_id: int,
    load_id: int,
    body: TakeCustodyBody | None = None,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> CustodyTransitionResponse:
    """Terminal takeover: terminal custody → outbound Trip custody + planned→active."""
    out = await custody_transitions.take_load_custody(
        db,
        tenant_id,
        trip_id,
        load_id,
        body,
        actor_user_id=int(user.tenant_user.id) if user.tenant_user else None,
    )
    await db.commit()
    return out


def _stop_execution_actor(user: CurrentUser) -> tuple[int | None, str | None]:
    actor_user_id = int(user.tenant_user.id) if user.tenant_user else None
    actor_label = None if user.tenant_user else f"platform:{user.user.id}"
    return actor_user_id, actor_label


@router.post(
    "/{trip_id}/loads/{load_id}/stops/{stop_id}/arrival",
    response_model=StopExecutionResponse,
)
async def record_stop_arrival(
    trip_id: int,
    load_id: int,
    stop_id: int,
    body: StopExecutionBody,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> StopExecutionResponse:
    """Set arrived_at once for one existing stop. Does not change custody or Load.status."""
    actor_user_id, actor_label = _stop_execution_actor(user)
    rid = getattr(request.state, "request_id", None)
    out = await load_stop_execution.record_stop_arrival(
        db,
        tenant_id,
        trip_id,
        load_id,
        stop_id,
        body,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=str(rid) if rid else None,
    )
    await db.commit()
    return out


@router.post(
    "/{trip_id}/loads/{load_id}/stops/{stop_id}/departure",
    response_model=StopExecutionResponse,
)
async def record_stop_departure(
    trip_id: int,
    load_id: int,
    stop_id: int,
    body: StopExecutionBody,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> StopExecutionResponse:
    """Set departed_at once after arrival. Does not change custody or Load.status."""
    actor_user_id, actor_label = _stop_execution_actor(user)
    rid = getattr(request.state, "request_id", None)
    out = await load_stop_execution.record_stop_departure(
        db,
        tenant_id,
        trip_id,
        load_id,
        stop_id,
        body,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=str(rid) if rid else None,
    )
    await db.commit()
    return out


@router.post(
    "/{trip_id}/loads/{load_id}/stops/{stop_id}/unloading-started",
    response_model=UnloadingExecutionResponse,
)
async def record_unloading_started(
    trip_id: int,
    load_id: int,
    stop_id: int,
    body: StopExecutionBody,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> UnloadingExecutionResponse:
    """Record unloading start once. Does not change custody, membership, or Trip status."""
    actor_user_id, actor_label = _stop_execution_actor(user)
    rid = getattr(request.state, "request_id", None)
    out = await load_stop_execution.record_unloading_started(
        db,
        tenant_id,
        trip_id,
        load_id,
        stop_id,
        body,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=str(rid) if rid else None,
    )
    await db.commit()
    return out


@router.post(
    "/{trip_id}/loads/{load_id}/stops/{stop_id}/unloading-completed",
    response_model=UnloadingExecutionResponse,
)
async def record_unloading_completed(
    trip_id: int,
    load_id: int,
    stop_id: int,
    body: StopExecutionBody,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> UnloadingExecutionResponse:
    """Record unloading completion once, after start. Does not deliver the Load."""
    actor_user_id, actor_label = _stop_execution_actor(user)
    rid = getattr(request.state, "request_id", None)
    out = await load_stop_execution.record_unloading_completed(
        db,
        tenant_id,
        trip_id,
        load_id,
        stop_id,
        body,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=str(rid) if rid else None,
    )
    await db.commit()
    return out


@router.get("", response_model=TripListPageResponse)
async def list_trips(
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    search: str | None = Query(None, max_length=120),
    status: str | None = Query(None, max_length=64),
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=200),
) -> TripListPageResponse:
    data = await trips_service.list_trips(
        db,
        tenant_id,
        search=search,
        status=status,
        page=page,
        size=size,
    )
    return TripListPageResponse(**data)


@router.get("/{trip_id}", response_model=TripDetailResponse)
async def get_trip(
    trip_id: int,
    tenant_id: int = Depends(require_tenant),
    _user=Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> TripDetailResponse:
    detail = await trips_service.get_trip_detail(db, tenant_id, trip_id)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return detail


@router.put("/{trip_id}/assignment", response_model=TripDetailResponse)
async def put_trip_assignment(
    trip_id: int,
    body: TripAssignmentBody,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(require_dispatch_pilot_capability("trips.assignment", "manage")),
    db: AsyncSession = Depends(get_tenant_db),
) -> TripDetailResponse:
    """Decision 14A: update trip movement assignment only (no loads, custody, or dispatch_trips)."""
    actor_user_id = int(user.tenant_user.id) if user.tenant_user else None
    actor_label = None if user.tenant_user else f"platform:{user.user.id}"
    rid = getattr(request.state, "request_id", None)
    detail = await trips_service.update_trip_assignment(
        db,
        tenant_id,
        trip_id,
        body,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=str(rid) if rid else None,
    )
    await db.commit()
    return detail


@router.put("/{trip_id}/schedule", response_model=TripDetailResponse)
async def put_trip_schedule(
    trip_id: int,
    body: TripScheduleBody,
    tenant_id: int = Depends(require_tenant),
    _user: CurrentUser = Depends(require_dispatch_pilot_capability("trips.schedule", "manage")),
    db: AsyncSession = Depends(get_tenant_db),
) -> TripDetailResponse:
    """COMMIT 4a: update planned_start_at / expected_completion_at only."""
    detail = await trips_service.update_trip_schedule(db, tenant_id, trip_id, body)
    await db.commit()
    return detail


@router.put("/{trip_id}/movement-plan", response_model=TripDetailResponse)
async def put_trip_movement_plan(
    trip_id: int,
    body: TripMovementPlanBody,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(require_dispatch_pilot_capability("trips.schedule", "manage")),
    db: AsyncSession = Depends(get_tenant_db),
) -> TripDetailResponse:
    """Dispatch CP3: operational origin/destination + schedule for movement trips (no Loads)."""
    actor_user_id = int(user.tenant_user.id) if user.tenant_user else None
    actor_label = None if user.tenant_user else f"platform:{user.user.id}"
    rid = getattr(request.state, "request_id", None)
    detail = await trips_service.update_trip_movement_plan(
        db,
        tenant_id,
        trip_id,
        body,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=str(rid) if rid else None,
    )
    await db.commit()
    return detail


@router.post("/{trip_id}/execution-signal", response_model=TripDetailResponse)
async def post_trip_execution_signal(
    trip_id: int,
    body: TripExecutionSignalBody,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
) -> TripDetailResponse:
    """Decision 7 (slice): start trip execution from an accepted real signal (API-only)."""
    actor_user_id = int(user.tenant_user.id) if user.tenant_user else None
    actor_label = None if user.tenant_user else f"platform:{user.user.id}"
    rid = getattr(request.state, "request_id", None)
    detail = await trips_service.start_trip_execution_from_signal(
        db,
        tenant_id,
        trip_id,
        signal_source=body.source,
        reason_note=body.reason_note,
        signal_at=body.signal_at,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=str(rid) if rid else None,
    )
    await db.commit()
    return detail
