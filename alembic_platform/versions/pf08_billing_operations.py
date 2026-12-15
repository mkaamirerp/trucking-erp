"""Billing operations (owner 2026-12-15: a complete manual product): credit notes, cancel at period end, tax label, billing settings,
and a log of every customer email so reminders are sent once.

platform_credit_notes      a credit against one open invoice (service concession, waiver). Never edited. Numbers from platform_credit_note_no_seq.
platform_billing_notices   one row per customer email attempt; dedupe_key is unique so a reminder is never sent twice.
platform_billing_settings  single row: automatic invoicing on/off, days before the period ends, default payment terms, customer emails on/off.
platform_subscriptions     + cancel_at (access ends on this date; the daily job then marks the subscription CANCELLED).
platform_subscription_terms, platform_invoices + tax_label (for example "HST 13% (ON)"), printed on the invoice.
Additive only. Automatic invoicing and emails start OFF.

Revision ID: pf08_billing_operations
Revises: pf07_manual_billing
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pf08_billing_operations"
down_revision = "pf07_manual_billing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SEQUENCE platform_credit_note_no_seq START 1")
    op.create_table(
        "platform_credit_notes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("credit_no", sa.String(30), nullable=False),
        sa.Column("tenant_id", sa.BigInteger(), sa.ForeignKey("platform_tenants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("platform_invoices.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_by", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("credit_no", name="uq_platform_credit_notes_no"),
        sa.CheckConstraint("amount_cents > 0", name="ck_platform_credit_notes_positive"),
    )
    op.create_index("ix_platform_credit_notes_invoice_id", "platform_credit_notes", ["invoice_id"])
    op.create_table(
        "platform_billing_notices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.BigInteger(), sa.ForeignKey("platform_tenants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("platform_invoices.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("dedupe_key", sa.String(120), nullable=False),
        sa.Column("sent_to", sa.String(254), nullable=False),
        sa.Column("subject", sa.String(300), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("dedupe_key", name="uq_platform_billing_notices_dedupe"),
        sa.CheckConstraint("status in ('SENT','FAILED')", name="ck_platform_billing_notices_status"),
    )
    op.create_index("ix_platform_billing_notices_tenant_id", "platform_billing_notices", ["tenant_id", "id"])
    op.create_table(
        "platform_billing_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("auto_invoice", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("invoice_lead_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("default_due_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("emails_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("updated_by", sa.String(255), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_platform_billing_settings_single"),
        sa.CheckConstraint("invoice_lead_days between 0 and 30 and default_due_days between 0 and 60", name="ck_platform_billing_settings_ranges"),
    )
    op.add_column("platform_subscriptions", sa.Column("cancel_at", sa.Date(), nullable=True))
    op.add_column("platform_subscription_terms", sa.Column("tax_label", sa.String(40), nullable=True))
    op.add_column("platform_invoices", sa.Column("tax_label", sa.String(40), nullable=True))


def downgrade() -> None:
    op.drop_column("platform_invoices", "tax_label")
    op.drop_column("platform_subscription_terms", "tax_label")
    op.drop_column("platform_subscriptions", "cancel_at")
    op.drop_table("platform_billing_settings")
    op.drop_index("ix_platform_billing_notices_tenant_id", table_name="platform_billing_notices")
    op.drop_table("platform_billing_notices")
    op.drop_index("ix_platform_credit_notes_invoice_id", table_name="platform_credit_notes")
    op.drop_table("platform_credit_notes")
    op.execute("DROP SEQUENCE platform_credit_note_no_seq")
