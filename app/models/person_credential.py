"""Person credentials list (licences and certificates)."""

from __future__ import annotations

from datetime import date, datetime

import sqlalchemy as _sa
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

CREDENTIAL_TYPE_CDL = "CDL"
CREDENTIAL_TYPE_CDL_TEMPORARY = "CDL_TEMPORARY"
CREDENTIAL_TYPE_DOT_MEDICAL = "DOT_MEDICAL_CARD"
CREDENTIAL_TYPE_MECHANIC = "MECHANIC_CERT"
CREDENTIAL_TYPE_FORKLIFT = "FORKLIFT"
CREDENTIAL_TYPE_TDG = "TDG"
CREDENTIAL_TYPE_OTHER = "OTHER"

CREDENTIAL_TYPES = frozenset(
    {
        CREDENTIAL_TYPE_CDL,
        CREDENTIAL_TYPE_CDL_TEMPORARY,
        CREDENTIAL_TYPE_DOT_MEDICAL,
        CREDENTIAL_TYPE_MECHANIC,
        CREDENTIAL_TYPE_FORKLIFT,
        CREDENTIAL_TYPE_TDG,
        CREDENTIAL_TYPE_OTHER,
    }
)


class PersonCredential(Base):
    __tablename__ = "person_credentials"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "person_id"],
            ["people.tenant_id", "people.id"],
            name="fk_person_credentials_tenant_person_to_people",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "credential_type IN ('CDL', 'CDL_TEMPORARY', 'DOT_MEDICAL_CARD', 'MECHANIC_CERT', 'FORKLIFT', 'TDG', 'OTHER')",
            name="ck_person_credentials_credential_type",
        ),
        CheckConstraint("(verified_at IS NULL) = (verified_by_user_id IS NULL)", name="ck_person_credentials_verification_pair"),
        _sa.Index("uq_person_credentials_one_current_cdl_temporary", "tenant_id", "person_id", unique=True, postgresql_where=_sa.text("(((credential_type)::text = 'CDL_TEMPORARY'::text) AND is_current)")),
        Index("ix_person_credentials_tenant_person", "tenant_id", "person_id"),
        _sa.Index("uq_person_credentials_no_dup_current", "tenant_id", "credential_type", _sa.text("upper(btrim(number::text))"), _sa.text("upper(btrim(COALESCE(region, ''::character varying)::text))"), _sa.text("upper(btrim(COALESCE(country, ''::character varying)::text))"), unique=True, postgresql_where=_sa.text("(is_current AND (number IS NOT NULL))")),
        _sa.Index("uq_person_credentials_one_current_cdl", "tenant_id", "person_id", unique=True, postgresql_where=_sa.text("(((credential_type)::text = 'CDL'::text) AND is_current)")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    person_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    credential_type: Mapped[str] = mapped_column(String(30), nullable=False)
    number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    class_: Mapped[str | None] = mapped_column("class", String(20), nullable=True)
    region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str | None] = mapped_column(String(10), nullable=True)
    endorsements: Mapped[str | None] = mapped_column(Text, nullable=True)
    restrictions: Mapped[str | None] = mapped_column(Text, nullable=True)
    conditions: Mapped[str | None] = mapped_column(Text, nullable=True)
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    #: Verification evidence (temporary licence): who verified, when, and the stored document it was verified from.
    verified_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Foreign key to people_documents.id is created by migration tl11 (not declared here: model import order).
    evidence_document_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
