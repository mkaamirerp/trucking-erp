"""Tenant RBAC policy storage (Step 1). Tenant DB only."""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as _sa
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class RbacPolicy(Base):
    __tablename__ = "rbac_policies"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="uq_rbac_policies_tenant_name"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)  # system | custom
    created_by_member_source: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_by_member_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    cells: Mapped[list["RbacPolicyCell"]] = relationship(
        "RbacPolicyCell", back_populates="policy", cascade="all, delete-orphan"
    )


class RbacPolicyCell(Base):
    __tablename__ = "rbac_policy_cells"

    policy_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("rbac_policies.id", ondelete="CASCADE"), primary_key=True
    )
    item_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    value: Mapped[str] = mapped_column(String(8), nullable=False)

    policy: Mapped[RbacPolicy] = relationship("RbacPolicy", back_populates="cells")


class RbacMemberPolicy(Base):
    __tablename__ = "rbac_member_policies"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "member_source",
            "member_id",
            "policy_id",
            name="uq_rbac_member_policies_member_policy",
        ),
        _sa.Index("ix_rbac_member_policies_member", "tenant_id", "member_source", "member_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    member_source: Mapped[str] = mapped_column(String(16), nullable=False)
    member_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    policy_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("rbac_policies.id", ondelete="CASCADE"), nullable=False
    )


class RbacMemberLimit(Base):
    __tablename__ = "rbac_member_limits"
    __table_args__ = (
        _sa.Index("ix_rbac_member_limits_member", "tenant_id", "member_source", "member_id"),
    )

    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    member_source: Mapped[str] = mapped_column(String(16), primary_key=True)
    member_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    item_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    cap: Mapped[str] = mapped_column(String(8), nullable=False)
