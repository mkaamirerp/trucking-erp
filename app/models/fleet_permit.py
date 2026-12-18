"""Permits & Compliance: one row per document type per truck/trailer (owner 2026-12-18).

The expiry date lives here; the file (if any) is a fleet_documents row with doc_type ``permit_<id>``.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class FleetPermit(Base):
    __tablename__ = "fleet_permits"
    __table_args__ = (
        UniqueConstraint("tenant_id", "entity_type", "entity_id", "permit_type", name="uq_fleet_permits_unit_type"),
        Index("ix_fleet_permits_tenant_id", "tenant_id"),
        Index("ix_fleet_permits_entity", "entity_type", "entity_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(20), nullable=False)  # 'truck' | 'trailer'
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    permit_type: Mapped[str] = mapped_column(String(100), nullable=False)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
