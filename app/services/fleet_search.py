"""Fleet page search: one place that lists which fields the search box looks at (owner has not confirmed them)."""

from __future__ import annotations

from sqlalchemy import and_, func, or_, select

from app.models.person import Person

# Columns searched on both trucks and trailers; the owner driver's name is added separately.
SEARCH_COLUMNS = ("unit_number", "vin", "plate_number", "make", "model", "registered_owner_name", "plate_owner_name")


def _like_pattern(q: str) -> str:
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def apply_fleet_search(stmt, entity, tenant_id: int, q: str | None):
    """Case-insensitive substring match on any search field; empty q leaves the statement unchanged."""
    term = (q or "").strip()
    if not term:
        return stmt
    pat = _like_pattern(term)
    owner_ids = select(Person.id).where(
        Person.tenant_id == tenant_id,
        func.concat(Person.first_name, " ", Person.last_name).ilike(pat, escape="\\"),
    )
    clauses = [getattr(entity, col).ilike(pat, escape="\\") for col in SEARCH_COLUMNS]
    clauses.append(and_(entity.owner_person_id.is_not(None), entity.owner_person_id.in_(owner_ids)))
    return stmt.where(or_(*clauses))
