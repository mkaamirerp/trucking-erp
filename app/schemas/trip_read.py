"""Read-only trip workspace (Phase 3A): trip detail + member loads from trip_loads."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.load import NestedDriver, NestedTrailer, NestedTruck


class TripMemberLoadSummary(BaseModel):
    """One row: trip_loads membership + commercial fields from loads."""

    trip_load_id: int
    load_id: int
    status_within_trip: str
    sequence_hint: Optional[int] = None
    added_at: datetime
    completed_at: Optional[datetime] = None
    removed_at: Optional[datetime] = None
    load_number: str
    broker_name_snapshot: Optional[str] = None
    broker_load_reference: Optional[str] = None
    commodity: Optional[str] = None
    rate: Optional[float] = None
    customer_rate: Optional[float] = None
    stop_route_summary: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class TripFirstMemberSummary(BaseModel):
    """First load in display order (sequence_hint, then added_at) among active trip_loads."""

    load_number: str
    broker_name_snapshot: Optional[str] = None
    broker_load_reference: Optional[str] = None
    stop_route_summary: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class TripListItemResponse(BaseModel):
    """Read-only row for trip directory."""

    id: int
    trip_number: str
    status: str
    job_type: str
    person_id: Optional[int] = None
    driver: Optional[NestedDriver] = None
    truck_id: Optional[int] = None
    truck: Optional[NestedTruck] = None
    trailer_id: Optional[int] = None
    trailer: Optional[NestedTrailer] = None
    assigned_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    planned_start_at: Optional[datetime] = None
    expected_completion_at: Optional[datetime] = None
    movement_origin: Optional[str] = Field(
        default=None,
        description="Operational origin for movement trips (trips.movement_origin).",
    )
    movement_destination: Optional[str] = Field(
        default=None,
        description="Operational destination for movement trips (trips.movement_destination).",
    )
    created_at: datetime
    updated_at: datetime
    member_load_count: int = Field(
        0,
        description="Open memberships in trip_loads (planned|active, completed_at/removed_at NULL).",
    )
    first_member: Optional[TripFirstMemberSummary] = None
    model_config = ConfigDict(from_attributes=True)


class TripListPageResponse(BaseModel):
    items: list[TripListItemResponse]
    page: int
    size: int
    total: int
    model_config = ConfigDict(from_attributes=True)


class TripDetailResponse(BaseModel):
    """Read-only trip container for operations workspace."""

    id: int
    #: Equipment-module seam (row 5 module 2): the legacy operational ``drivers.id`` of the assigned Person, if any.
    operational_driver_id: Optional[int] = None
    tenant_id: int
    trip_number: str
    status: str
    job_type: str
    person_id: Optional[int] = None
    driver: Optional[NestedDriver] = None
    truck_id: Optional[int] = None
    truck: Optional[NestedTruck] = None
    trailer_id: Optional[int] = None
    trailer: Optional[NestedTrailer] = None
    assigned_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    planned_start_at: Optional[datetime] = None
    expected_completion_at: Optional[datetime] = None
    movement_origin: Optional[str] = Field(
        default=None,
        description="Operational origin for movement trips (trips.movement_origin).",
    )
    movement_destination: Optional[str] = Field(
        default=None,
        description="Operational destination for movement trips (trips.movement_destination).",
    )
    created_at: datetime
    updated_at: datetime
    legacy_dispatch_trip_id: Optional[int] = Field(
        default=None,
        description="Debug/internal link to dispatch_trips; not a product identifier.",
    )
    member_loads: list[TripMemberLoadSummary] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)


class CreatePlannedTripBody(BaseModel):
    """Phase 3D: create Trip container; trip number minted server-side.

    status: omit/null/blank/'planned' only (server stores planned). Other values → 400 INVALID_TRIP_STATUS.
    Optional driver/truck/trailer prefill does not promote to assigned (use PUT …/assignment).
    """

    status: Optional[str] = Field(
        default=None,
        max_length=32,
        description="Only 'planned' (or omit/null/blank); other values rejected",
    )
    job_type: Optional[str] = Field(default=None, max_length=32, description="Default freight_load")
    person_id: Optional[int] = None
    truck_id: Optional[int] = None
    trailer_id: Optional[int] = None
    load_ids: list[int] = Field(default_factory=list, description="Optional loads to attach after trip insert")
    planned_start_at: Optional[datetime] = Field(default=None, description="Optional planned operational start")
    expected_completion_at: Optional[datetime] = Field(default=None, description="Optional expected completion")
    movement_origin: Optional[str] = Field(
        default=None,
        max_length=256,
        description="Required for operational movement job types (empty_trailer, yard_move, truck_reposition).",
    )
    movement_destination: Optional[str] = Field(
        default=None,
        max_length=256,
        description="Required for operational movement job types (empty_trailer, yard_move, truck_reposition).",
    )


class TripMovementPlanBody(BaseModel):
    """Dispatch CP3: operational origin/destination + schedule (no Load rows)."""

    model_config = ConfigDict(extra="forbid")

    movement_origin: str | None = Field(default=None, max_length=256)
    movement_destination: str | None = Field(default=None, max_length=256)
    planned_start_at: datetime | None
    expected_completion_at: datetime | None


class AddTripLoadBody(BaseModel):
    load_id: int
    sequence_hint: Optional[int] = None


class TripDispatcherOperationalOverride(BaseModel):
    """Authorized dispatcher override for operational trip-assignment conflicts (revalidated server-side)."""

    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=3, max_length=500)
    conflict_keys: list[str] = Field(..., min_length=1, max_length=32)


class TripAssignmentBody(BaseModel):
    """Decision 14A: set trip movement assignment; use null to clear a slot (all keys required in JSON)."""

    model_config = ConfigDict(extra="forbid")

    person_id: int | None
    truck_id: int | None
    trailer_id: int | None
    dispatcher_operational_override: TripDispatcherOperationalOverride | None = None


class TripScheduleBody(BaseModel):
    """COMMIT 4a: set trip scheduling bounds; both keys required in JSON; null clears."""

    model_config = ConfigDict(extra="forbid")

    planned_start_at: datetime | None
    expected_completion_at: datetime | None


class TripExecutionSignalBody(BaseModel):
    """Decision 7 (slice): record first accepted execution signal (API-only)."""

    model_config = ConfigDict(extra="forbid")

    source: str = Field(
        ...,
        max_length=64,
        description="Execution signal source. Allowed now: dispatcher_manual, driver_app. future_geofence is reserved.",
    )
    reason_note: str | None = Field(default=None, max_length=1000)
    signal_at: datetime | None = Field(default=None, description="RFC3339 timestamp; default server now.")
