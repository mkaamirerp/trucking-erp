"""Custody Slice 2 — operational transitions (accept / yard-handoff / take-custody / final-delivery).

Lock order: Trip FOR UPDATE → Load FOR UPDATE → event/snapshot/TripLoad.
Does not start Trip execution or mutate Load commercial status.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.custody import (
    CUSTODY_EVENT_CORRECTION,
    CUSTODY_EVENT_FINAL_DELIVERY,
    CUSTODY_EVENT_TRIP_ACCEPT,
    CUSTODY_EVENT_TRIP_TAKEOVER,
    CUSTODY_EVENT_YARD_HANDOFF,
    CUSTODY_OWNER_DELIVERED,
    CUSTODY_OWNER_TERMINAL,
    CUSTODY_OWNER_TRIP,
    CUSTODY_OWNER_UNKNOWN,
    CUSTODY_PLACEMENT_ON_TRAILER,
    CUSTODY_PLACEMENT_STAGED,
    CUSTODY_PLACEMENT_UNKNOWN,
    CUSTODY_RECONCILIATION_APPLIED,
    CUSTODY_RECONCILIATION_REVIEW_REQUIRED,
    CUSTODY_SOURCE_API,
    CUSTODY_SOURCE_CORRECTION,
)
from app.constants.trip_dispatch import (
    TRIP_CONTAINER_STATUS_ASSIGNED,
    TRIP_CONTAINER_STATUS_CANCELLED,
    TRIP_CONTAINER_STATUS_COMPLETED,
    TRIP_CONTAINER_STATUS_IN_PROGRESS,
    TRIP_LOAD_STATUS_WITHIN_ACTIVE,
    TRIP_LOAD_STATUS_WITHIN_COMPLETED,
    TRIP_LOAD_STATUS_WITHIN_PLANNED,
    TRIP_LOAD_STATUS_WITHIN_REMOVED,
)
from app.models.load import Load
from app.models.load_custody_event import LoadCustodyEvent
from app.models.terminal import Terminal
from app.models.trailer import Trailer
from app.models.trip import Trip, TripLoad
from app.schemas.custody import (
    AcceptCustodyBody,
    CorrectCustodyEventBody,
    CustodyCorrectionResponse,
    CustodyTransitionResponse,
    FinalDeliveryBody,
    LoadCustodyEventResponse,
    LoadCustodySnapshotResponse,
    TakeCustodyBody,
    YardHandoffBody,
)
from app.services import load_custody as custody_reads
from app.services.trips import (
    _activate_trip_load_membership_locked,
    _complete_trip_load_membership_locked,
    _lock_load_for_membership,
    _lock_trip_for_mutation,
    _raise_if_trip_already_completed,
)


def _conflict(code: str, detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={"detail": detail, "code": code},
    )


def _snapshot_from_load(load: Load) -> LoadCustodySnapshotResponse:
    return LoadCustodySnapshotResponse(
        load_id=int(load.id),
        custody_owner=load.custody_owner,
        custody_trip_id=load.custody_trip_id,
        custody_terminal_id=load.custody_terminal_id,
        custody_placement=load.custody_placement,
        custody_trailer_id=load.custody_trailer_id,
        custody_since_at=load.custody_since_at,
        last_custody_event_id=load.last_custody_event_id,
    )


def _transition_response(
    *,
    load: Load,
    trip: Trip,
    tl: TripLoad,
    event: LoadCustodyEvent,
    replayed: bool,
) -> CustodyTransitionResponse:
    return CustodyTransitionResponse(
        load_id=int(load.id),
        trip_id=int(trip.id),
        trip_status=str(trip.status),
        load_status=str(load.status),
        membership_status_within_trip=str(tl.status_within_trip),
        active_trip_id=int(load.active_trip_id) if load.active_trip_id is not None else None,
        snapshot=_snapshot_from_load(load),
        event=LoadCustodyEventResponse.model_validate(event),
        replayed=replayed,
    )


async def _get_trip_load(
    db: AsyncSession, tenant_id: int, trip_id: int, load_id: int
) -> TripLoad | None:
    return await db.scalar(
        select(TripLoad).where(
            TripLoad.tenant_id == tenant_id,
            TripLoad.trip_id == trip_id,
            TripLoad.load_id == load_id,
        )
    )


def _is_open_active(tl: TripLoad) -> bool:
    return (
        tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_ACTIVE
        and tl.completed_at is None
        and tl.removed_at is None
    )


def _is_open_planned(tl: TripLoad) -> bool:
    return (
        tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_PLANNED
        and tl.completed_at is None
        and tl.removed_at is None
    )


def _is_completed_membership(tl: TripLoad) -> bool:
    return tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_COMPLETED and tl.completed_at is not None


def _raise_if_membership_removed(tl: TripLoad) -> None:
    if tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_REMOVED or tl.removed_at is not None:
        raise _conflict("MEMBERSHIP_ALREADY_REMOVED", "Membership was removed")


def _raise_if_membership_completed(tl: TripLoad) -> None:
    if tl.status_within_trip == TRIP_LOAD_STATUS_WITHIN_COMPLETED or tl.completed_at is not None:
        raise _conflict("MEMBERSHIP_ALREADY_COMPLETED", "Completed membership cannot be activated")


def _yard_handoff_semantic_match(body: YardHandoffBody, event: LoadCustodyEvent) -> bool:
    """True when request matches custody/equipment/location semantics of an existing handoff event.

    Notes and occurred_at are non-semantic and ignored.
    """
    if event.terminal_id is None or int(event.terminal_id) != int(body.terminal_id):
        return False
    if event.placement_after != body.placement:
        return False
    if body.placement == CUSTODY_PLACEMENT_STAGED:
        # Staged clears trailer; any supplied trailer_id is a different request.
        if body.trailer_id is not None:
            return False
        return event.trailer_id is None
    # on_trailer: retained trailer must match when caller supplies trailer_id
    if event.trailer_id is None:
        return False
    if body.trailer_id is not None and int(body.trailer_id) != int(event.trailer_id):
        return False
    return True


def _require_trip_not_terminal(trip: Trip) -> None:
    _raise_if_trip_already_completed(trip)
    if trip.status == TRIP_CONTAINER_STATUS_CANCELLED:
        raise _conflict("TRIP_CANCELLED", "Trip is cancelled")


def _require_trip_eligible_for_custody(trip: Trip) -> None:
    if trip.status not in (TRIP_CONTAINER_STATUS_ASSIGNED, TRIP_CONTAINER_STATUS_IN_PROGRESS):
        raise _conflict(
            "INVALID_TRIP_STATUS_FOR_ACTIVATE",
            f"Trip status '{trip.status}' cannot accept/take custody",
        )
    if trip.status == TRIP_CONTAINER_STATUS_ASSIGNED and (
        trip.driver_id is None or trip.truck_id is None or trip.trailer_id is None
    ):
        raise _conflict(
            "TRIP_ASSIGNMENT_INCOMPLETE",
            "Driver, truck, and trailer must be assigned before custody transitions",
        )
    if trip.trailer_id is None:
        raise _conflict("TRIP_TRAILER_REQUIRED", "Trip trailer is required for custody transitions")


async def _find_event_by_idempotency(
    db: AsyncSession, tenant_id: int, load_id: int, key: str
) -> LoadCustodyEvent | None:
    return await db.scalar(
        select(LoadCustodyEvent).where(
            LoadCustodyEvent.tenant_id == tenant_id,
            LoadCustodyEvent.load_id == load_id,
            LoadCustodyEvent.idempotency_key == key,
        )
    )


async def _get_event_by_id(
    db: AsyncSession, tenant_id: int, event_id: int | None
) -> LoadCustodyEvent | None:
    if event_id is None:
        return None
    return await db.scalar(
        select(LoadCustodyEvent).where(
            LoadCustodyEvent.tenant_id == tenant_id,
            LoadCustodyEvent.id == event_id,
        )
    )


async def _append_event(
    db: AsyncSession,
    *,
    tenant_id: int,
    load_id: int,
    event_type: str,
    occurred_at: datetime,
    custody_owner_after: str,
    placement_after: str,
    trip_id: int | None,
    terminal_id: int | None,
    trailer_id: int | None,
    actor_user_id: int | None,
    notes: str | None,
    idempotency_key: str | None,
) -> LoadCustodyEvent:
    ev = LoadCustodyEvent(
        tenant_id=tenant_id,
        load_id=load_id,
        event_type=event_type,
        occurred_at=occurred_at,
        recorded_at=datetime.now(timezone.utc),
        custody_owner_after=custody_owner_after,
        placement_after=placement_after,
        trip_id=trip_id,
        terminal_id=terminal_id,
        trailer_id=trailer_id,
        actor_user_id=actor_user_id,
        source=CUSTODY_SOURCE_API,
        notes=notes,
        idempotency_key=idempotency_key,
    )
    db.add(ev)
    try:
        await db.flush()
    except IntegrityError as exc:
        raise _conflict(
            "IDEMPOTENCY_KEY_CONFLICT",
            "idempotency_key already used for a different custody event on this Load",
        ) from exc
    return ev


def _apply_snapshot(
    load: Load,
    *,
    owner: str,
    trip_id: int | None,
    terminal_id: int | None,
    placement: str,
    trailer_id: int | None,
    since: datetime,
    event_id: int,
) -> None:
    load.custody_owner = owner
    load.custody_trip_id = trip_id
    load.custody_terminal_id = terminal_id
    load.custody_placement = placement
    load.custody_trailer_id = trailer_id
    load.custody_since_at = since
    load.last_custody_event_id = event_id


# ---------------------------------------------------------------------------
# accept-custody
# ---------------------------------------------------------------------------


async def accept_load_custody(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    load_id: int,
    body: AcceptCustodyBody | None = None,
    *,
    actor_user_id: int | None = None,
) -> CustodyTransitionResponse:
    body = body or AcceptCustodyBody()
    trip = await _lock_trip_for_mutation(db, tenant_id, trip_id)
    load = await _lock_load_for_membership(db, tenant_id, load_id)
    _require_trip_not_terminal(trip)

    tl = await _get_trip_load(db, tenant_id, trip_id, load_id)
    if tl is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"detail": "No trip_load membership for this load", "code": "TRIP_LOAD_NOT_FOUND"},
        )

    # State-based replay
    if (
        _is_open_active(tl)
        and load.custody_owner == CUSTODY_OWNER_TRIP
        and load.custody_trip_id == trip_id
    ):
        last = await _get_event_by_id(db, tenant_id, load.last_custody_event_id)
        if last is not None and last.event_type == CUSTODY_EVENT_TRIP_ACCEPT and last.trip_id == trip_id:
            if body.idempotency_key and last.idempotency_key and last.idempotency_key != body.idempotency_key:
                # Different key on already-complete accept — treat as conflict only if key exists on another event
                existing = await _find_event_by_idempotency(db, tenant_id, load_id, body.idempotency_key)
                if existing is not None and int(existing.id) != int(last.id):
                    raise _conflict(
                        "IDEMPOTENCY_KEY_CONFLICT",
                        "idempotency_key already used for a different custody event on this Load",
                    )
            return _transition_response(load=load, trip=trip, tl=tl, event=last, replayed=True)

    if body.idempotency_key:
        existing = await _find_event_by_idempotency(db, tenant_id, load_id, body.idempotency_key)
        if existing is not None:
            if (
                existing.event_type == CUSTODY_EVENT_TRIP_ACCEPT
                and existing.trip_id == trip_id
                and _is_open_active(tl)
                and load.custody_owner == CUSTODY_OWNER_TRIP
                and load.custody_trip_id == trip_id
            ):
                return _transition_response(load=load, trip=trip, tl=tl, event=existing, replayed=True)
            raise _conflict(
                "IDEMPOTENCY_KEY_CONFLICT",
                "idempotency_key already used for a different custody event on this Load",
            )

    _raise_if_membership_removed(tl)
    _raise_if_membership_completed(tl)
    if not _is_open_planned(tl):
        raise _conflict("MEMBERSHIP_NOT_PLANNED", "Membership is not planned")

    other_active = await db.scalar(
        select(TripLoad).where(
            TripLoad.tenant_id == tenant_id,
            TripLoad.load_id == load_id,
            TripLoad.status_within_trip == TRIP_LOAD_STATUS_WITHIN_ACTIVE,
            TripLoad.completed_at.is_(None),
            TripLoad.removed_at.is_(None),
        )
    )
    if other_active is not None:
        raise _conflict("LOAD_ACTIVE_ON_OTHER_TRIP", "Load already active on another trip")

    _require_trip_eligible_for_custody(trip)

    if load.custody_owner != CUSTODY_OWNER_UNKNOWN:
        if load.custody_owner == CUSTODY_OWNER_TERMINAL:
            raise _conflict(
                "INVALID_CUSTODY_STATE",
                "Cannot accept-custody while Load is in terminal custody; use take-custody",
            )
        raise _conflict(
            "INVALID_CUSTODY_STATE",
            f"Accept-custody requires custody_owner=unknown (got '{load.custody_owner}')",
        )

    occurred_at = body.occurred_at or datetime.now(timezone.utc)
    trailer_id = int(trip.trailer_id)
    ev = await _append_event(
        db,
        tenant_id=tenant_id,
        load_id=load_id,
        event_type=CUSTODY_EVENT_TRIP_ACCEPT,
        occurred_at=occurred_at,
        custody_owner_after=CUSTODY_OWNER_TRIP,
        placement_after=CUSTODY_PLACEMENT_ON_TRAILER,
        trip_id=trip_id,
        terminal_id=None,
        trailer_id=trailer_id,
        actor_user_id=actor_user_id,
        notes=body.notes,
        idempotency_key=body.idempotency_key,
    )
    _apply_snapshot(
        load,
        owner=CUSTODY_OWNER_TRIP,
        trip_id=trip_id,
        terminal_id=None,
        placement=CUSTODY_PLACEMENT_ON_TRAILER,
        trailer_id=trailer_id,
        since=occurred_at,
        event_id=int(ev.id),
    )
    await db.flush()

    tl = await _activate_trip_load_membership_locked(
        db, tenant_id, trip, load, require_trailer=True
    )
    await db.refresh(load)
    return _transition_response(load=load, trip=trip, tl=tl, event=ev, replayed=False)


# ---------------------------------------------------------------------------
# yard-handoff
# ---------------------------------------------------------------------------


async def yard_handoff_load_custody(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    load_id: int,
    body: YardHandoffBody,
    *,
    actor_user_id: int | None = None,
) -> CustodyTransitionResponse:
    if body.placement not in (CUSTODY_PLACEMENT_ON_TRAILER, CUSTODY_PLACEMENT_STAGED):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "detail": "placement must be on_trailer or staged",
                "code": "INVALID_PLACEMENT",
            },
        )

    trip = await _lock_trip_for_mutation(db, tenant_id, trip_id)
    load = await _lock_load_for_membership(db, tenant_id, load_id)
    _require_trip_not_terminal(trip)

    tl = await _get_trip_load(db, tenant_id, trip_id, load_id)
    if tl is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"detail": "No trip_load membership for this load", "code": "TRIP_LOAD_NOT_FOUND"},
        )

    # State-based replay
    if (
        _is_completed_membership(tl)
        and load.custody_owner == CUSTODY_OWNER_TERMINAL
        and load.custody_terminal_id == body.terminal_id
        and load.custody_placement == body.placement
    ):
        last = await _get_event_by_id(db, tenant_id, load.last_custody_event_id)
        if (
            last is not None
            and last.event_type == CUSTODY_EVENT_YARD_HANDOFF
            and last.trip_id == trip_id
            and last.terminal_id == body.terminal_id
            and last.placement_after == body.placement
        ):
            if _yard_handoff_semantic_match(body, last):
                if body.idempotency_key and last.idempotency_key and last.idempotency_key != body.idempotency_key:
                    existing = await _find_event_by_idempotency(
                        db, tenant_id, load_id, body.idempotency_key
                    )
                    if existing is not None and int(existing.id) != int(last.id):
                        raise _conflict(
                            "IDEMPOTENCY_KEY_CONFLICT",
                            "idempotency_key already used for a different custody event on this Load",
                        )
                return _transition_response(load=load, trip=trip, tl=tl, event=last, replayed=True)
            # Same terminal/placement but trailer (or other semantic) mismatch:
            # same key must conflict, not silently succeed.
            if body.idempotency_key:
                if last.idempotency_key == body.idempotency_key:
                    raise _conflict(
                        "IDEMPOTENCY_KEY_CONFLICT",
                        "idempotency_key already used for a different yard-handoff request on this Load",
                    )
                existing = await _find_event_by_idempotency(
                    db, tenant_id, load_id, body.idempotency_key
                )
                if existing is not None:
                    raise _conflict(
                        "IDEMPOTENCY_KEY_CONFLICT",
                        "idempotency_key already used for a different custody event on this Load",
                    )

    if body.idempotency_key:
        existing = await _find_event_by_idempotency(db, tenant_id, load_id, body.idempotency_key)
        if existing is not None:
            if (
                existing.event_type == CUSTODY_EVENT_YARD_HANDOFF
                and existing.trip_id == trip_id
                and _is_completed_membership(tl)
                and load.custody_owner == CUSTODY_OWNER_TERMINAL
                and load.custody_terminal_id == existing.terminal_id
                and _yard_handoff_semantic_match(body, existing)
            ):
                return _transition_response(load=load, trip=trip, tl=tl, event=existing, replayed=True)
            raise _conflict(
                "IDEMPOTENCY_KEY_CONFLICT",
                "idempotency_key already used for a different custody event on this Load",
            )

    _raise_if_membership_removed(tl)
    if not _is_open_active(tl):
        raise _conflict("MEMBERSHIP_NOT_ACTIVE", "Membership is not active")

    if load.custody_owner != CUSTODY_OWNER_TRIP or load.custody_trip_id != trip_id:
        raise _conflict(
            "CUSTODY_SNAPSHOT_MISMATCH",
            "Load custody snapshot must be trip custody on this Trip for yard-handoff",
        )
    if load.active_trip_id != trip_id:
        raise _conflict(
            "CUSTODY_SNAPSHOT_MISMATCH",
            "loads.active_trip_id must equal this Trip for yard-handoff",
        )

    terminal = await db.scalar(
        select(Terminal).where(Terminal.tenant_id == tenant_id, Terminal.id == body.terminal_id)
    )
    if terminal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"detail": "Terminal not found", "code": "TERMINAL_NOT_FOUND"},
        )
    if not terminal.is_active:
        raise _conflict("TERMINAL_INACTIVE", "Terminal is inactive")

    retained_trailer: int | None = None
    if body.placement == CUSTODY_PLACEMENT_ON_TRAILER:
        current_trailer = load.custody_trailer_id
        trip_trailer = trip.trailer_id
        if current_trailer is None:
            raise _conflict(
                "TRAILER_MISMATCH",
                "on_trailer handoff requires current custody_trailer_id",
            )
        if trip_trailer is None or int(current_trailer) != int(trip_trailer):
            raise _conflict(
                "TRAILER_MISMATCH",
                "on_trailer handoff requires custody trailer to match inbound Trip.trailer_id",
            )
        if body.trailer_id is not None and int(body.trailer_id) != int(current_trailer):
            raise _conflict(
                "TRAILER_MISMATCH",
                "Requested trailer_id does not match current custody trailer",
            )
        retained_trailer = int(current_trailer)
    else:
        # staged clears trailer; body trailer_id if provided must not invent a transfer
        if body.trailer_id is not None:
            raise _conflict(
                "TRAILER_MISMATCH",
                "staged handoff clears trailer; do not supply trailer_id",
            )
        retained_trailer = None

    occurred_at = body.occurred_at or datetime.now(timezone.utc)
    ev = await _append_event(
        db,
        tenant_id=tenant_id,
        load_id=load_id,
        event_type=CUSTODY_EVENT_YARD_HANDOFF,
        occurred_at=occurred_at,
        custody_owner_after=CUSTODY_OWNER_TERMINAL,
        placement_after=body.placement,
        trip_id=trip_id,
        terminal_id=int(terminal.id),
        trailer_id=retained_trailer,
        actor_user_id=actor_user_id,
        notes=body.notes,
        idempotency_key=body.idempotency_key,
    )
    _apply_snapshot(
        load,
        owner=CUSTODY_OWNER_TERMINAL,
        trip_id=None,
        terminal_id=int(terminal.id),
        placement=body.placement,
        trailer_id=retained_trailer,
        since=occurred_at,
        event_id=int(ev.id),
    )
    await db.flush()

    tl = await _complete_trip_load_membership_locked(db, tenant_id, trip, load)
    await db.refresh(load)
    return _transition_response(load=load, trip=trip, tl=tl, event=ev, replayed=False)


def _final_delivery_replay_state_matches(load: Load, tl: TripLoad) -> bool:
    return (
        _is_completed_membership(tl)
        and load.custody_owner == CUSTODY_OWNER_DELIVERED
        and load.custody_trip_id is None
    )


def _assert_final_delivery_replay_idempotency_key(
    body_key: str | None,
    delivery_event: LoadCustodyEvent,
) -> None:
    """On replay, same supplied key as stored event; different supplied key → 409."""
    if not body_key:
        return
    stored = delivery_event.idempotency_key
    if stored and stored == body_key:
        return
    if stored and stored != body_key:
        raise _conflict(
            "IDEMPOTENCY_KEY_CONFLICT",
            "idempotency_key does not match the existing final delivery on this Load",
        )
    if not stored:
        raise _conflict(
            "IDEMPOTENCY_KEY_CONFLICT",
            "idempotency_key does not match the existing final delivery on this Load",
        )


async def _try_replay_final_delivery(
    db: AsyncSession,
    *,
    tenant_id: int,
    trip_id: int,
    load: Load,
    trip: Trip,
    tl: TripLoad,
    body: FinalDeliveryBody,
) -> CustodyTransitionResponse | None:
    """Idempotent replay only; safe when Trip is completed (does not mutate Trip)."""
    if body.idempotency_key:
        existing = await _find_event_by_idempotency(db, tenant_id, int(load.id), body.idempotency_key)
        if existing is not None:
            if (
                existing.event_type == CUSTODY_EVENT_FINAL_DELIVERY
                and existing.trip_id == trip_id
                and _final_delivery_replay_state_matches(load, tl)
            ):
                last = await _get_event_by_id(db, tenant_id, load.last_custody_event_id)
                if last is not None and int(last.id) == int(existing.id):
                    return _transition_response(
                        load=load, trip=trip, tl=tl, event=existing, replayed=True
                    )
            raise _conflict(
                "IDEMPOTENCY_KEY_CONFLICT",
                "idempotency_key already used for a different custody event on this Load",
            )

    if not _final_delivery_replay_state_matches(load, tl):
        return None

    last = await _get_event_by_id(db, tenant_id, load.last_custody_event_id)
    if (
        last is None
        or last.event_type != CUSTODY_EVENT_FINAL_DELIVERY
        or last.trip_id != trip_id
    ):
        return None

    _assert_final_delivery_replay_idempotency_key(body.idempotency_key, last)
    return _transition_response(load=load, trip=trip, tl=tl, event=last, replayed=True)


async def final_delivery_load_custody(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    load_id: int,
    body: FinalDeliveryBody | None = None,
    *,
    actor_user_id: int | None = None,
) -> CustodyTransitionResponse:
    """Consignee delivery: trip custody → delivered + active→completed membership on this Trip."""
    body = body or FinalDeliveryBody()
    trip = await _lock_trip_for_mutation(db, tenant_id, trip_id)
    load = await _lock_load_for_membership(db, tenant_id, load_id)

    tl = await _get_trip_load(db, tenant_id, trip_id, load_id)
    if tl is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"detail": "No trip_load membership for this load", "code": "TRIP_LOAD_NOT_FOUND"},
        )

    replayed = await _try_replay_final_delivery(
        db,
        tenant_id=tenant_id,
        trip_id=trip_id,
        load=load,
        trip=trip,
        tl=tl,
        body=body,
    )
    if replayed is not None:
        return replayed

    if trip.status == TRIP_CONTAINER_STATUS_CANCELLED:
        raise _conflict("TRIP_CANCELLED", "Trip is cancelled")
    _raise_if_trip_already_completed(trip)
    if trip.status != TRIP_CONTAINER_STATUS_IN_PROGRESS:
        raise _conflict(
            "INVALID_TRIP_STATUS_FOR_FINAL_DELIVERY",
            f"Trip status '{trip.status}' cannot record final delivery",
        )

    _raise_if_membership_removed(tl)
    if not _is_open_active(tl):
        if _is_completed_membership(tl):
            raise _conflict(
                "MEMBERSHIP_ALREADY_COMPLETED",
                "Membership is already completed",
            )
        raise _conflict("MEMBERSHIP_NOT_ACTIVE", "Membership is not active")

    if load.custody_owner != CUSTODY_OWNER_TRIP or load.custody_trip_id != trip_id:
        raise _conflict(
            "CUSTODY_SNAPSHOT_MISMATCH",
            "Load custody must be held by this Trip for final delivery",
        )
    if load.active_trip_id != trip_id:
        raise _conflict(
            "CUSTODY_SNAPSHOT_MISMATCH",
            "loads.active_trip_id must equal this Trip for final delivery",
        )

    occurred_at = body.occurred_at or datetime.now(timezone.utc)
    ev = await _append_event(
        db,
        tenant_id=tenant_id,
        load_id=load_id,
        event_type=CUSTODY_EVENT_FINAL_DELIVERY,
        occurred_at=occurred_at,
        custody_owner_after=CUSTODY_OWNER_DELIVERED,
        placement_after=CUSTODY_PLACEMENT_UNKNOWN,
        trip_id=trip_id,
        terminal_id=None,
        trailer_id=None,
        actor_user_id=actor_user_id,
        notes=body.notes,
        idempotency_key=body.idempotency_key,
    )
    _apply_snapshot(
        load,
        owner=CUSTODY_OWNER_DELIVERED,
        trip_id=None,
        terminal_id=None,
        placement=CUSTODY_PLACEMENT_UNKNOWN,
        trailer_id=None,
        since=occurred_at,
        event_id=int(ev.id),
    )
    await db.flush()

    tl = await _complete_trip_load_membership_locked(db, tenant_id, trip, load)
    await db.refresh(load)
    return _transition_response(load=load, trip=trip, tl=tl, event=ev, replayed=False)


# ---------------------------------------------------------------------------
# take-custody
# ---------------------------------------------------------------------------


async def take_load_custody(
    db: AsyncSession,
    tenant_id: int,
    trip_id: int,
    load_id: int,
    body: TakeCustodyBody | None = None,
    *,
    actor_user_id: int | None = None,
) -> CustodyTransitionResponse:
    body = body or TakeCustodyBody()
    trip = await _lock_trip_for_mutation(db, tenant_id, trip_id)
    load = await _lock_load_for_membership(db, tenant_id, load_id)
    _require_trip_not_terminal(trip)

    tl = await _get_trip_load(db, tenant_id, trip_id, load_id)
    if tl is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"detail": "No trip_load membership for this load", "code": "TRIP_LOAD_NOT_FOUND"},
        )

    # State-based replay
    if (
        _is_open_active(tl)
        and load.custody_owner == CUSTODY_OWNER_TRIP
        and load.custody_trip_id == trip_id
    ):
        last = await _get_event_by_id(db, tenant_id, load.last_custody_event_id)
        if last is not None and last.event_type == CUSTODY_EVENT_TRIP_TAKEOVER and last.trip_id == trip_id:
            if body.idempotency_key and last.idempotency_key and last.idempotency_key != body.idempotency_key:
                existing = await _find_event_by_idempotency(db, tenant_id, load_id, body.idempotency_key)
                if existing is not None and int(existing.id) != int(last.id):
                    raise _conflict(
                        "IDEMPOTENCY_KEY_CONFLICT",
                        "idempotency_key already used for a different custody event on this Load",
                    )
            return _transition_response(load=load, trip=trip, tl=tl, event=last, replayed=True)

    if body.idempotency_key:
        existing = await _find_event_by_idempotency(db, tenant_id, load_id, body.idempotency_key)
        if existing is not None:
            if (
                existing.event_type == CUSTODY_EVENT_TRIP_TAKEOVER
                and existing.trip_id == trip_id
                and _is_open_active(tl)
                and load.custody_owner == CUSTODY_OWNER_TRIP
                and load.custody_trip_id == trip_id
            ):
                return _transition_response(load=load, trip=trip, tl=tl, event=existing, replayed=True)
            raise _conflict(
                "IDEMPOTENCY_KEY_CONFLICT",
                "idempotency_key already used for a different custody event on this Load",
            )

    _raise_if_membership_removed(tl)
    _raise_if_membership_completed(tl)
    if not _is_open_planned(tl):
        raise _conflict("MEMBERSHIP_NOT_PLANNED", "Membership is not planned")

    other_active = await db.scalar(
        select(TripLoad).where(
            TripLoad.tenant_id == tenant_id,
            TripLoad.load_id == load_id,
            TripLoad.status_within_trip == TRIP_LOAD_STATUS_WITHIN_ACTIVE,
            TripLoad.completed_at.is_(None),
            TripLoad.removed_at.is_(None),
        )
    )
    if other_active is not None:
        raise _conflict("LOAD_ACTIVE_ON_OTHER_TRIP", "Load already active on another trip")

    if load.custody_owner != CUSTODY_OWNER_TERMINAL or load.custody_terminal_id is None:
        raise _conflict(
            "INVALID_CUSTODY_STATE",
            "Take-custody requires terminal custody with custody_terminal_id set",
        )

    _require_trip_eligible_for_custody(trip)
    outbound_trailer = int(trip.trailer_id)

    if load.custody_placement == CUSTODY_PLACEMENT_ON_TRAILER:
        if load.custody_trailer_id is None:
            raise _conflict(
                "TRAILER_MISMATCH",
                "Terminal on_trailer custody missing custody_trailer_id",
            )
        if int(load.custody_trailer_id) != outbound_trailer:
            raise _conflict(
                "TRAILER_MISMATCH",
                "Outbound Trip trailer differs from terminal on_trailer custody; "
                "explicit trailer_transfer is not implemented yet",
            )
    elif load.custody_placement == CUSTODY_PLACEMENT_STAGED:
        pass  # pickup onto Trip B trailer allowed
    else:
        raise _conflict(
            "INVALID_CUSTODY_STATE",
            f"Unsupported terminal placement '{load.custody_placement}' for take-custody",
        )

    occurred_at = body.occurred_at or datetime.now(timezone.utc)
    ev = await _append_event(
        db,
        tenant_id=tenant_id,
        load_id=load_id,
        event_type=CUSTODY_EVENT_TRIP_TAKEOVER,
        occurred_at=occurred_at,
        custody_owner_after=CUSTODY_OWNER_TRIP,
        placement_after=CUSTODY_PLACEMENT_ON_TRAILER,
        trip_id=trip_id,
        terminal_id=None,
        trailer_id=outbound_trailer,
        actor_user_id=actor_user_id,
        notes=body.notes,
        idempotency_key=body.idempotency_key,
    )
    _apply_snapshot(
        load,
        owner=CUSTODY_OWNER_TRIP,
        trip_id=trip_id,
        terminal_id=None,
        placement=CUSTODY_PLACEMENT_ON_TRAILER,
        trailer_id=outbound_trailer,
        since=occurred_at,
        event_id=int(ev.id),
    )
    await db.flush()

    tl = await _activate_trip_load_membership_locked(
        db, tenant_id, trip, load, require_trailer=True
    )
    await db.refresh(load)
    return _transition_response(load=load, trip=trip, tl=tl, event=ev, replayed=False)


# ---------------------------------------------------------------------------
# custody correction (F-03 V1)
# ---------------------------------------------------------------------------


def _correction_response(
    *,
    load: Load,
    original: LoadCustodyEvent,
    correction: LoadCustodyEvent,
    reconciliation_status: str,
    replayed: bool,
) -> CustodyCorrectionResponse:
    return CustodyCorrectionResponse(
        load_id=int(load.id),
        reconciliation_status=reconciliation_status,
        snapshot=_snapshot_from_load(load),
        original_event=LoadCustodyEventResponse.model_validate(original),
        correction_event=LoadCustodyEventResponse.model_validate(correction),
        replayed=replayed,
    )


def _merge_correction_fields(
    target: LoadCustodyEvent,
    body: CorrectCustodyEventBody,
    events: list[LoadCustodyEvent],
    *,
    exclude_correction_id: int | None = None,
) -> dict:
    latest = custody_reads.latest_applied_correction_for_target(
        events,
        int(target.id),
        exclude_correction_id=exclude_correction_id,
    )
    baseline = custody_reads.effective_correction_baseline(target, latest)
    return custody_reads.merge_correction_amendments(baseline, body)


def _amended_event_for_compare(target: LoadCustodyEvent, merged: dict) -> LoadCustodyEvent:
    """In-memory view of target after merged amendments (not persisted)."""
    return LoadCustodyEvent(
        tenant_id=target.tenant_id,
        load_id=target.load_id,
        event_type=target.event_type,
        occurred_at=merged["occurred_at"],
        recorded_at=target.recorded_at,
        custody_owner_after=str(merged["custody_owner_after"]),
        placement_after=str(merged["placement_after"]),
        trip_id=merged["trip_id"],
        terminal_id=merged["terminal_id"],
        trailer_id=merged["trailer_id"],
        actor_user_id=target.actor_user_id,
        source=target.source,
        notes=merged["notes"],
    )


async def _validate_correction_references(
    db: AsyncSession,
    tenant_id: int,
    merged: dict,
) -> None:
    custody_reads.validate_custody_event_coherence(
        custody_owner_after=str(merged["custody_owner_after"]),
        placement_after=str(merged["placement_after"]),
        trip_id=merged["trip_id"],
        terminal_id=merged["terminal_id"],
        trailer_id=merged["trailer_id"],
    )
    if merged["terminal_id"] is not None:
        terminal = await db.scalar(
            select(Terminal).where(
                Terminal.tenant_id == tenant_id,
                Terminal.id == int(merged["terminal_id"]),
            )
        )
        if terminal is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"detail": "Terminal not found", "code": "TERMINAL_NOT_FOUND"},
            )
    if merged["trip_id"] is not None:
        trip = await db.scalar(
            select(Trip.id).where(
                Trip.tenant_id == tenant_id,
                Trip.id == int(merged["trip_id"]),
            )
        )
        if trip is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"detail": "Trip not found", "code": "TRIP_NOT_FOUND"},
            )
    if merged["trailer_id"] is not None:
        trailer = await db.scalar(
            select(Trailer.id).where(
                Trailer.tenant_id == tenant_id,
                Trailer.id == int(merged["trailer_id"]),
            )
        )
        if trailer is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"detail": "Trailer not found", "code": "TRAILER_NOT_FOUND"},
            )


async def correct_load_custody_event(
    db: AsyncSession,
    tenant_id: int,
    load_id: int,
    event_id: int,
    body: CorrectCustodyEventBody,
    *,
    actor_user_id: int | None = None,
) -> CustodyCorrectionResponse:
    """Append a linked correction. Does not mutate Trip, TripLoad, or original events."""
    load = await _lock_load_for_membership(db, tenant_id, load_id)
    target = await db.scalar(
        select(LoadCustodyEvent)
        .where(
            LoadCustodyEvent.tenant_id == tenant_id,
            LoadCustodyEvent.load_id == load_id,
            LoadCustodyEvent.id == event_id,
        )
        .with_for_update()
    )
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"detail": "Custody event not found", "code": "CUSTODY_EVENT_NOT_FOUND"},
        )
    if target.event_type == CUSTODY_EVENT_CORRECTION:
        raise _conflict(
            "CORRECTION_TARGET_INVALID",
            "Cannot correct a correction event; correct the original operational event",
        )

    all_events = await custody_reads.fetch_load_custody_events_ordered(db, tenant_id, load_id)

    if body.idempotency_key:
        existing = await _find_event_by_idempotency(db, tenant_id, load_id, body.idempotency_key)
        if existing is not None:
            if (
                existing.event_type == CUSTODY_EVENT_CORRECTION
                and existing.corrects_event_id == int(target.id)
            ):
                replay_merged = _merge_correction_fields(
                    target,
                    body,
                    all_events,
                    exclude_correction_id=int(existing.id),
                )
                if not custody_reads.correction_matches_request(
                    existing, replay_merged, reason=body.reason
                ):
                    raise _conflict(
                        "IDEMPOTENCY_KEY_CONFLICT",
                        "idempotency_key already used for a different correction on this Load",
                    )
                status_val = existing.reconciliation_status or CUSTODY_RECONCILIATION_REVIEW_REQUIRED
                return _correction_response(
                    load=load,
                    original=target,
                    correction=existing,
                    reconciliation_status=status_val,
                    replayed=True,
                )
            raise _conflict(
                "IDEMPOTENCY_KEY_CONFLICT",
                "idempotency_key already used for a different custody event on this Load",
            )

    merged = _merge_correction_fields(target, body, all_events)
    await _validate_correction_references(db, tenant_id, merged)

    baseline = custody_reads.effective_correction_baseline(
        target,
        custody_reads.latest_applied_correction_for_target(all_events, int(target.id)),
    )
    before_amend = _amended_event_for_compare(target, baseline)
    amended = _amended_event_for_compare(target, merged)

    semantic_changed = (
        custody_reads.custody_event_semantic_tuple(before_amend)
        != custody_reads.custody_event_semantic_tuple(amended)
    )
    later_chain = custody_reads.has_later_chain_event(all_events, target)
    reconciliation_status = CUSTODY_RECONCILIATION_APPLIED
    if later_chain and semantic_changed:
        reconciliation_status = CUSTODY_RECONCILIATION_REVIEW_REQUIRED

    now = datetime.now(timezone.utc)
    correction = LoadCustodyEvent(
        tenant_id=tenant_id,
        load_id=load_id,
        event_type=CUSTODY_EVENT_CORRECTION,
        occurred_at=merged["occurred_at"],
        recorded_at=now,
        custody_owner_after=str(merged["custody_owner_after"]),
        placement_after=str(merged["placement_after"]),
        trip_id=merged["trip_id"],
        terminal_id=merged["terminal_id"],
        trailer_id=merged["trailer_id"],
        actor_user_id=actor_user_id,
        source=CUSTODY_SOURCE_CORRECTION,
        notes=merged["notes"],
        idempotency_key=body.idempotency_key,
        corrects_event_id=int(target.id),
        correction_reason=body.reason.strip(),
        reconciliation_status=reconciliation_status,
    )
    db.add(correction)
    try:
        await db.flush()
    except IntegrityError as exc:
        raise _conflict(
            "IDEMPOTENCY_KEY_CONFLICT",
            "idempotency_key already used for a different custody event on this Load",
        ) from exc

    if reconciliation_status == CUSTODY_RECONCILIATION_APPLIED:
        all_events = await custody_reads.fetch_load_custody_events_ordered(db, tenant_id, load_id)
        derived = custody_reads.derive_custody_snapshot_from_events(all_events)
        custody_reads.apply_derived_snapshot_to_load(load, derived)
        await db.flush()
        await db.refresh(load)

    return _correction_response(
        load=load,
        original=target,
        correction=correction,
        reconciliation_status=reconciliation_status,
        replayed=False,
    )
