"""Read-only hints for dispatch assignment UI (no mutations)."""

from __future__ import annotations

from pydantic import BaseModel


class PersonAssignmentHintsOut(BaseModel):
    """Suggested truck/trailer for a person (driver role) via universal equipment policy."""

    truck_id: int | None = None
    trailer_id: int | None = None
    person_id: int | None = None
    truck_source: str | None = None
    trailer_source: str | None = None
    driver_source: str | None = None
    warnings: list[str] = []


class TruckAssignmentHintsOut(BaseModel):
    """Suggested driver/trailer for a truck via universal equipment policy."""

    person_id: int | None = None
    truck_id: int | None = None
    trailer_id: int | None = None
    truck_source: str | None = None
    trailer_source: str | None = None
    driver_source: str | None = None
    warnings: list[str] = []


class TruckSuggestedTrailerOut(BaseModel):
    """Only the currently confirmed hooked trailer, never a prior Load."""

    trailer_id: int | None = None
