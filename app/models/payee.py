from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import sqlalchemy as _sa
import sqlalchemy.dialects.postgresql  # noqa: F401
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
    PayeeType,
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
        _sa.UniqueConstraint("tenant_id", "id", name="uq_payees_tenant_id_id"),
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
    business_number: Mapped[str | None] = mapped_column(Text, nullable=True)
    hst_number: Mapped[str | None] = mapped_column(Text, nullable=True)
    tax_id_last4: Mapped[str | None] = mapped_column(CHAR(length=4), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, server_default="now()"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, server_default="now()"
    )


class CompensationProfile(Base):
    __tablename__ = "compensation_profiles"
    __table_args__ = (
        _sa.Index("uq_compensation_profiles_one_open_version", "tenant_id", "payee_id", unique=True, postgresql_where=_sa.text("(effective_to IS NULL)")),
        _sa.UniqueConstraint("tenant_id", "payee_id", "effective_from", name="uq_compensation_profiles_payee_effective_from"),
        _sa.ForeignKeyConstraint(["tenant_id", "payee_id"], ["payees.tenant_id", "payees.id"], name="fk_compensation_profiles_tenant_payee", ondelete="RESTRICT"),
        _sa.CheckConstraint("((dispatch_fee_rate >= (0)::numeric) AND (dispatch_fee_rate <= (1)::numeric))", name="ck_compensation_profiles_dispatch_fee_rate_fraction"),
        _sa.CheckConstraint("((cpm_loaded IS NULL) OR (cpm_loaded > (0)::numeric))", name="ck_compensation_profiles_cpm_loaded_positive"),
        _sa.CheckConstraint("((effective_to IS NULL) OR (effective_to >= effective_from))", name="ck_compensation_profiles_effective_range"),
        _sa.CheckConstraint("((percent_rate IS NULL) OR ((percent_rate > (0)::numeric) AND (percent_rate <= (1)::numeric)))", name="ck_compensation_profiles_percent_rate_fraction"),
        _sa.CheckConstraint("currency IN ('CAD', 'USD')", name="ck_compensation_profiles_currency_iso"),
        _sa.CheckConstraint("((cpm_empty IS NULL) OR (cpm_empty >= (0)::numeric))", name="ck_compensation_profiles_cpm_empty_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    payee_id: Mapped[int] = mapped_column(
        Integer, nullable=False, index=True
    )

    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    worker_type_snapshot: Mapped[WorkerType] = mapped_column(
        SAEnum(WorkerType, name="worker_type", native_enum=True), nullable=False
    )
    gross_calc_type: Mapped[GrossCalcType] = mapped_column(
        SAEnum(GrossCalcType, name="gross_calc_type", native_enum=True), nullable=False
    )

    # What was agreed on the hiring compensation step beyond the calculation fields (not read by Payroll yet).
    agreed_terms: Mapped[dict | None] = mapped_column(_sa.dialects.postgresql.JSONB(none_as_null=True), nullable=True)
    #: ISO pay currency of the rates below; None on agreements made before it was recorded.
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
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
