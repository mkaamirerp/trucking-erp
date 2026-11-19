"""Tenant-private extraction field learning: record/list events; platform pattern safety checks."""

from __future__ import annotations

import logging
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.extraction_field_learning import (
    ExtractionFieldLearningEvent,
)

log = logging.getLogger(__name__)


def _to_jsonable(v: Any) -> Any:
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    if isinstance(v, dict):
        return {str(a): _to_jsonable(b) for a, b in list(v.items())[:80]}
    if isinstance(v, (list, tuple)):
        return [_to_jsonable(x) for x in v[:50]]
    return str(v)[:2000]


async def record_extraction_field_learning_operator_event(
    db: AsyncSession,
    *,
    tenant_id: int,
    origin_type: str,
    origin_id: int,
    platform_user_id: str,
    field_path: str,
    final_value_json: Any,
    proposed_value_json: Any | None = None,
    previous_value_json: Any | None = None,
    source_text: str | None = None,
    source_page: int | None = None,
    source_label: str | None = None,
    source_section: str | None = None,
    correction_type: str = "operator_override",
    response_contract: str | None = None,
    parser_version: str | None = None,
) -> ExtractionFieldLearningEvent:
    ev = ExtractionFieldLearningEvent(
        tenant_id=tenant_id,
        origin_type=origin_type[:32],
        origin_id=origin_id,
        field_path=field_path[:512],
        event_kind="operator_override",
        proposed_value_json=_to_jsonable(proposed_value_json) if proposed_value_json is not None else None,
        final_value_json=_to_jsonable(final_value_json),
        previous_value_json=_to_jsonable(previous_value_json) if previous_value_json is not None else None,
        source_label=source_label[:256] if source_label else None,
        source_section=source_section[:256] if source_section else None,
        source_text=source_text,
        source_page=source_page,
        response_contract=response_contract[:64] if response_contract else None,
        parser_version=parser_version[:128] if parser_version else None,
        correction_type=correction_type[:32],
        event_meta=None,
        actor_user_id=platform_user_id,
    )
    db.add(ev)
    await db.flush()
    return ev


def _dedupe_latest_per_field_path(rows: list[ExtractionFieldLearningEvent]) -> list[ExtractionFieldLearningEvent]:
    """Rows must be ordered by id desc; keep the first (newest) row per field_path."""
    seen: set[str] = set()
    out: list[ExtractionFieldLearningEvent] = []
    for ev in rows:
        if ev.field_path in seen:
            continue
        seen.add(ev.field_path)
        out.append(ev)
    return out


async def list_extraction_field_learning_by_origin(
    db: AsyncSession,
    *,
    tenant_id: int,
    origin_type: str,
    origin_id: int,
    limit: int = 200,
    response_contract: str | None = None,
    dedupe_latest_per_field_path: bool = False,
) -> list[ExtractionFieldLearningEvent]:
    stmt = select(ExtractionFieldLearningEvent).where(
        ExtractionFieldLearningEvent.tenant_id == tenant_id,
        ExtractionFieldLearningEvent.origin_type == origin_type,
        ExtractionFieldLearningEvent.origin_id == origin_id,
    )
    if response_contract is not None and str(response_contract).strip():
        rc = str(response_contract).strip()
        stmt = stmt.where(ExtractionFieldLearningEvent.response_contract == rc)
    stmt = stmt.order_by(ExtractionFieldLearningEvent.id.desc())
    cap = 500 if dedupe_latest_per_field_path else max(1, min(limit, 500))
    stmt = stmt.limit(cap)
    r = await db.execute(stmt)
    rows = list(r.scalars().all())
    if dedupe_latest_per_field_path:
        rows = _dedupe_latest_per_field_path(rows)
        rows = rows[: max(1, min(limit, 500))]
    return rows


# --- platform upsert safety (no tenant values in free-text) ---

EMAILISH = re.compile(r"[a-z0-9._%+-]@[a-z0-9.-]", re.IGNORECASE)
STREETISH = re.compile(r"\b\d{2,5}\s+[A-Za-z]{2,20}\s+(st|ave|blvd|rd|dr|ln|ct)\b", re.IGNORECASE)


def sanitized_pattern_looks_unsafe(
    broker_family_key: str,
    source_label_pattern: str,
    source_section_pattern: str,
    notes: str | None = None,
) -> str | None:
    for s in (broker_family_key, source_label_pattern, source_section_pattern, notes or ""):
        if not s or not str(s).strip():
            continue
        if EMAILISH.search(s):
            return "pattern or notes look like an email/address; store structural tokens only"
        if STREETISH.search(s):
            return "pattern looks like a street address; use section_role / structural keys only"
    if len(broker_family_key) > 120:
        return "broker_family_key too long (possible pasted blob)"
    return None
