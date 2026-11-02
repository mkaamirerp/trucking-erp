"""Custody / terminal schemas (Slice 1 foundation)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class LoadCustodySnapshotResponse(BaseModel):
    """Current custody read-model on a Load (derived from last event after bootstrap/mutations)."""

    load_id: int
    custody_owner: str
    custody_trip_id: Optional[int] = None
    custody_terminal_id: Optional[int] = None
    custody_placement: str
    custody_trailer_id: Optional[int] = None
    custody_since_at: Optional[datetime] = None
    last_custody_event_id: Optional[int] = None
    model_config = ConfigDict(from_attributes=True)


class LoadCustodyEventResponse(BaseModel):
    id: int
    tenant_id: int
    load_id: int
    event_type: str
    occurred_at: datetime
    recorded_at: datetime
    custody_owner_after: str
    placement_after: str
    trip_id: Optional[int] = None
    terminal_id: Optional[int] = None
    trailer_id: Optional[int] = None
    actor_user_id: Optional[int] = None
    source: str
    notes: Optional[str] = None
    idempotency_key: Optional[str] = None
    corrects_event_id: Optional[int] = None
    correction_reason: Optional[str] = None
    reconciliation_status: Optional[str] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class LoadCustodyEventListResponse(BaseModel):
    items: list[LoadCustodyEventResponse]
    total: int = Field(description="Total events for this load (tenant-scoped)")


class TerminalResponse(BaseModel):
    id: int
    tenant_id: int
    name: str
    street: Optional[str] = None
    city: Optional[str] = None
    state_or_province: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TerminalListResponse(BaseModel):
    items: list[TerminalResponse]


class TerminalCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    street: Optional[str] = Field(default=None, max_length=255)
    city: Optional[str] = Field(default=None, max_length=100)
    state_or_province: Optional[str] = Field(default=None, max_length=50)
    postal_code: Optional[str] = Field(default=None, max_length=20)
    country: Optional[str] = Field(default=None, max_length=50)
    is_active: bool = True
    model_config = ConfigDict(extra="forbid")


class TerminalUpdate(BaseModel):
    """Partial update. Soft-deactivate via is_active=false (no hard delete)."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    street: Optional[str] = Field(default=None, max_length=255)
    city: Optional[str] = Field(default=None, max_length=100)
    state_or_province: Optional[str] = Field(default=None, max_length=50)
    postal_code: Optional[str] = Field(default=None, max_length=20)
    country: Optional[str] = Field(default=None, max_length=50)
    is_active: Optional[bool] = None
    model_config = ConfigDict(extra="forbid")


class AcceptCustodyBody(BaseModel):
    occurred_at: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=2000)
    idempotency_key: Optional[str] = Field(default=None, min_length=1, max_length=128)
    model_config = ConfigDict(extra="forbid")


class YardHandoffBody(BaseModel):
    terminal_id: int
    placement: str = Field(description="on_trailer | staged")
    trailer_id: Optional[int] = None
    occurred_at: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=2000)
    idempotency_key: Optional[str] = Field(default=None, min_length=1, max_length=128)
    model_config = ConfigDict(extra="forbid")


class TakeCustodyBody(BaseModel):
    occurred_at: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=2000)
    idempotency_key: Optional[str] = Field(default=None, min_length=1, max_length=128)
    model_config = ConfigDict(extra="forbid")


class FinalDeliveryBody(BaseModel):
    """Receiver proof for one Load. Notes and occurred_at are non-semantic for replay."""

    occurred_at: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=2000)
    idempotency_key: Optional[str] = Field(default=None, min_length=1, max_length=128)
    model_config = ConfigDict(extra="forbid")


class CustodyTransitionResponse(BaseModel):
    load_id: int
    trip_id: int
    trip_status: str
    load_status: str
    membership_status_within_trip: str
    active_trip_id: Optional[int] = None
    snapshot: LoadCustodySnapshotResponse
    event: LoadCustodyEventResponse
    replayed: bool = False
    model_config = ConfigDict(from_attributes=True)


class CorrectCustodyEventBody(BaseModel):
    """Amend one historical custody event (append-only correction row).

    Omitted fields keep the original event value. Explicit JSON null clears
    nullable fields (trip_id, terminal_id, trailer_id, notes) when allowed.
    """

    reason: str = Field(min_length=1, max_length=2000)
    occurred_at: Optional[datetime] = None
    custody_owner_after: Optional[str] = None
    placement_after: Optional[str] = None
    trip_id: Optional[int] = Field(
        default=None, description="Set null to clear when owner/placement rules allow."
    )
    terminal_id: Optional[int] = Field(
        default=None, description="Set null to clear when owner/placement rules allow."
    )
    trailer_id: Optional[int] = Field(
        default=None, description="Set null to clear when owner/placement rules allow."
    )
    notes: Optional[str] = Field(default=None, max_length=2000)
    idempotency_key: Optional[str] = Field(default=None, min_length=1, max_length=128)
    model_config = ConfigDict(extra="forbid")


class CustodyCorrectionResponse(BaseModel):
    load_id: int
    reconciliation_status: str
    snapshot: LoadCustodySnapshotResponse
    original_event: LoadCustodyEventResponse
    correction_event: LoadCustodyEventResponse
    replayed: bool = False
    model_config = ConfigDict(from_attributes=True)
