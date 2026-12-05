"""Trip mileage, work hours, POD review and pay run records (migration py01_scenario_pay).

Statement lines point at their source record; they never copy a Fuel or Toll transaction (Payroll MASTER §2B).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


def _id() -> Mapped[int]:
    return mapped_column(BigInteger, primary_key=True, autoincrement=True)


def _load_fk(table: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["tenant_id", "load_id"], ["loads.tenant_id", "loads.id"], name=f"fk_{table}_load_tenant", ondelete="RESTRICT"
    )


class TripMiles(Base):
    __tablename__ = "trip_miles"
    __table_args__ = (
        _load_fk("trip_miles"),
        CheckConstraint("movement IN ('loaded', 'empty')", name="ck_trip_miles_movement"),
        CheckConstraint("source IN ('google', 'manual')", name="ck_trip_miles_source"),
        CheckConstraint("miles > 0", name="ck_trip_miles_positive"),
        Index("ix_trip_miles_tenant_trip", "tenant_id", "trip_id"),
    )

    id: Mapped[int] = _id()
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    trip_id: Mapped[int] = mapped_column(Integer, ForeignKey("trips.id", ondelete="RESTRICT"), nullable=False)
    load_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    movement: Mapped[str] = mapped_column(String(8), nullable=False)
    miles: Mapped[Decimal] = mapped_column(Numeric(10, 1), nullable=False)
    origin: Mapped[str] = mapped_column(Text, nullable=False)
    destination: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False)
    provenance: Mapped[str] = mapped_column(Text, nullable=False)
    recorded_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class WorkHours(Base):
    __tablename__ = "work_hours"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "person_id"], ["people.tenant_id", "people.id"], name="fk_work_hours_person_tenant", ondelete="RESTRICT"
        ),
        CheckConstraint("source IN ('dispatch_clock', 'manual')", name="ck_work_hours_source"),
        CheckConstraint("ended_at > started_at", name="ck_work_hours_range"),
        Index("ix_work_hours_tenant_person", "tenant_id", "person_id", "ended_at"),
    )

    id: Mapped[int] = _id()
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    person_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    trip_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("trips.id", ondelete="RESTRICT"), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False)
    provenance: Mapped[str] = mapped_column(Text, nullable=False)
    recorded_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LoadPodReview(Base):
    """Append-only decision on one POD file. The POD evidence row itself is never edited."""

    __tablename__ = "load_pod_reviews"
    __table_args__ = (
        _load_fk("load_pod_reviews"),
        CheckConstraint("decision IN ('cleared', 'rejected')", name="ck_load_pod_reviews_decision"),
        Index("ix_load_pod_reviews_tenant_load", "tenant_id", "load_id"),
    )

    id: Mapped[int] = _id()
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    load_id: Mapped[int] = mapped_column(Integer, nullable=False)
    pod_evidence_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("load_pod_evidence.id", ondelete="RESTRICT"), nullable=False
    )
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class PayRun(Base):
    __tablename__ = "pay_runs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_pay_runs_tenant_id_id"),
        CheckConstraint("period_end >= period_start", name="ck_pay_runs_period"),
    )

    id: Mapped[int] = _id()
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PayStatement(Base):
    __tablename__ = "pay_statements"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_pay_statements_tenant_id_id"),
        UniqueConstraint("tenant_id", "pay_run_id", "person_id", name="uq_pay_statements_run_person"),
        CheckConstraint("settlement_status IN ('blocked', 'not_evaluated')", name="ck_pay_statements_settlement"),
        ForeignKeyConstraint(
            ["tenant_id", "pay_run_id"], ["pay_runs.tenant_id", "pay_runs.id"], name="fk_pay_statements_run_tenant", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "person_id"], ["people.tenant_id", "people.id"], name="fk_pay_statements_person_tenant", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "payee_id"], ["payees.tenant_id", "payees.id"], name="fk_pay_statements_payee_tenant", ondelete="RESTRICT"
        ),
    )

    id: Mapped[int] = _id()
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    pay_run_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    person_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    payee_id: Mapped[int] = mapped_column(Integer, nullable=False)
    compensation_profile_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("compensation_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    terms: Mapped[dict] = mapped_column(JSONB, nullable=False)
    blockers: Mapped[list] = mapped_column(JSONB, nullable=False)
    #: No 'eligible' value exists until an authoritative company payment can be recorded.
    settlement_status: Mapped[str] = mapped_column(String(16), nullable=False)
    settlement_reason: Mapped[str] = mapped_column(Text, nullable=False)


class PayStatementLine(Base):
    __tablename__ = "pay_statement_lines"
    __table_args__ = (
        CheckConstraint("currency IN ('CAD', 'USD')", name="ck_pay_statement_lines_currency_iso"),
        ForeignKeyConstraint(
            ["tenant_id", "statement_id"],
            ["pay_statements.tenant_id", "pay_statements.id"],
            name="fk_pay_statement_lines_statement_tenant",
            ondelete="RESTRICT",
        ),
        CheckConstraint("kind IN ('earning', 'deduction')", name="ck_pay_statement_lines_kind"),
        Index(
            "uq_pay_statement_lines_source_once",
            "tenant_id",
            "source_module",
            "source_id",
            unique=True,
            postgresql_where=text("(voided_at IS NULL)"),
        ),
    )

    id: Mapped[int] = _id()
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    statement_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    source_module: Mapped[str] = mapped_column(String(24), nullable=False)
    source_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    rate: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    #: None when the source module does not record whether its row is a sample.
    is_sample: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
