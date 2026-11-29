"""Effective-dated trailer unit-number history (mirrors truck_unit_number_history)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKeyConstraint, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TrailerUnitNumberHistory(Base):
    """Every unit number a trailer has had; half-open [effective_from, effective_to)."""

    __tablename__ = "trailer_unit_number_history"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_trailer_unit_number_history_tenant_id_id"),
        ForeignKeyConstraint(
            ["tenant_id", "trailer_id"],
            ["trailers.tenant_id", "trailers.id"],
            name="fk_trailer_unit_number_history_trailer_tenant",
            ondelete="RESTRICT",
        ),
        Index("ix_trailer_unit_number_history_tenant_id", "tenant_id"),
        Index("ix_trailer_unit_number_history_tenant_trailer", "tenant_id", "trailer_id"),
        Index("ix_trailer_unit_number_history_tenant_unit_from", "tenant_id", "unit_number", "effective_from"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    trailer_id: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_number: Mapped[str] = mapped_column(String(50), nullable=False)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    changed_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
