"""Fleet (owner 2026-12-16): duplicate warning, status change with a reason (audited), registration/insurance files, email a file."""

from __future__ import annotations

import re

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant_audit_event import AuditEvent
from app.models.trailer import Trailer
from app.models.truck import Truck
from app.services.audit_events import write_audit_event

MODELS = {"truck": Truck, "trailer": Trailer}
FILE_TYPES = ("registration", "insurance")
_SKIP_AUDIT = {"tenant_id", "created_at", "updated_at"}


def unit_snapshot(unit) -> dict:
    """The unit's own columns as plain JSON values (for the audit trail)."""
    from fastapi.encoders import jsonable_encoder
    return jsonable_encoder({c.key: getattr(unit, c.key) for c in unit.__table__.columns if c.key not in _SKIP_AUDIT})


async def audit_unit(db: AsyncSession, tenant_id: int, kind: str, unit, *, action: str, before: dict | None, actor) -> None:
    """One audit row for a truck/trailer create or edit, written in the caller's transaction (before its commit).

    ``actor`` is (user_id, label) or None. An edit that changed nothing writes nothing.
    """
    after = unit_snapshot(unit)
    if action == "created":
        changed = {k: {"after": v} for k, v in after.items() if v is not None and k != "id"}
    else:
        changed = {k: {"before": (before or {}).get(k), "after": v} for k, v in after.items() if (before or {}).get(k) != v}
    if not changed:
        return
    user_id, label = actor if actor else (None, None)
    await write_audit_event(db, tenant_id=tenant_id, module="fleet", entity_type=kind, entity_id=unit.id, action=action,
                            source="ui", entity_label=unit.unit_number, actor_user_id=user_id, actor_label=label,
                            changed_fields=changed, best_effort=False)


def actor_of(user) -> tuple[int | None, str | None]:
    return (int(user.tenant_user.id) if user.tenant_user else None, getattr(user.tenant_user or user.user, "email", None))


def _plate_key(value: str | None) -> str:
    return re.sub(r"[^A-Z0-9]", "", (value or "").upper())


async def find_duplicates(db: AsyncSession, tenant_id: int, kind: str, *, vin: str | None, plate: str | None,
                          exclude_id: int | None = None) -> list[dict]:
    """Units of the same kind with the same VIN or the same plate (spaces and dashes ignored)."""
    model = MODELS[kind]
    vin_key, plate_key = (vin or "").strip().upper(), _plate_key(plate)
    conditions = []
    if vin_key:
        conditions.append(func.upper(model.vin) == vin_key)
    if plate_key:
        conditions.append(func.regexp_replace(func.upper(func.coalesce(model.plate_number, "")), "[^A-Z0-9]", "", "g") == plate_key)
    if not conditions:
        return []
    stmt = select(model).where(model.tenant_id == tenant_id, or_(*conditions)).order_by(model.id).limit(5)
    if exclude_id is not None:
        stmt = stmt.where(model.id != exclude_id)
    return [{
        "id": u.id, "unit_number": u.unit_number, "vin": u.vin, "year": u.year, "make": u.make, "model": u.model,
        "plate_number": u.plate_number, "plate_region": u.plate_region, "registered_owner_name": u.registered_owner_name,
        "plate_owner_name": u.plate_owner_name, "status": u.status,
        "vin_match": bool(vin_key) and (u.vin or "").upper() == vin_key,
        "plate_match": bool(plate_key) and _plate_key(u.plate_number) == plate_key,
    } for u in (await db.execute(stmt)).scalars().all()]


async def change_status(db: AsyncSession, tenant_id: int, kind: str, unit_id: int, *, new_status: str, reason: str,
                        actor_user_id: int | None, actor_label: str | None) -> dict:
    """The status and its audit row are written in one transaction; no reason, no change."""
    model = MODELS[kind]
    unit = await db.scalar(select(model).where(model.tenant_id == tenant_id, model.id == unit_id).with_for_update())
    if unit is None:
        raise HTTPException(status_code=404, detail=f"{kind.title()} not found")
    reason = (reason or "").strip()
    if len(reason) < 3:
        raise HTTPException(status_code=422, detail="Write a short reason for the change.")
    old = unit.status
    if old == new_status:
        raise HTTPException(status_code=409, detail="That is already the status.")
    unit.status = new_status
    await write_audit_event(db, tenant_id=tenant_id, module="fleet", entity_type=kind, entity_id=unit_id, action="status_changed",
                            source="ui", entity_label=unit.unit_number, actor_user_id=actor_user_id, actor_label=actor_label,
                            changed_fields={"status": {"before": old, "after": new_status}}, reason_note=reason, best_effort=False)
    await db.commit()
    return {"id": unit_id, "status": new_status}


async def status_history(db: AsyncSession, tenant_id: int, kind: str, unit_id: int) -> list[dict]:
    rows = (await db.execute(
        select(AuditEvent).where(AuditEvent.tenant_id == tenant_id, AuditEvent.module == "fleet", AuditEvent.entity_type == kind,
                                 AuditEvent.entity_id == str(unit_id), AuditEvent.action == "status_changed")
        .order_by(AuditEvent.event_at.desc(), AuditEvent.id.desc()).limit(50))).scalars().all()
    out = []
    for r in rows:
        change = (r.changed_fields or {}).get("status") or {}
        out.append({"from": change.get("before"), "to": change.get("after"), "reason": r.reason_note, "by": r.actor_label, "at": r.event_at})
    return out
