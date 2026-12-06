"""Load model for dispatch. V1 statuses: draft, ready; operational: unassigned, assigned, dispatched, etc."""

from __future__ import annotations

import uuid
from decimal import Decimal
from datetime import date, datetime
from typing import Any

import sqlalchemy as _sa
from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, ForeignKeyConstraint, Integer, Numeric, String, Text, UniqueConstraint, BigInteger, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Load(Base):
    __tablename__ = "loads"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_loads_tenant_id_id"),
        ForeignKeyConstraint(["tenant_id", "person_id"], ["people.tenant_id", "people.id"], name="fk_loads_tenant_person_to_people", ondelete="RESTRICT"),
        ForeignKeyConstraint(
            ["tenant_id", "customs_broker_id"],
            ["customs_brokers.tenant_id", "customs_brokers.id"],
            ondelete="SET NULL",
            name="fk_loads_customs_broker_tenant",
        ),
        CheckConstraint(
            "jsonb_typeof(operational_references) = 'array'",
            name="ck_loads_operational_references_is_array",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "promotion_origin_workspace_draft_id"],
            ["load_workspace_drafts.tenant_id", "load_workspace_drafts.id"],
            name="fk_loads_promotion_origin_workspace_draft_tenant",
            ondelete="RESTRICT",
        ),
        _sa.Index("ix_loads_status", "status"),
        _sa.Index("ix_loads_tenant_custody_owner", "tenant_id", "custody_owner"),
        _sa.Index("ix_loads_tenant_id_active_trip_id", "tenant_id", "active_trip_id"),
        _sa.UniqueConstraint("tenant_id", "load_number", name="uq_loads_tenant_load_number"),
        _sa.Index("uq_loads_tenant_promotion_origin_draft", "tenant_id", "promotion_origin_workspace_draft_id", unique=True, postgresql_where=_sa.text("(promotion_origin_workspace_draft_id IS NOT NULL)")),
        _sa.ForeignKeyConstraint(["active_dispatch_trip_id"], ["dispatch_trips.id"], name="fk_loads_active_dispatch_trip", ondelete="SET NULL"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    promotion_origin_workspace_draft_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    #: Row-level optimistic concurrency; incremented on every successful CAS update to loads.
    #: DB has no server default (migration clears it); ORM must set on INSERT.
    concurrency_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    load_number: Mapped[str] = mapped_column(String(50), nullable=False)
    broker_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("brokers.id", ondelete="RESTRICT"), nullable=True, index=True)
    broker_contact_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("broker_contacts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    customs_broker_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    document_snapshot_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    document_snapshot_confirmed_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    document_snapshot_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    #: Legacy read-only snapshot of the assigned Person (no new Load-level assignment; Load/Trip master).
    person_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    truck_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("trucks.id", ondelete="SET NULL"), nullable=True, index=True)
    trailer_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("trailers.id", ondelete="SET NULL"), nullable=True, index=True)
    #: Read-model only — canonical trip state lives on dispatch_trips.
    #: DB-level FK exists (Alembic); omit ORM ForeignKey to avoid ambiguous Load↔DispatchTrip paths.
    active_dispatch_trip_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    #: Read-model mirror of trips.id (Phase 1 backfill); writers still set dispatch_trips + active_dispatch_trip_id.
    active_trip_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("trips.id", ondelete="SET NULL"), nullable=True, index=True
    )
    #: Denormalized from active dispatch_trips.trip_number for search/list convenience only.
    trip_number: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)

    # Broker/contact snapshots (load-specific copies; edits don't change master)
    broker_name_snapshot: Mapped[str | None] = mapped_column(String(255), nullable=True)
    broker_contact_name_snapshot: Mapped[str | None] = mapped_column(String(255), nullable=True)
    broker_contact_phone_snapshot: Mapped[str | None] = mapped_column(String(50), nullable=True)
    broker_contact_extension_snapshot: Mapped[str | None] = mapped_column(String(20), nullable=True)
    broker_contact_email_snapshot: Mapped[str | None] = mapped_column(String(255), nullable=True)
    broker_load_reference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    #: Persisted parse/workspace references collection. Public API field is ``references``.
    operational_references: Mapped[list[Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[]'::jsonb"),
    )
    #: Intake-only: how broker snapshot was chosen (exact_known_sender, domain, alias, fallback_tenant_default, …).
    broker_match_method: Mapped[str | None] = mapped_column(String(32), nullable=True)
    broker_match_confidence_tier: Mapped[str | None] = mapped_column(String(8), nullable=True)
    broker_match_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_required: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_duplicate_of_load_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("loads.id", ondelete="SET NULL"), nullable=True)

    mode: Mapped[str | None] = mapped_column(String(50), nullable=True)
    equipment_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    trailer_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    trailer_size: Mapped[str | None] = mapped_column(String(20), nullable=True)
    commodity: Mapped[str | None] = mapped_column(String(255), nullable=True)
    estimated_weight: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hazmat_flag: Mapped[bool] = mapped_column(Boolean, nullable=True, server_default="false")
    temperature_requirement: Mapped[str | None] = mapped_column(String(50), nullable=True)
    pallet_case_count: Mapped[str | None] = mapped_column(String(50), nullable=True)
    internal_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    rate: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    customer_rate: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    #: One currency per load for both rates: CAD / USD, NULL when unknown (owner 2026-12-05). Never defaulted or inferred.
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    miles: Mapped[int | None] = mapped_column(Integer, nullable=True)

    status: Mapped[str] = mapped_column(String(32), nullable=False, server_default="draft")
    current_location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_ping_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    location_source: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Custody snapshot (Decision 12 continuity read-model; events are source of truth).
    custody_owner: Mapped[str] = mapped_column(String(32), nullable=False, server_default="unknown")
    custody_trip_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("trips.id", ondelete="SET NULL"), nullable=True
    )
    custody_terminal_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("terminals.id", ondelete="SET NULL"), nullable=True
    )
    custody_placement: Mapped[str] = mapped_column(String(32), nullable=False, server_default="unknown")
    custody_trailer_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("trailers.id", ondelete="SET NULL"), nullable=True
    )
    custody_since_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_custody_event_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("load_custody_events.id", ondelete="SET NULL"), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    @property
    def references(self) -> list[Any]:
        """Public API mapping: ORM ``operational_references`` → response ``references``."""
        val = self.operational_references
        return val if isinstance(val, list) else []

    broker = relationship("Broker", back_populates="loads")
    broker_contact = relationship("BrokerContact", backref="loads")
    customs_broker = relationship("CustomsBroker", back_populates="loads")
    # Composite FK on child (tenant_id, load_id) -> loads(tenant_id, id): needs explicit join so loaders resolve.
    customs_snapshot = relationship(
        "LoadCustomsSnapshot",
        primaryjoin=(
            "and_("
            "Load.id==foreign(LoadCustomsSnapshot.load_id), "
            "Load.tenant_id==foreign(LoadCustomsSnapshot.tenant_id)"
            ")"
        ),
        back_populates="load",
        uselist=False,
        cascade="all, delete-orphan",
    )
    truck = relationship("Truck", backref="loads")
    trailer = relationship("Trailer", foreign_keys=[trailer_id], backref="loads")
    dispatch_trips = relationship("DispatchTrip", back_populates="load", foreign_keys="DispatchTrip.load_id")
    active_trip = relationship("Trip", foreign_keys=[active_trip_id], viewonly=True)
    custody_trip = relationship("Trip", foreign_keys=[custody_trip_id], viewonly=True)
    custody_trailer = relationship("Trailer", foreign_keys=[custody_trailer_id], viewonly=True)
    stops = relationship("LoadStop", back_populates="load", order_by="LoadStop.sequence", cascade="all, delete-orphan")
    notes_rel = relationship("LoadNote", back_populates="load", order_by="LoadNote.created_at", cascade="all, delete-orphan")


