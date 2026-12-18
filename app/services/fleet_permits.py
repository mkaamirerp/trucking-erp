"""Fleet Permits & Compliance (owner 2026-12-18): expiry date + file per document type, per truck/trailer.

Starting types are rows created on first read (idempotent); "+ Add document" adds a custom type. The file of a permit is a
fleet_documents row with doc_type ``permit_<id>``, so Download / Email / Replace are the same routes as the other fleet files.
"""

from __future__ import annotations

from datetime import date

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.fleet_document import FleetDocument
from app.models.fleet_permit import FleetPermit
from app.services.audit_events import write_audit_event

STARTING_TYPES: dict[str, tuple[str, ...]] = {
    "truck": ("Plate sticker", "Annual safety (CVIP)", "Emissions", "NY HUT decal", "IFTA decal", "IRP cab card"),
    # Trailers: only what applies to an unpowered unit. Emissions, HUT, IFTA and the IRP cab card belong to the power unit.
    "trailer": ("Plate sticker", "Annual safety (CVIP)"),
}


def _row(p: FleetPermit, kind: str, with_file: set[str]) -> dict:
    return {"id": p.id, "has_file": f"permit_{p.id}" in with_file, "permit_type": p.permit_type, "expiry_date": p.expiry_date.isoformat() if p.expiry_date else None,
            "starting": p.permit_type in STARTING_TYPES[kind]}


async def _rows(db: AsyncSession, tenant_id: int, kind: str, unit_id: int) -> list[FleetPermit]:
    return list((await db.execute(select(FleetPermit).where(
        FleetPermit.tenant_id == tenant_id, FleetPermit.entity_type == kind, FleetPermit.entity_id == unit_id
    ).order_by(FleetPermit.id))).scalars())


async def list_permits(db: AsyncSession, tenant_id: int, kind: str, unit_id: int) -> list[dict]:
    """The unit's permits; any missing starting type is created first (empty date), so every row has an id."""
    rows = await _rows(db, tenant_id, kind, unit_id)
    have = {r.permit_type.lower() for r in rows}
    missing = [t for t in STARTING_TYPES[kind] if t.lower() not in have]
    if missing:
        for t in missing:
            db.add(FleetPermit(tenant_id=tenant_id, entity_type=kind, entity_id=unit_id, permit_type=t))
        await db.commit()
        rows = await _rows(db, tenant_id, kind, unit_id)
    order = {t: i for i, t in enumerate(STARTING_TYPES[kind])}
    rows.sort(key=lambda r: (order.get(r.permit_type, 999), r.id))
    with_file = set((await db.execute(select(FleetDocument.doc_type).where(
        FleetDocument.tenant_id == tenant_id, FleetDocument.entity_type == kind, FleetDocument.entity_id == unit_id,
        FleetDocument.doc_type.like("permit\\_%", escape="\\"), FleetDocument.storage_key.is_not(None)).distinct())).scalars())
    return [_row(r, kind, with_file) for r in rows]


async def save_permits(db: AsyncSession, tenant_id: int, kind: str, unit_id: int, items: list[tuple[str, date | None]],
                       unit_label: str | None, actor: tuple[int | None, str | None] | None) -> list[dict]:
    """Upsert by type (case-insensitive). One audit row for the call when anything changed."""
    rows = {r.permit_type.lower(): r for r in await _rows(db, tenant_id, kind, unit_id)}
    changed: dict[str, dict] = {}
    seen: set[str] = set()
    for raw_type, expiry in items:
        name = " ".join((raw_type or "").split())
        if not name or len(name) > 100:
            raise HTTPException(status_code=422, detail="Document type is required (up to 100 characters).")
        key = name.lower()
        if key in seen:
            raise HTTPException(status_code=422, detail=f"{name} is listed twice.")
        seen.add(key)
        row = rows.get(key)
        if row is None:
            row = FleetPermit(tenant_id=tenant_id, entity_type=kind, entity_id=unit_id, permit_type=name, expiry_date=expiry)
            db.add(row)
            rows[key] = row
            changed[name] = {"before": None, "after": expiry.isoformat() if expiry else "added"}
        elif row.expiry_date != expiry:
            changed[row.permit_type] = {"before": row.expiry_date.isoformat() if row.expiry_date else None,
                                        "after": expiry.isoformat() if expiry else None}
            row.expiry_date = expiry
    if changed:
        user_id, label = actor if actor else (None, None)
        await write_audit_event(db, tenant_id=tenant_id, module="fleet", entity_type=kind, entity_id=unit_id, action="permit_updated",
                                source="ui", entity_label=unit_label, actor_user_id=user_id, actor_label=label,
                                changed_fields={f"permit: {k}": v for k, v in changed.items()}, best_effort=False)
    await db.commit()
    return await list_permits(db, tenant_id, kind, unit_id)


async def permit_of_doc_type(db: AsyncSession, tenant_id: int, kind: str, unit_id: int, doc_type: str) -> FleetPermit | None:
    """The permit a ``permit_<id>`` file type points at (must belong to this unit), else None."""
    if not doc_type.startswith("permit_") or not doc_type[7:].isdigit():
        return None
    p = await db.get(FleetPermit, int(doc_type[7:]))
    if p is None or (p.tenant_id, p.entity_type, p.entity_id) != (tenant_id, kind, unit_id):
        return None
    return p
