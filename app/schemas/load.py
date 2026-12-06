"""Load schemas. V1: draft, ready; operational: unassigned, assigned, dispatched, etc."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Optional, Sequence

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.utils.load_commercial_money import parse_load_customer_rate, parse_load_rate

from app.schemas.broker import BrokerContactOut
from app.schemas.customs_broker import CustomsBrokerSummary, LoadCustomsSnapshotOut
from app.schemas.load_document_parse import LoadParseReferenceItem

DISPATCH_STATUSES = {
    "draft", "ready", "cancelled",
    "unassigned", "assigned", "dispatched", "arrived_pickup", "in_transit",
    "arrived_delivery", "delivered", "issue_hold",
}
ALLOWED_STATUSES = DISPATCH_STATUSES


def _coerce_load_rate_field(v: Any) -> Decimal | None:
    return parse_load_rate(v)


def _coerce_load_customer_rate_field(v: Any) -> Decimal | None:
    return parse_load_customer_rate(v)


# --- LoadStop ---

class LoadStopBase(BaseModel):
    stop_type: str = Field(..., max_length=20)
    sequence: int = Field(default=0, ge=0)
    facility_name: Optional[str] = Field(default=None, max_length=255)
    street: Optional[str] = Field(default=None, max_length=255)
    city: Optional[str] = Field(default=None, max_length=100)
    state_or_province: Optional[str] = Field(default=None, max_length=50)
    postal_code: Optional[str] = Field(default=None, max_length=20)
    country: Optional[str] = Field(default=None, max_length=2)
    reference_number: Optional[str] = Field(default=None, max_length=100)
    appointment_type: Optional[str] = Field(default=None, max_length=50)
    appointment_date: Optional[date] = None
    appointment_time_text: Optional[str] = Field(default=None, max_length=50)
    notes: Optional[str] = None
    commodity_notes: Optional[str] = None


class LoadStopCreate(LoadStopBase):
    #: When set on PATCH, updates the existing row (tenant-scoped); omit or 0 for insert (Issue I2).
    id: Optional[int] = Field(default=None, ge=1)


class LoadStopUpdate(BaseModel):
    stop_type: Optional[str] = Field(default=None, max_length=20)
    sequence: Optional[int] = Field(default=None, ge=0)
    facility_name: Optional[str] = Field(default=None, max_length=255)
    street: Optional[str] = Field(default=None, max_length=255)
    city: Optional[str] = Field(default=None, max_length=100)
    state_or_province: Optional[str] = Field(default=None, max_length=50)
    postal_code: Optional[str] = Field(default=None, max_length=20)
    country: Optional[str] = Field(default=None, max_length=2)
    reference_number: Optional[str] = Field(default=None, max_length=100)
    appointment_type: Optional[str] = Field(default=None, max_length=50)
    appointment_date: Optional[date] = None
    appointment_time_text: Optional[str] = Field(default=None, max_length=50)
    notes: Optional[str] = None
    commodity_notes: Optional[str] = None


class LoadStopOut(LoadStopBase):
    id: int
    load_id: int
    scheduled_at: Optional[datetime] = None
    arrived_at: Optional[datetime] = None
    departed_at: Optional[datetime] = None
    unloading_started_at: Optional[datetime] = None
    unloading_completed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


# --- Load ---

class LoadBase(BaseModel):
    load_number: Optional[str] = Field(default=None, max_length=50)
    customs_broker_id: Optional[int] = None
    broker_id: Optional[int] = None
    broker_contact_id: Optional[int] = None
    broker_name_snapshot: Optional[str] = Field(default=None, max_length=255)
    broker_contact_name_snapshot: Optional[str] = Field(default=None, max_length=255)
    broker_contact_phone_snapshot: Optional[str] = Field(default=None, max_length=50)
    broker_contact_extension_snapshot: Optional[str] = Field(default=None, max_length=20)
    broker_contact_email_snapshot: Optional[str] = Field(default=None, max_length=255)
    broker_load_reference: Optional[str] = Field(default=None, max_length=100)
    person_id: Optional[int] = None
    truck_id: Optional[int] = None
    trailer_id: Optional[int] = None
    mode: Optional[str] = Field(default=None, max_length=50)
    equipment_type: Optional[str] = Field(default=None, max_length=50)
    trailer_type: Optional[str] = Field(default=None, max_length=50)
    trailer_size: Optional[str] = Field(default=None, max_length=20)
    commodity: Optional[str] = Field(default=None, max_length=255)
    estimated_weight: Optional[int] = Field(default=None, ge=0)
    hazmat_flag: Optional[bool] = False
    temperature_requirement: Optional[str] = Field(default=None, max_length=50)
    pallet_case_count: Optional[str] = Field(default=None, max_length=50)
    internal_notes: Optional[str] = None
    rate: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    #: One currency per Load for both rates (CAD / USD); empty when not known. No conversion in Loads.
    currency: Optional[Literal["CAD", "USD"]] = None
    customer_rate: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    miles: Optional[int] = Field(default=None, ge=0)
    status: str = Field(default="draft", max_length=32)
    #: Public API collection. ORM/DB column is ``operational_references``.
    references: list[LoadParseReferenceItem] = Field(default_factory=list, max_length=40)

    @field_validator("rate", mode="before")
    @classmethod
    def _validate_rate(cls, v: Any) -> Decimal | None:
        return _coerce_load_rate_field(v)

    @field_validator("customer_rate", mode="before")
    @classmethod
    def _validate_customer_rate(cls, v: Any) -> Decimal | None:
        return _coerce_load_customer_rate_field(v)


class LoadCreate(LoadBase):
    stops: Optional[Sequence[LoadStopCreate]] = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in ALLOWED_STATUSES:
            raise ValueError(f"Status must be one of {', '.join(sorted(ALLOWED_STATUSES))}")
        return v

    @model_validator(mode="before")
    @classmethod
    def reject_read_only_trip_fields(cls, data):
        if isinstance(data, dict):
            for k in ("trip_number", "active_dispatch_trip_id", "active_trip_id"):
                if k in data:
                    raise ValueError(f"{k} is read-only (set by dispatch trip allocation)")
            if "operational_references" in data:
                raise ValueError("Use 'references'; operational_references is not a public API field")
        return data


class LoadUpdate(BaseModel):
    """PATCH body: must include the version the client last read (optimistic concurrency)."""

    expected_concurrency_version: int = Field(..., ge=1, description="Version from last GET; required for CAS write.")
    load_number: Optional[str] = Field(default=None, max_length=50)
    customs_broker_id: Optional[int] = None
    broker_id: Optional[int] = None
    broker_contact_id: Optional[int] = None
    broker_name_snapshot: Optional[str] = Field(default=None, max_length=255)
    broker_contact_name_snapshot: Optional[str] = Field(default=None, max_length=255)
    broker_contact_phone_snapshot: Optional[str] = Field(default=None, max_length=50)
    broker_contact_extension_snapshot: Optional[str] = Field(default=None, max_length=20)
    broker_contact_email_snapshot: Optional[str] = Field(default=None, max_length=255)
    broker_load_reference: Optional[str] = Field(default=None, max_length=100)
    person_id: Optional[int] = None
    truck_id: Optional[int] = None
    trailer_id: Optional[int] = None
    mode: Optional[str] = Field(default=None, max_length=50)
    equipment_type: Optional[str] = Field(default=None, max_length=50)
    trailer_type: Optional[str] = Field(default=None, max_length=50)
    trailer_size: Optional[str] = Field(default=None, max_length=20)
    commodity: Optional[str] = Field(default=None, max_length=255)
    estimated_weight: Optional[int] = Field(default=None, ge=0)
    hazmat_flag: Optional[bool] = None
    temperature_requirement: Optional[str] = Field(default=None, max_length=50)
    pallet_case_count: Optional[str] = Field(default=None, max_length=50)
    internal_notes: Optional[str] = None
    rate: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    #: One currency per Load for both rates (CAD / USD); empty when not known. No conversion in Loads.
    currency: Optional[Literal["CAD", "USD"]] = None
    customer_rate: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    miles: Optional[int] = Field(default=None, ge=0)
    status: Optional[str] = Field(default=None, max_length=32)
    stops: Optional[Sequence[LoadStopCreate]] = None
    #: Present in model_fields_set only when the client sent ``references``.
    #: Omitted → preserve DB value; ``[]`` → clear; list → replace. Null is rejected.
    references: Optional[list[LoadParseReferenceItem]] = Field(default=None, max_length=40)
    #: Not stored on loads — synced to promotion-origin workspace draft_json on PATCH.
    parse_manual_override_keys: Optional[list[str]] = Field(default=None, max_length=32)

    @model_validator(mode="before")
    @classmethod
    def reject_read_only_trip_fields(cls, data):
        if isinstance(data, dict):
            for k in ("trip_number", "active_dispatch_trip_id", "active_trip_id"):
                if k in data:
                    raise ValueError(f"{k} is read-only (set by dispatch trip allocation)")
            if "operational_references" in data:
                raise ValueError("Use 'references'; operational_references is not a public API field")
            if "references" in data and data["references"] is None:
                raise ValueError("references cannot be null; send [] to clear")
        return data

    @field_validator("rate", mode="before")
    @classmethod
    def _validate_rate(cls, v: Any) -> Decimal | None:
        return _coerce_load_rate_field(v)

    @field_validator("customer_rate", mode="before")
    @classmethod
    def _validate_customer_rate(cls, v: Any) -> Decimal | None:
        return _coerce_load_customer_rate_field(v)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip().lower()
        if v not in ALLOWED_STATUSES:
            raise ValueError(f"Status must be one of {', '.join(sorted(ALLOWED_STATUSES))}")
        return v


class NestedDriver(BaseModel):
    id: int
    first_name: str
    last_name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class NestedBroker(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)


class NestedTruck(BaseModel):
    id: int
    unit_number: str
    model_config = ConfigDict(from_attributes=True)


class NestedTrailer(BaseModel):
    id: int
    unit_number: str
    trailer_type: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class LoadNoteCreate(BaseModel):
    body: str = Field(..., min_length=1, max_length=5000)


class LoadNoteOut(BaseModel):
    id: int
    body: str
    author_user_id: Optional[str] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class LoadMutationConcurrencyBody(BaseModel):
    """POST bodies for load endpoints that mutate the row without a full LoadUpdate."""

    expected_concurrency_version: int = Field(..., ge=1)


class LoadCancelBody(BaseModel):
    """Commercial cancel — preserves row and audit history; closes OPEN TripLoad memberships (Issue I5)."""

    expected_concurrency_version: int = Field(..., ge=1)
    reason: str = Field(..., min_length=1, max_length=2000)
    model_config = ConfigDict(extra="forbid")


class LoadResponse(LoadBase):
    status: str | None = None
    id: int
    concurrency_version: int = 1
    trip_number: Optional[str] = None
    active_dispatch_trip_id: Optional[int] = None
    #: Phase 1+ mirror of `trips.id` when a freight dispatch is active; read-only (set with dispatch allocation).
    active_trip_id: Optional[int] = None
    #: Open PLANNED TripLoad mirror (Issue I13); not the ACTIVE-only active_trip_id pointer.
    open_planned_trip_id: Optional[int] = None
    open_planned_trip_number: Optional[str] = None
    #: GET enrichment from Trip.driver. Not a Load column.
    open_planned_trip_driver_name: Optional[str] = None
    #: GET enrichment from an open ACTIVE TripLoad. Not copied onto loads.
    active_membership_trip_number: Optional[str] = None
    active_membership_driver_name: Optional[str] = None
    open_future_movement_plan_id: Optional[int] = None
    #: Rate-con parse raw text from commercial evidence (GET enrichment only).
    verification_extracted_text: Optional[str] = None
    #: GET enrichment from the load_cancelled audit event. Not a Load column.
    cancel_reason: Optional[str] = None
    cancelled_by: Optional[str] = None
    cancelled_at: Optional[datetime] = None
    #: From promotion-origin workspace draft_json (GET enrichment only).
    parse_manual_override_keys: list[str] = Field(default_factory=list)
    #: Operational custody read-model (e.g. final delivery without changing loads.status).
    custody_owner: Optional[str] = None
    broker_match_method: Optional[str] = Field(default=None, max_length=32)
    broker_match_confidence_tier: Optional[str] = Field(default=None, max_length=8)
    broker_match_explanation: Optional[str] = None
    review_required: bool = False
    is_duplicate_of_load_id: Optional[int] = None
    driver: Optional[NestedDriver] = None
    broker: Optional[NestedBroker] = None
    broker_contact: Optional[BrokerContactOut] = None
    customs_broker: Optional[CustomsBrokerSummary] = None
    document_snapshot_confirmed_at: Optional[datetime] = None
    document_snapshot_confirmed_by_user_id: Optional[str] = None
    document_snapshot_version: int = 0
    customs_snapshot: Optional[LoadCustomsSnapshotOut] = None
    truck: Optional[NestedTruck] = None
    trailer: Optional[NestedTrailer] = None
    stops: Optional[list[LoadStopOut]] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def map_operational_references_from_dict(cls, data):
        """Dict input: copy ORM column name to public ``references``; never expose both."""
        if isinstance(data, dict):
            if "references" not in data:
                raw = data.get("operational_references")
                data = {**data, "references": raw if isinstance(raw, list) else []}
            data.pop("operational_references", None)
        return data
