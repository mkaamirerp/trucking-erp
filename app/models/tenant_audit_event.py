"""Tenant-wide append-only audit events (tenant DB).

This is the canonical audit foundation table. All modules should write audit via
`app.services.audit_events.write_audit_event` (not via bespoke per-router formats).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import sqlalchemy as _sa
from sqlalchemy import BigInteger, DateTime, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        _sa.Index("ix_audit_events_tenant_actor_time", "tenant_id", "actor_user_id", _sa.text("event_at DESC"), _sa.text("id DESC"), postgresql_where=_sa.text("(actor_user_id IS NOT NULL)")),
        _sa.Index("ix_audit_events_tenant_correlation_time", "tenant_id", "correlation_id", _sa.text("event_at DESC"), _sa.text("id DESC"), postgresql_where=_sa.text("(correlation_id IS NOT NULL)")),
        _sa.Index("ix_audit_events_tenant_entity_time", "tenant_id", "entity_type", "entity_id", _sa.text("event_at DESC"), _sa.text("id DESC")),
        _sa.Index("ix_audit_events_tenant_module_time", "tenant_id", "module", _sa.text("event_at DESC"), _sa.text("id DESC")),
        _sa.CheckConstraint("(length((action)::text) > 0)", name="ck_audit_events_action_nonempty"),
        _sa.CheckConstraint("(length((module)::text) > 0)", name="ck_audit_events_module_nonempty"),
        _sa.CheckConstraint("((visibility)::text = ANY (ARRAY[('normal'::character varying)::text, ('sensitive'::character varying)::text, ('admin_sensitive'::character varying)::text, ('finance_sensitive'::character varying)::text]))", name="ck_audit_events_visibility"),
        _sa.CheckConstraint("(length((entity_type)::text) > 0)", name="ck_audit_events_entity_type_nonempty"),
        _sa.CheckConstraint("((source)::text = ANY (ARRAY[('ui'::character varying)::text, ('api'::character varying)::text, ('background_job'::character varying)::text, ('webhook'::character varying)::text, ('import'::character varying)::text, ('system_rule'::character varying)::text]))", name="ck_audit_events_source"),
        _sa.CheckConstraint("((actor_type)::text = ANY (ARRAY[('user'::character varying)::text, ('system'::character varying)::text, ('api'::character varying)::text, ('webhook'::character varying)::text, ('job'::character varying)::text, ('import'::character varying)::text]))", name="ck_audit_events_actor_type"),
        _sa.CheckConstraint("(length((entity_id)::text) > 0)", name="ck_audit_events_entity_id_nonempty"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)

    event_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    actor_type: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    actor_label: Mapped[str | None] = mapped_column(String(128), nullable=True)

    module: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(128), nullable=False)
    entity_label: Mapped[str | None] = mapped_column(String(256), nullable=True)

    action: Mapped[str] = mapped_column(String(64), nullable=False)
    subaction: Mapped[str | None] = mapped_column(String(64), nullable=True)

    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False)

    reason_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reason_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    visibility: Mapped[str] = mapped_column(String(32), nullable=False, server_default="normal")

    changed_fields: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    snapshot_before: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    snapshot_after: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    context_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

