"""Tenant-scoped token for invite links to person_applications (no platform DB)."""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as _sa
from sqlalchemy import BigInteger, DateTime, ForeignKeyConstraint, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class ApplicationAccessToken(Base):
    __tablename__ = "application_access_tokens"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "application_id"],
            ["person_applications.tenant_id", "person_applications.id"],
            name="fk_application_access_tokens_tenant_app_to_applications",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "agreement_id"],
            ["compensation_agreements.tenant_id", "compensation_agreements.id"],
            name="fk_application_access_tokens_tenant_agreement",
            ondelete="RESTRICT",
        ),
        Index("ix_application_access_tokens_tenant_application_id", "tenant_id", "application_id"),
        Index("ix_application_access_tokens_token", "token", unique=True),
        Index("ix_application_access_tokens_token_hash", "token_hash", unique=True),
        _sa.UniqueConstraint("tenant_id", "id", name="uq_application_access_tokens_tenant_id_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    # Exactly one subject by purpose (DB CHECK): purpose 'agreement' -> agreement_id (the exact version); others -> application_id.
    application_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    agreement_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    token: Mapped[str | None] = mapped_column(String(64), nullable=True)
    token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False, server_default="invite")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    application: Mapped["PersonApplication | None"] = relationship(
        "PersonApplication",
        back_populates="access_tokens",
    )
