from __future__ import annotations

from datetime import datetime
from typing import Any

import sqlalchemy as _sa
from sqlalchemy import BigInteger, DateTime, ForeignKeyConstraint, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PeopleHirePacket(Base):
    """Immutable hire snapshot at approval — People module only (no FK to person_applications)."""

    __tablename__ = "people_hire_packets"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "person_id"],
            ["people.tenant_id", "people.id"],
            name="fk_people_hire_packets_person",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "tenant_id",
            "source_application_id",
            name="uq_people_hire_packets_tenant_source_application",
        ),
        _sa.Index("ix_people_hire_packets_tenant_person", "tenant_id", "person_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    person_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    source_application_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    application_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    requested_role_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    packet: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
