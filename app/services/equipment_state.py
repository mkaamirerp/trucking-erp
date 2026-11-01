"""EQ02 — tenant-scoped, explicitly confirmed physical equipment state.

No HTTP routes, migration, Trip/Load writes, or commit in this service.
The caller must enforce authenticated RBAC, supply the operator identity,
and commit or rollback the entire transaction. All state changes are audited
in that SAME tenant transaction (strict audit, never best effort).

A current driver–truck association is not a Trip assignment. A physical
trailer hook is not a custody/Load transition. Trip completion never calls
these commands. Caller-provided expected_version prevents stale edits.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.driver import Driver
from app.models.equipment_attachment import DriverEquipmentDefault, EquipmentCurrentAttachment
from app.models.terminal import Terminal
from app.models.trailer import Trailer
from app.models.truck import Truck
from app.services.audit_events import write_audit_event
from app.services.equipment_assignment_policy import (
    DriverTruckLink,
    EquipmentContext,
    TruckTrailerLink,
)


class EquipmentStateError(ValueError):
    """Invalid physical-state command; transaction should not be committed."""


class EquipmentStateConflict(EquipmentStateError):
    """Stale version, missing current link, or replacement without explicit release."""


class EquipmentStateNotFound(EquipmentStateError):
    """Asset is absent from the specified tenant (no cross-tenant disclosure)."""


PLACEMENT_CONFIDENCE_UNKNOWN = "unknown"
PLACEMENT_CONFIDENCE_AT_TERMINAL = "confirmed_at_terminal"


def _id(value: int, name: str) -> int:
    if type(value) is not int or value <= 0:
        raise EquipmentStateError(f"{name} must be a positive integer")
    return value


def _require_actor(actor_user_id: int | None, actor_label: str | None) -> None:
    # Tenant-auth actors have an integer user ID; platform-auth actor UUIDs
    # belong in the audited actor_label, supplied by the authenticated router.
    if actor_user_id is not None:
        _id(actor_user_id, "actor_user_id")
    elif not actor_label or not actor_label.startswith("platform:"):
        raise EquipmentStateError("Authenticated actor identity required")


async def _require_asset(
    db: AsyncSession, tenant_id: int, entity: type, asset_id: int
) -> None:
    found = await db.scalar(
        select(entity.id).where(entity.tenant_id == tenant_id, entity.id == asset_id)
    )
    if found is None:
        raise EquipmentStateNotFound("Equipment identity not found in tenant")


async def _lock_truck(db: AsyncSession, tenant_id: int, truck_id: int) -> None:
    # Serializes first-insert and update for this truck, even if no current row
    # exists yet. Distinct trucks racing for one trailer/driver are protected by
    # the EQ01 partial-unique indexes (IntegrityError -> caller rollback).
    found = await db.scalar(
        select(Truck.id)
        .where(Truck.tenant_id == tenant_id, Truck.id == truck_id)
        .with_for_update()
    )
    if found is None:
        raise EquipmentStateNotFound("Truck not found in tenant")


def _physical_snapshot(row: EquipmentCurrentAttachment | None, truck_id: int) -> dict:
    return {
        "truck_id": truck_id,
        "driver_id": row.driver_id if row else None,
        "trailer_id": row.trailer_id if row else None,
    }


def _placement_snapshot(trailer: Trailer) -> dict:
    confirmed_at = trailer.placement_confirmed_at
    return {
        "placement_confidence": trailer.placement_confidence,
        "placement_terminal_id": trailer.placement_terminal_id,
        "placement_confirmed_at": confirmed_at.isoformat() if confirmed_at else None,
        "placement_version": int(trailer.placement_version),
    }


async def _validate_terminal_in_tenant(
    db: AsyncSession, tenant_id: int, terminal_id: int
) -> None:
    terminal_id = _id(terminal_id, "terminal_id")
    found = await db.scalar(
        select(Terminal.id).where(
            Terminal.id == terminal_id,
            Terminal.tenant_id == tenant_id,
        )
    )
    if found is None:
        raise EquipmentStateNotFound("Terminal not found in tenant")


async def _lock_trailer_for_placement(
    db: AsyncSession, tenant_id: int, trailer_id: int
) -> Trailer:
    trailer_id = _id(trailer_id, "trailer_id")
    row = await db.scalar(
        select(Trailer)
        .where(Trailer.tenant_id == tenant_id, Trailer.id == trailer_id)
        .with_for_update()
    )
    if row is None:
        raise EquipmentStateNotFound("Trailer not found in tenant")
    return row


async def _lock_trailer_hook_attachment(
    db: AsyncSession, tenant_id: int, trailer_id: int
) -> EquipmentCurrentAttachment | None:
    """Serialize hook/drop/placement for one trailer (EQ01 partial unique on trailer)."""
    trailer_id = _id(trailer_id, "trailer_id")
    return await db.scalar(
        select(EquipmentCurrentAttachment)
        .where(
            EquipmentCurrentAttachment.tenant_id == tenant_id,
            EquipmentCurrentAttachment.trailer_id == trailer_id,
        )
        .with_for_update()
    )


async def lock_trailer_and_truck_identities_for_eq(
    db: AsyncSession, tenant_id: int, *, trailer_id: int, truck_id: int
) -> Trailer:
    """Public entry for HTTP confirm-current: same order as hook/yard-drop paths."""
    return await _lock_trailer_and_truck_identities(
        db, tenant_id, trailer_id=trailer_id, truck_id=truck_id
    )


async def _lock_trailer_and_truck_identities(
    db: AsyncSession, tenant_id: int, *, trailer_id: int, truck_id: int
) -> Trailer:
    """Lock trailer and truck identity rows in one global order (lower numeric id first)."""
    trailer_id = _id(trailer_id, "trailer_id")
    truck_id = _id(truck_id, "truck_id")
    if trailer_id <= truck_id:
        trailer = await _lock_trailer_for_placement(db, tenant_id, trailer_id)
        await _lock_trailer_hook_attachment(db, tenant_id, trailer_id)
        await _lock_truck(db, tenant_id, truck_id)
        return trailer
    await _lock_truck(db, tenant_id, truck_id)
    trailer = await _lock_trailer_for_placement(db, tenant_id, trailer_id)
    await _lock_trailer_hook_attachment(db, tenant_id, trailer_id)
    return trailer


async def _assert_trailer_unhooked_for_terminal_placement(
    db: AsyncSession, tenant_id: int, trailer_id: int
) -> None:
    hook_row = await _lock_trailer_hook_attachment(db, tenant_id, trailer_id)
    if hook_row is not None:
        raise EquipmentStateConflict(
            "Trailer is hooked; drop at terminal before confirming yard placement"
        )


async def _transition_trailer_placement(
    db: AsyncSession,
    *,
    tenant_id: int,
    trailer: Trailer,
    expected_placement_version: int,
    confidence: str,
    terminal_id: int | None,
    confirmed_at: datetime | None,
    action: str,
    actor_user_id: int | None,
    actor_label: str | None,
    request_id: str | None,
) -> None:
    if type(expected_placement_version) is not int or expected_placement_version < 0:
        raise EquipmentStateError("expected_placement_version must be a nonnegative integer")
    if confidence not in {PLACEMENT_CONFIDENCE_UNKNOWN, PLACEMENT_CONFIDENCE_AT_TERMINAL}:
        raise EquipmentStateError("Invalid placement confidence")
    if int(trailer.placement_version) != expected_placement_version:
        raise EquipmentStateConflict("Trailer placement version mismatch")
    if confidence == PLACEMENT_CONFIDENCE_AT_TERMINAL:
        if terminal_id is None or confirmed_at is None:
            raise EquipmentStateError(
                "Confirmed terminal placement requires terminal_id and timestamp"
            )
    elif terminal_id is not None or confirmed_at is not None:
        raise EquipmentStateError("Unknown placement cannot carry terminal fields")

    before = _placement_snapshot(trailer)
    after = {
        "placement_confidence": confidence,
        "placement_terminal_id": terminal_id,
        "placement_confirmed_at": confirmed_at.isoformat() if confirmed_at else None,
        "placement_version": expected_placement_version + 1,
    }
    if before == after:
        return

    trailer.placement_confidence = confidence
    trailer.placement_terminal_id = terminal_id
    trailer.placement_confirmed_at = confirmed_at
    trailer.placement_version = expected_placement_version + 1
    await db.flush()
    await _audit(
        db,
        tenant_id=tenant_id,
        entity_type="trailer",
        entity_id=int(trailer.id),
        action=action,
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        before=before,
        after=_placement_snapshot(trailer),
        request_id=request_id,
    )


async def confirm_trailer_terminal_placement(
    db: AsyncSession,
    *,
    tenant_id: int,
    trailer_id: int,
    terminal_id: int,
    expected_placement_version: int,
    actor_user_id: int | None,
    actor_label: str | None = None,
    request_id: str | None = None,
) -> Trailer:
    """Confirm empty-trailer yard placement without inferring from Load/Trip."""
    tenant_id = _id(tenant_id, "tenant_id")
    trailer_id = _id(trailer_id, "trailer_id")
    _require_actor(actor_user_id, actor_label)
    await _validate_terminal_in_tenant(db, tenant_id, terminal_id)
    trailer = await _lock_trailer_for_placement(db, tenant_id, trailer_id)
    await _assert_trailer_unhooked_for_terminal_placement(db, tenant_id, trailer_id)
    now = datetime.now(timezone.utc)
    await _transition_trailer_placement(
        db,
        tenant_id=tenant_id,
        trailer=trailer,
        expected_placement_version=expected_placement_version,
        confidence=PLACEMENT_CONFIDENCE_AT_TERMINAL,
        terminal_id=terminal_id,
        confirmed_at=now,
        action="trailer_placement_confirmed_at_terminal",
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=request_id,
    )
    return trailer


async def _audit(
    db: AsyncSession,
    *,
    tenant_id: int,
    entity_type: str,
    entity_id: int,
    action: str,
    actor_user_id: int | None,
    actor_label: str | None,
    before: dict,
    after: dict,
    request_id: str | None,
) -> None:
    await write_audit_event(
        db,
        tenant_id=tenant_id,
        module="fleet",
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        source="api",
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        request_id=request_id,
        snapshot_before=before,
        snapshot_after=after,
        best_effort=False,
    )


async def change_current_attachment(
    db: AsyncSession,
    *,
    tenant_id: int,
    truck_id: int,
    operation: Literal[
        "confirm_driver", "release_driver", "hook_trailer", "drop_trailer"
    ],
    expected_version: int,
    actor_user_id: int | None,
    actor_label: str | None = None,
    driver_id: int | None = None,
    trailer_id: int | None = None,
    terminal_id: int | None = None,
    expected_trailer_placement_version: int | None = None,
    request_id: str | None = None,
) -> EquipmentCurrentAttachment:
    """Apply ONE explicitly confirmed physical change.

    expected_version=0 means no row may exist yet. For an existing row,
    the version MUST match, including no-op replays. Replacing an existing
    driver or trailer requires the explicit release/drop first. The service
    does not auto-commit and never changes Trip, Load, or driver duty state.

    Unique-claim races across different trucks raise SQLAlchemy IntegrityError;
    the caller must rollback the transaction and show a conflict.
    """
    tenant_id = _id(tenant_id, "tenant_id")
    truck_id = _id(truck_id, "truck_id")
    _require_actor(actor_user_id, actor_label)
    if type(expected_version) is not int or expected_version < 0:
        raise EquipmentStateError("expected_version must be a nonnegative integer")
    if operation not in {"confirm_driver", "release_driver", "hook_trailer", "drop_trailer"}:
        raise EquipmentStateError("Unknown equipment operation")
    if operation == "confirm_driver":
        driver_id = _id(driver_id, "driver_id")
        if trailer_id is not None:
            raise EquipmentStateError("confirm_driver cannot also change trailer")
        await _require_asset(db, tenant_id, Driver, driver_id)
    elif operation == "hook_trailer":
        trailer_id = _id(trailer_id, "trailer_id")
        if driver_id is not None:
            raise EquipmentStateError("hook_trailer cannot also change driver")
        await _require_asset(db, tenant_id, Trailer, trailer_id)
    elif driver_id is not None or trailer_id is not None:
        raise EquipmentStateError("release/drop operations do not accept equipment IDs")
    if terminal_id is not None:
        if operation != "drop_trailer":
            raise EquipmentStateError("terminal_id is only valid for drop_trailer")
        await _validate_terminal_in_tenant(db, tenant_id, terminal_id)
        if expected_trailer_placement_version is None:
            raise EquipmentStateError(
                "expected_trailer_placement_version required when terminal_id is set"
            )
    elif expected_trailer_placement_version is not None:
        raise EquipmentStateError(
            "expected_trailer_placement_version applies only to terminal yard drops"
        )

    hook_trailer_id = trailer_id if operation == "hook_trailer" else None
    yard_drop_trailer_id: int | None = None
    if operation == "drop_trailer" and terminal_id is not None:
        yard_drop_trailer_id = await db.scalar(
            select(EquipmentCurrentAttachment.trailer_id).where(
                EquipmentCurrentAttachment.tenant_id == tenant_id,
                EquipmentCurrentAttachment.truck_id == truck_id,
            )
        )
        if yard_drop_trailer_id is None:
            raise EquipmentStateConflict("No trailer on truck to drop at terminal")
        yard_drop_trailer_id = int(yard_drop_trailer_id)
        await _lock_trailer_and_truck_identities(
            db,
            tenant_id,
            trailer_id=yard_drop_trailer_id,
            truck_id=truck_id,
        )
    elif hook_trailer_id is not None:
        await _lock_trailer_and_truck_identities(
            db,
            tenant_id,
            trailer_id=hook_trailer_id,
            truck_id=truck_id,
        )
    else:
        await _lock_truck(db, tenant_id, truck_id)

    row = await db.scalar(
        select(EquipmentCurrentAttachment)
        .where(
            EquipmentCurrentAttachment.tenant_id == tenant_id,
            EquipmentCurrentAttachment.truck_id == truck_id,
        )
        .with_for_update()
    )
    if row is None and expected_version != 0:
        raise EquipmentStateConflict("No confirmed row exists at expected_version")
    if row is not None and int(row.version) != expected_version:
        raise EquipmentStateConflict("Equipment state version mismatch")
    if row is None and operation in {"release_driver", "drop_trailer"}:
        raise EquipmentStateConflict("No confirmed association to release")

    before = _physical_snapshot(row, truck_id)
    existing_driver = row.driver_id if row else None
    existing_trailer = row.trailer_id if row else None
    if operation == "confirm_driver":
        if existing_driver is not None and existing_driver != driver_id:
            raise EquipmentStateConflict("Release existing driver before changing drivers")
        new_driver, new_trailer = driver_id, existing_trailer
    elif operation == "release_driver":
        new_driver, new_trailer = None, existing_trailer
    elif operation == "hook_trailer":
        if existing_trailer is not None and existing_trailer != trailer_id:
            raise EquipmentStateConflict("Drop existing trailer before changing trailers")
        new_driver, new_trailer = existing_driver, trailer_id
    else:
        new_driver, new_trailer = existing_driver, None

    dropped_trailer_id = existing_trailer if operation == "drop_trailer" else None
    # A no-op is not another physical event. The matching version is still
    # required; a stale request must never appear to succeed silently.
    if new_driver == existing_driver and new_trailer == existing_trailer:
        return row

    now = datetime.now(timezone.utc)
    if row is None:
        row = EquipmentCurrentAttachment(
            tenant_id=tenant_id,
            truck_id=truck_id,
            driver_id=new_driver,
            trailer_id=new_trailer,
            version=1,
            confirmed_at=now,
            updated_at=now,
        )
        db.add(row)
    else:
        row.driver_id = new_driver
        row.trailer_id = new_trailer
        row.version = expected_version + 1
        row.confirmed_at = now
        row.updated_at = now

    # Strict flush precedes audit. An audit failure rolls back the same
    # transaction via the existing audit writer; no commit is made here.
    await db.flush()
    await _audit(
        db,
        tenant_id=tenant_id,
        entity_type="equipment_current_attachment",
        entity_id=truck_id,
        action=f"equipment_{operation}",
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        before=before,
        after=_physical_snapshot(row, truck_id),
        request_id=request_id,
    )
    if operation == "hook_trailer" and trailer_id is not None:
        hooked_trailer = await _lock_trailer_for_placement(db, tenant_id, trailer_id)
        if (
            hooked_trailer.placement_confidence != PLACEMENT_CONFIDENCE_UNKNOWN
            or hooked_trailer.placement_terminal_id is not None
            or hooked_trailer.placement_confirmed_at is not None
        ):
            await _transition_trailer_placement(
                db,
                tenant_id=tenant_id,
                trailer=hooked_trailer,
                expected_placement_version=int(hooked_trailer.placement_version),
                confidence=PLACEMENT_CONFIDENCE_UNKNOWN,
                terminal_id=None,
                confirmed_at=None,
                action="trailer_placement_cleared_on_hook",
                actor_user_id=actor_user_id,
                actor_label=actor_label,
                request_id=request_id,
            )
    elif (
        operation == "drop_trailer"
        and dropped_trailer_id is not None
        and terminal_id is not None
        and expected_trailer_placement_version is not None
    ):
        dropped = await _lock_trailer_for_placement(db, tenant_id, dropped_trailer_id)
        if row is not None and row.trailer_id is not None:
            raise EquipmentStateConflict(
                "Trailer drop did not clear truck attachment before yard placement"
            )
        await _transition_trailer_placement(
            db,
            tenant_id=tenant_id,
            trailer=dropped,
            expected_placement_version=expected_trailer_placement_version,
            confidence=PLACEMENT_CONFIDENCE_AT_TERMINAL,
            terminal_id=terminal_id,
            confirmed_at=now,
            action="trailer_placement_confirmed_at_terminal",
            actor_user_id=actor_user_id,
            actor_label=actor_label,
            request_id=request_id,
        )
    return row


async def set_driver_equipment_default(
    db: AsyncSession,
    *,
    tenant_id: int,
    driver_id: int,
    default_truck_id: int | None,
    equipment_binding_mode: Literal["dedicated", "owner_bound", "shift_based", "pooled"],
    actor_user_id: int | None,
    expected_before: tuple[int | None, str] | None,
    actor_label: str | None = None,
    request_id: str | None = None,
) -> DriverEquipmentDefault:
    """Update an equipment preference, NOT current physical attachment.

    expected_before=None asserts that the row does not exist. Otherwise it
    must exactly match (truck_id, binding_mode), preventing lost updates.
    """
    tenant_id = _id(tenant_id, "tenant_id")
    driver_id = _id(driver_id, "driver_id")
    _require_actor(actor_user_id, actor_label)
    if default_truck_id is not None:
        default_truck_id = _id(default_truck_id, "default_truck_id")
    if equipment_binding_mode not in {"dedicated", "owner_bound", "shift_based", "pooled"}:
        raise EquipmentStateError("Unknown equipment binding mode")
    # Lock driver identity to serialize even simultaneous first inserts.
    driver = await db.scalar(
        select(Driver.id).where(Driver.tenant_id == tenant_id, Driver.id == driver_id).with_for_update()
    )
    if driver is None:
        raise EquipmentStateNotFound("Driver not found in tenant")
    if default_truck_id is not None:
        await _require_asset(db, tenant_id, Truck, default_truck_id)

    row = await db.scalar(
        select(DriverEquipmentDefault)
        .where(
            DriverEquipmentDefault.tenant_id == tenant_id,
            DriverEquipmentDefault.driver_id == driver_id,
        )
        .with_for_update()
    )
    if row is None and expected_before is not None:
        raise EquipmentStateConflict("Equipment default was removed or never existed")
    if row is not None and expected_before != (row.default_truck_id, row.equipment_binding_mode):
        raise EquipmentStateConflict("Equipment default changed since it was read")
    before = {
        "driver_id": driver_id,
        "default_truck_id": row.default_truck_id if row else None,
        "equipment_binding_mode": row.equipment_binding_mode if row else None,
    }
    after = {
        "driver_id": driver_id,
        "default_truck_id": default_truck_id,
        "equipment_binding_mode": equipment_binding_mode,
    }
    if before == after:
        return row

    now = datetime.now(timezone.utc)
    if row is None:
        row = DriverEquipmentDefault(
            tenant_id=tenant_id,
            driver_id=driver_id,
            default_truck_id=default_truck_id,
            equipment_binding_mode=equipment_binding_mode,
            created_at=now,
            updated_at=now,
        )
        db.add(row)
    else:
        row.default_truck_id = default_truck_id
        row.equipment_binding_mode = equipment_binding_mode
        row.updated_at = now
    await db.flush()
    await _audit(
        db,
        tenant_id=tenant_id,
        entity_type="driver_equipment_default",
        entity_id=driver_id,
        action="equipment_default_set",
        actor_user_id=actor_user_id,
        actor_label=actor_label,
        before=before,
        after=after,
        request_id=request_id,
    )
    return row


async def load_confirmed_equipment_context(
    db: AsyncSession, tenant_id: int
) -> EquipmentContext:
    """Read only EQ01-confirmed state; NEVER consult Trip, Load, owner, or duty."""
    tenant_id = _id(tenant_id, "tenant_id")
    currents = (
        await db.scalars(
            select(EquipmentCurrentAttachment).where(
                EquipmentCurrentAttachment.tenant_id == tenant_id
            )
        )
    ).all()
    defaults = (
        await db.scalars(
            select(DriverEquipmentDefault).where(
                DriverEquipmentDefault.tenant_id == tenant_id
            )
        )
    ).all()
    return EquipmentContext(
        current_driver_trucks=tuple(
            DriverTruckLink(int(row.driver_id), int(row.truck_id))
            for row in currents if row.driver_id is not None
        ),
        hooked_trailers=tuple(
            TruckTrailerLink(int(row.truck_id), int(row.trailer_id))
            for row in currents if row.trailer_id is not None
        ),
        default_driver_trucks=tuple(
            DriverTruckLink(int(row.driver_id), int(row.default_truck_id))
            for row in defaults if row.default_truck_id is not None
        ),
    )
