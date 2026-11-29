"""Payee display label for a person who is a driver (the ``drivers`` table is retired)."""

from __future__ import annotations

from app.models.person import Person


def operational_driver_payee_display_name(person: Person | None, person_id: int) -> str:
    """Payee display label when minting a payee for a driver-role person."""
    name = f"{(person.first_name or '').strip()} {(person.last_name or '').strip()}".strip() if person else ""
    return name or f"Person {person_id}"
