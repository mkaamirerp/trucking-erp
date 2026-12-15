"""Platform admin (control-plane) model. Separate from tenant auth."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class PlatformAdmin(Base):
    """
    Dedicated platform admin table. Control-plane auth only.
    Do not use tenant membership or tenant roles for platform admin.
    """

    __tablename__ = "platform_admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    platform_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("platform_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    is_super_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    # pf06: raised by logout and password change; a session cookie is valid only for the version it was issued under
    session_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    created_by_admin_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("platform_admins.id", ondelete="SET NULL"), nullable=True, index=True
    )

    platform_user = relationship("PlatformUser", backref="platform_admin_record", foreign_keys=[platform_user_id])


class PlatformAdminLoginChallenge(Base):
    """One emailed sign-in code for a platform admin whose password was just verified. Only the code hash is stored."""

    __tablename__ = "platform_admin_login_challenges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    admin_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("platform_admins.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PlatformAdminLoginFailStreak(Base):
    """Failed-password streak per email fingerprint (no FK: unknown emails count too)."""

    __tablename__ = "platform_admin_login_fail_streaks"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    email_fingerprint: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    streak_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    window_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class PlatformAdminAuthEvent(Base):
    """Append-only platform admin sign-in audit. Never stores passwords or codes; the application never updates or deletes rows."""

    __tablename__ = "platform_admin_auth_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    event: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    admin_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    email_fingerprint: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
