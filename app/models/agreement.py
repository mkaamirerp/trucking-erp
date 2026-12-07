"""Agreement database (slice 3, owner approval 2026-12-07; Onboarding MASTER §7).

compensation_agreements (one row = one version, terms frozen at send), agreement_signatures (append-only signed
evidence), payee_bank_accounts (encrypted, effective-dated, history kept) and person_tax_claims (structured TD1 amounts,
effective-dated, evidence kept). The database enforces immutability with triggers (migration ag01_agreement_tables);
these models mirror the schema for the services that come in later slices.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as _sa
from sqlalchemy import BigInteger, Date, DateTime, ForeignKeyConstraint, Identity, Index, Integer, Numeric, SmallInteger, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

AGREEMENT_KINDS = frozenset({"initial_hire", "compensation_change"})
AGREEMENT_STATUSES = frozenset({"draft", "sent", "accepted", "declined", "withdrawn", "expired", "superseded"})


class CompensationAgreement(Base):
    __tablename__ = "compensation_agreements"
    __table_args__ = (
        _sa.UniqueConstraint("tenant_id", "id", name="uq_compensation_agreements_tenant_id_id"),
        ForeignKeyConstraint(["tenant_id", "supersedes_agreement_id"], ["compensation_agreements.tenant_id", "compensation_agreements.id"],
                             name="fk_compensation_agreements_tenant_supersedes", ondelete="RESTRICT"),
        ForeignKeyConstraint(["tenant_id", "application_id"], ["person_applications.tenant_id", "person_applications.id"],
                             name="fk_compensation_agreements_tenant_application", ondelete="RESTRICT"),
        ForeignKeyConstraint(["tenant_id", "person_id"], ["people.tenant_id", "people.id"],
                             name="fk_compensation_agreements_tenant_person", ondelete="RESTRICT"),
        ForeignKeyConstraint(["applied_profile_id"], ["compensation_profiles.id"],
                             name="fk_compensation_agreements_applied_profile", ondelete="RESTRICT"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=False), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    agreement_no: Mapped[int] = mapped_column(Integer, nullable=False)
    supersedes_agreement_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    application_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    person_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="draft")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_by_user_id: Mapped[int | None] = mapped_column(Integer)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdrawn_by_user_id: Mapped[int | None] = mapped_column(Integer)
    withdraw_reason: Mapped[str | None] = mapped_column(Text)
    declined_reason: Mapped[str | None] = mapped_column(Text)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    idempotency_key: Mapped[str | None] = mapped_column(String(80))
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    applied_profile_id: Mapped[int | None] = mapped_column(Integer)
    terms_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    terms_sha256: Mapped[str | None] = mapped_column(String(64))
    effective_from: Mapped[date | None] = mapped_column(Date)
    template_code: Mapped[str | None] = mapped_column(String(40))
    template_version: Mapped[str | None] = mapped_column(String(20))
    template_sha256: Mapped[str | None] = mapped_column(String(64))
    unsigned_pdf_key: Mapped[str | None] = mapped_column(Text)
    unsigned_pdf_sha256: Mapped[str | None] = mapped_column(String(64))
    signed_pdf_key: Mapped[str | None] = mapped_column(Text)
    signed_pdf_sha256: Mapped[str | None] = mapped_column(String(64))
    email_status: Mapped[str] = mapped_column(String(10), nullable=False, server_default="pending")
    email_attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    last_email_error: Mapped[str | None] = mapped_column(Text)
    last_email_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_user_id: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AgreementSignature(Base):
    __tablename__ = "agreement_signatures"
    __table_args__ = (
        _sa.UniqueConstraint("tenant_id", "id", name="uq_agreement_signatures_tenant_id_id"),
        _sa.UniqueConstraint("tenant_id", "agreement_id", name="uq_agreement_signatures_one_per_agreement"),
        ForeignKeyConstraint(["tenant_id", "agreement_id"], ["compensation_agreements.tenant_id", "compensation_agreements.id"],
                             name="fk_agreement_signatures_tenant_agreement", ondelete="RESTRICT"),
        ForeignKeyConstraint(["tenant_id", "access_token_id"], ["application_access_tokens.tenant_id", "application_access_tokens.id"],
                             name="fk_agreement_signatures_tenant_token", ondelete="RESTRICT"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=False), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    agreement_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    access_token_id: Mapped[int | None] = mapped_column(BigInteger)
    signer_name: Mapped[str] = mapped_column(String(200), nullable=False)
    method: Mapped[str] = mapped_column(String(8), nullable=False)
    drawn_signature_key: Mapped[str | None] = mapped_column(Text)
    drawn_signature_sha256: Mapped[str | None] = mapped_column(String(64))
    consent_text_version: Mapped[str] = mapped_column(String(40), nullable=False)
    consent_text_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    signed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(Text)
    presented_pdf_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    signed_pdf_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class PayeeBankAccount(Base):
    """Encrypted direct-deposit account, effective-dated. Full number only in ``account_encrypted`` (never in API/audit)."""

    __tablename__ = "payee_bank_accounts"
    __table_args__ = (
        _sa.UniqueConstraint("tenant_id", "id", name="uq_payee_bank_accounts_tenant_id_id"),
        ForeignKeyConstraint(["tenant_id", "payee_id"], ["payees.tenant_id", "payees.id"],
                             name="fk_payee_bank_accounts_tenant_payee", ondelete="RESTRICT"),
        ForeignKeyConstraint(["tenant_id", "application_id"], ["person_applications.tenant_id", "person_applications.id"],
                             name="fk_payee_bank_accounts_tenant_application", ondelete="RESTRICT"),
        ForeignKeyConstraint(["tenant_id", "replaced_by_id"], ["payee_bank_accounts.tenant_id", "payee_bank_accounts.id"],
                             name="fk_payee_bank_accounts_tenant_replaced_by", ondelete="RESTRICT"),
        ForeignKeyConstraint(["void_cheque_document_id"], ["people_documents.id"],
                             name="fk_payee_bank_accounts_void_cheque_document", ondelete="RESTRICT"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=False), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    payee_id: Mapped[int | None] = mapped_column(Integer)
    application_id: Mapped[int | None] = mapped_column(BigInteger)
    account_holder_name: Mapped[str] = mapped_column(String(200), nullable=False)
    account_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    account_last4: Mapped[str] = mapped_column(String(4), nullable=False)
    key_version: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="1")
    status: Mapped[str] = mapped_column(String(10), nullable=False, server_default="active")
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    replaced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaced_by_id: Mapped[int | None] = mapped_column(BigInteger)
    void_cheque_document_id: Mapped[int | None] = mapped_column(Integer)
    captured_by: Mapped[str] = mapped_column(String(16), nullable=False)
    created_by_user_id: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class PersonTaxClaim(Base):
    """One signed TD1 declaration (federal or province/territory) for a tax year and effective date."""

    __tablename__ = "person_tax_claims"
    __table_args__ = (
        _sa.UniqueConstraint("tenant_id", "id", name="uq_person_tax_claims_tenant_id_id"),
        ForeignKeyConstraint(["tenant_id", "person_id"], ["people.tenant_id", "people.id"],
                             name="fk_person_tax_claims_tenant_person", ondelete="RESTRICT"),
        ForeignKeyConstraint(["tenant_id", "application_id"], ["person_applications.tenant_id", "person_applications.id"],
                             name="fk_person_tax_claims_tenant_application", ondelete="RESTRICT"),
        ForeignKeyConstraint(["tenant_id", "superseded_by_id"], ["person_tax_claims.tenant_id", "person_tax_claims.id"],
                             name="fk_person_tax_claims_tenant_superseded_by", ondelete="RESTRICT"),
        ForeignKeyConstraint(["source_document_id"], ["people_documents.id"],
                             name="fk_person_tax_claims_source_document", ondelete="RESTRICT"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=False), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    person_id: Mapped[int | None] = mapped_column(BigInteger)
    application_id: Mapped[int | None] = mapped_column(BigInteger)
    jurisdiction: Mapped[str] = mapped_column(String(3), nullable=False)
    tax_year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_claim_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    verification_status: Mapped[str] = mapped_column(String(12), nullable=False, server_default="unverified")
    amount_source: Mapped[str | None] = mapped_column(String(16))
    form_kind: Mapped[str] = mapped_column(String(8), nullable=False)
    submitted_via: Mapped[str] = mapped_column(String(16), nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    employee_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_document_id: Mapped[int | None] = mapped_column(Integer)
    source_application_document_key: Mapped[str | None] = mapped_column(Text)
    source_form_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    template_form_code: Mapped[str | None] = mapped_column(String(20))
    template_revision: Mapped[str | None] = mapped_column(String(40))
    template_year: Mapped[int | None] = mapped_column(SmallInteger)
    template_jurisdiction: Mapped[str | None] = mapped_column(String(3))
    template_sha256: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(10), nullable=False, server_default="current")
    superseded_by_id: Mapped[int | None] = mapped_column(BigInteger)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
