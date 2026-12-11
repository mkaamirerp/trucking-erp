"""The company's own profile, stored in the company database (one row)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class CompanyProfile(Base):
    __tablename__ = "company_profile"
    __table_args__ = (UniqueConstraint("tenant_id", name="uq_company_profile_tenant_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    legal_name: Mapped[str] = mapped_column(String(255), nullable=False)
    #: "DBA" name, printed after the legal name on agreements when set.
    operating_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address_street: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address_city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    address_region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    address_postal: Mapped[str | None] = mapped_column(String(20), nullable=True)
    address_country: Mapped[str | None] = mapped_column(String(2), nullable=True)
    company_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    company_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    usdot_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    mc_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    cvor_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    operator_license: Mapped[str | None] = mapped_column(String(100), nullable=True)
    hst_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    w9_storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    w9_original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    setup_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
