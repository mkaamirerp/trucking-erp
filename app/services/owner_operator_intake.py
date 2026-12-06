"""Owner-Operator application: company and equipment answers kept in the application's intake JSON.

No table or column is added (owner 2026-12-07). The truck and trailer facts live here, frozen at submit, until staff
register the unit in Assets (the existing Fleet create flow), where they are offered as a prefill. Nothing here creates
an asset. Odometer: the applicant's own value and unit are kept as typed; the Assets prefill converts to kilometres,
the canonical Fleet odometer unit.
"""

from __future__ import annotations

import math
from datetime import date
from typing import Any

KM_PER_MILE = 1.609344
MAX_ODOMETER_KM = 5_000_000  # sanity cap, well inside the Fleet integer column
ODOMETER_UNITS = ("km", "mi")

KEY_TRUCK_YEAR = "equipment_truck_year"
KEY_TRUCK_MAKE = "equipment_truck_make"
KEY_TRUCK_MODEL = "equipment_truck_model"
KEY_TRUCK_ODOMETER = "equipment_truck_odometer"
KEY_TRUCK_ODOMETER_UNIT = "equipment_truck_odometer_unit"
KEY_SUPPLIES_TRAILER = "equipment_supplies_trailer"  # "yes" | "no"; feeds hiring terms own_trailer
KEY_TRAILER_YEAR = "equipment_trailer_year"
KEY_TRAILER_MAKE = "equipment_trailer_make"
KEY_TRAILER_MODEL = "equipment_trailer_model"

EQUIPMENT_INTAKE_KEYS: frozenset[str] = frozenset(
    {
        KEY_TRUCK_YEAR, KEY_TRUCK_MAKE, KEY_TRUCK_MODEL, KEY_TRUCK_ODOMETER, KEY_TRUCK_ODOMETER_UNIT,
        KEY_SUPPLIES_TRAILER, KEY_TRAILER_YEAR, KEY_TRAILER_MAKE, KEY_TRAILER_MODEL,
    }
)


def _s(intake: dict[str, Any], key: str) -> str:
    v = intake.get(key)
    return str(v).strip() if v is not None else ""


def _year_ok(raw: str) -> bool:
    return raw.isdigit() and len(raw) == 4 and 1950 <= int(raw) <= date.today().year + 1


def odometer_to_km(value: str | int | float | None, unit: str | None) -> int | None:
    """Whole kilometres for an odometer typed in km or miles; None when it cannot be read."""
    try:
        n = float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    if not math.isfinite(n) or n < 0:  # rejects NaN, Infinity and negatives
        return None
    u = (unit or "").strip().lower()
    km = n if u == "km" else n * KM_PER_MILE if u == "mi" else None
    if km is None or km > MAX_ODOMETER_KM:
        return None
    return int(round(km))


def missing_for_submit(intake: dict[str, Any]) -> str | None:
    """First thing the Owner-Operator application still needs before it can be submitted, or None."""
    if not _s(intake, "corporation_legal_name"):
        return "Owner-operators need the company's legal name."
    for key, label in (
        (KEY_TRUCK_MAKE, "truck make"),
        (KEY_TRUCK_MODEL, "truck model"),
    ):
        if not _s(intake, key):
            return f"Enter the {label}."
    if not _year_ok(_s(intake, KEY_TRUCK_YEAR)):
        return "Enter the truck year (four digits)."
    if odometer_to_km(_s(intake, KEY_TRUCK_ODOMETER), _s(intake, KEY_TRUCK_ODOMETER_UNIT)) is None:
        return "Enter the truck's current mileage and choose KM or Miles."
    supplies = _s(intake, KEY_SUPPLIES_TRAILER).lower()
    if supplies not in ("yes", "no"):
        return "Say whether you are supplying a trailer."
    if supplies == "yes":
        if not _s(intake, KEY_TRAILER_MAKE) or not _s(intake, KEY_TRAILER_MODEL):
            return "Enter the trailer make and model."
        if not _year_ok(_s(intake, KEY_TRAILER_YEAR)):
            return "Enter the trailer year (four digits)."
    return None


def equipment_from_intake(intake: dict[str, Any] | None, documents: dict[str, Any] | None = None) -> dict[str, Any]:
    """Prefill payload for the Assets create form: original answers plus the kilometre value."""
    i = intake or {}
    truck: dict[str, Any] = {
        "year": _s(i, KEY_TRUCK_YEAR) or None,
        "make": _s(i, KEY_TRUCK_MAKE) or None,
        "model": _s(i, KEY_TRUCK_MODEL) or None,
        "odometer_entered": _s(i, KEY_TRUCK_ODOMETER) or None,
        "odometer_unit_entered": _s(i, KEY_TRUCK_ODOMETER_UNIT) or None,
        "current_odometer_km": odometer_to_km(_s(i, KEY_TRUCK_ODOMETER), _s(i, KEY_TRUCK_ODOMETER_UNIT)),
    }
    trailer: dict[str, Any] | None = None
    if _s(i, KEY_SUPPLIES_TRAILER).lower() == "yes":
        trailer = {
            "year": _s(i, KEY_TRAILER_YEAR) or None,
            "make": _s(i, KEY_TRAILER_MAKE) or None,
            "model": _s(i, KEY_TRAILER_MODEL) or None,
        }
    docs = documents or {}
    files = sorted(k for k in docs if k.startswith(("truck_", "trailer_")) and isinstance(docs.get(k), dict))
    return {"truck": truck, "trailer": trailer, "document_slots": files}


async def list_application_equipment(db, tenant_id: int) -> list[dict[str, Any]]:
    """Equipment submitted by approved Owner-Operator applications, for the Assets create form to prefill from.

    Read-only. An owner-operator may own several trucks and trailers, so nothing here hides a person who already has
    assets. The submitted snapshot is the source (frozen at submit); no asset is created.
    """
    from sqlalchemy import select

    from app.models.person import Person
    from app.models.person_application import PersonApplication

    rows = (
        await db.execute(
            select(PersonApplication, Person)
            .join(Person, (Person.tenant_id == PersonApplication.tenant_id) & (Person.id == PersonApplication.person_id))
            .where(
                PersonApplication.tenant_id == tenant_id,
                PersonApplication.application_type == "OWNER_OPERATOR",
                PersonApplication.status == "APPROVED",
            )
            .order_by(PersonApplication.approved_at.desc().nullslast(), PersonApplication.id.desc())
            .limit(200)
        )
    ).all()
    out: list[dict[str, Any]] = []
    for app, person in rows:
        src = app.intake_submitted_snapshot or app.intake_payload or {}
        eq = equipment_from_intake(src, (app.intake_payload or {}).get("documents"))
        out.append(
            {
                "application_id": int(app.id),
                "person_id": int(person.id),
                "first_name": person.first_name,
                "last_name": person.last_name,
                "company_name": (str(src.get("corporation_legal_name") or "").strip() or None),
                **eq,
            }
        )
    return out
