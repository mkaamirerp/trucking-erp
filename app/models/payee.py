from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CHAR,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
    UniqueConstraint,
    Enum as SAEnum,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import (
    GrossCalcType,
    OverrideType,
    PayDocumentType,
    PayeeType,
    Responsibility,
    SettlementFrequency,
    WorkerType,
)


class Payee(Base):
    __tablename__ = "payees"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "person_id"],
            ["people.tenant_id", "people.id"],
            name="fk_payees_tenant_person_to_people",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_payees_tenant_person_id",
            "tenant_id",
            "person_id",
            unique=True,
            postgresql_where=text("person_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    payee_type: Mapped[PayeeType] = mapped_column(SAEnum(PayeeType, name="payee_type", native_enum=True), nullable=False)
    worker_type: Mapped[WorkerType] = mapped_column(SAEnum(WorkerType, name="worker_type", native_enum=True), nullable=False)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    #: People link (role-neutral payee lookup); drivers.payee_id remains for legacy readers.
    person_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")

    carrier_mc_number: Mapped[str | None] = mapped_column(Text, nullable=True)
    carrier_dot_number: Mapped[str | None] = mapped_column(Text, nullable=True)
    incorporation_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    tax_id_last4: Mapped[str | None] = mapped_column(CHAR(length=4), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, server_default="now()"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, server_default="now()"
    )


class CompensationProfile(Base):
    __tablename__ = "compensation_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    payee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("payees.id", ondelete="CASCADE"), nullable=False, index=True
    )

    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    worker_type_snapshot: Mapped[WorkerType] = mapped_column(
        SAEnum(WorkerType, name="worker_type", native_enum=True), nullable=False
    )
    gross_calc_type: Mapped[GrossCalcType] = mapped_column(
        SAEnum(GrossCalcType, name="gross_calc_type", native_enum=True), nullable=False
    )

    percent_rate: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    cpm_loaded: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    cpm_empty: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    hourly_rate: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    salary_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    flat_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)

    dispatch_fee_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    dispatch_fee_rate: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False, default=0, server_default="0.0000")
    dispatch_fee_basis: Mapped[str] = mapped_column(Text, nullable=False, default="GROSS", server_default="GROSS")

    settlement_frequency: Mapped[SettlementFrequency] = mapped_column(
        SAEnum(SettlementFrequency, name="settlement_frequency", native_enum=True),
        nullable=False,
        default=SettlementFrequency.BIWEEKLY,
        server_default=SettlementFrequency.BIWEEKLY.value,
    )
    allow_negative_settlement: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")

    participates_in_fuel_discount_program: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, server_default="now()"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, server_default="now()"
    )


class ChargeCategory(Base):
    __tablename__ = "charge_categories"
    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_charge_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    default_responsibility: Mapped[Responsibility] = mapped_column(
        SAEnum(Responsibility, name="responsibility", native_enum=True),
        nullable=False,
        default=Responsibility.WORKER,
        server_default=Responsibility.WORKER.value,
    )
    requires_document: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, server_default="now()"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, server_default="now()"
    )


class PayRunOverride(Base):
    __tablename__ = "pay_run_overrides"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    pay_run_id: Mapped[int] = mapped_column(Integer, ForeignKey("pay_runs.id", ondelete="CASCADE"), nullable=False)
    override_type: Mapped[OverrideType] = mapped_column(
        SAEnum(OverrideType, name="override_type", native_enum=True), nullable=False
    )
    before_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    after_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, server_default="now()"
    )


class PayDocument(Base):
    __tablename__ = "pay_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    pay_run_id: Mapped[int] = mapped_column(Integer, ForeignKey("pay_runs.id", ondelete="CASCADE"), nullable=False)
    payee_id: Mapped[int] = mapped_column(Integer, ForeignKey("payees.id", ondelete="RESTRICT"), nullable=False)
    document_type: Mapped[PayDocumentType] = mapped_column(
        SAEnum(PayDocumentType, name="pay_document_type", native_enum=True), nullable=False
    )
    file_storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    sha256: Mapped[str | None] = mapped_column(Text, nullable=True)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, server_default="now()"
    )
    generated_by: Mapped[int | None] = mapped_column(Integer, nullable=True)


class PayoutRail(Base):
    __tablename__ = "payout_rails"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    supports_connector: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")


class PayeePayoutPreference(Base):
    __tablename__ = "payee_payout_preferences"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    payee_id: Mapped[int] = mapped_column(Integer, ForeignKey("payees.id", ondelete="CASCADE"), nullable=False, index=True)
    payout_rail_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("payout_rails.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    label: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, server_default="now()"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, server_default="now()"
    )
