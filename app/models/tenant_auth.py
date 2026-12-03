"""Tenant-local authentication (tenant DB only). Not imported into platform Alembic metadata."""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as _sa
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

WORKSPACE_STATUS_INVITED = "invited"
WORKSPACE_STATUS_ACTIVE = "active"
WORKSPACE_STATUS_SUSPENDED = "suspended"


class TenantUser(Base):
    """One login row per person per company; workspace access role/status live on this row."""

    __tablename__ = "tenant_users"
    __table_args__ = (
        UniqueConstraint("tenant_id", "email_norm", name="uq_tenant_users_tenant_email_norm"),
        UniqueConstraint("person_id", name="uq_tenant_users_person_id"),
        Index("ix_tenant_users_tenant_id", "tenant_id"),
        Index("ix_tenant_users_tenant_workspace_status", "tenant_id", "workspace_status"),
        _sa.Index("ix_tenant_users_tenant_id_email", "tenant_id", "email_norm"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    email_norm: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    password_reset_token_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    password_reset_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    session_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="ACTIVE")
    workspace_status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=WORKSPACE_STATUS_INVITED, default=WORKSPACE_STATUS_INVITED
    )
    workspace_role: Mapped[str] = mapped_column(String(50), nullable=False, server_default="TENANT_MEMBER")
    theme: Mapped[str] = mapped_column(String(20), nullable=False, server_default="dark")
    #: Identity master: every login belongs to exactly one person (docs/auth/TENANT_IDENTITY_MODEL.md).
    person_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("people.id", name="fk_tenant_users_person_id", ondelete="RESTRICT"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class TenantUserInvite(Base):
    __tablename__ = "tenant_user_invites"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_tenant_user_invites_token_hash"),
        
        _sa.Index("ix_tenant_user_invites_tu", "tenant_id", "tenant_user_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    tenant_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("tenant_users.id", ondelete="CASCADE"), nullable=False
    )
    inviter_tenant_user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
