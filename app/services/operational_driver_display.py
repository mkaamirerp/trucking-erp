"""Operational driver labels for payee minting — avoids circular imports with people_workspace."""

from __future__ import annotations

from app.models.driver import Driver
from app.models.person import Person


def operational_driver_payee_display_name(driver: Driver, person: Person | None) -> str:
    """Payee display label when minting from an operational driver row (People canonical when linked)."""
    from app.schemas.driver import driver_row_to_list_out

    row = driver_row_to_list_out(driver, person=person)
    return f"{row.first_name} {row.last_name}".strip() or f"Driver {driver.id}"