class LoadStop(Base):
    """Stop on a load. stop_type: PICKUP or DROP. sequence for route order."""

    __tablename__ = "load_stops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    load_id: Mapped[int] = mapped_column(Integer, ForeignKey("loads.id", ondelete="CASCADE"), nullable=False, index=True)
    stop_type: Mapped[str] = mapped_column(String(20), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    facility_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    street: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state_or_province: Mapped[str | None] = mapped_column(String(50), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    country: Mapped[str | None] = mapped_column(String(2), nullable=True)
    reference_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    appointment_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    appointment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    appointment_time_text: Mapped[str | None] = mapped_column(String(50), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    commodity_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    departed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    load = relationship("Load", back_populates="stops")
    actions = relationship("LoadStopAction", back_populates="load_stop", cascade="all, delete-orphan")

    def _loaded_action_occurred_at(self, action_type: str) -> datetime | None:
        """Read an already-loaded action time. Does not lazy-load the relationship."""
        from sqlalchemy import inspect as sa_inspect

        if "actions" in sa_inspect(self).unloaded:
            return None
        for action in self.actions or []:
            if action.action_type == action_type:
                return action.occurred_at
        return None

    @property
    def unloading_started_at(self) -> datetime | None:
        return self._loaded_action_occurred_at("unloading_started")

    @property
    def unloading_completed_at(self) -> datetime | None:
        return self._loaded_action_occurred_at("unloading_completed")


class LoadStopAction(Base):
    """Stop-level actions: live_load, drop_trailer, hook_trailer, relay, yard_move."""
    __tablename__ = "load_stop_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    load_stop_id: Mapped[int] = mapped_column(Integer, ForeignKey("load_stops.id", ondelete="CASCADE"), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(30), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    load_stop = relationship("LoadStop", back_populates="actions")


class LoadNote(Base):
    __tablename__ = "load_notes"
    __table_args__ = (
        _sa.Index("ix_load_notes_created_at", "load_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    load_id: Mapped[int] = mapped_column(Integer, ForeignKey("loads.id", ondelete="CASCADE"), nullable=False, index=True)
    author_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    load = relationship("Load", back_populates="notes_rel")
