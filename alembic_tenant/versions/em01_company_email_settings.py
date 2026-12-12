"""Company email settings: each company's own outgoing mailbox (owner 2026-12-12).

Replaces the shared COMPANY_SMTP_* environment values. One row per company; the password stays in the platform secret
store (credential_ref), never in this table.

Revision ID: em01_company_email_settings
Revises: co01_company_operating_name
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "em01_company_email_settings"
down_revision = "co01_company_operating_name"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenant_company_email_settings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("sender_name", sa.String(255), nullable=True),
        sa.Column("sender_email", sa.String(255), nullable=False),
        sa.Column("smtp_host", sa.String(255), nullable=False),
        sa.Column("smtp_port", sa.Integer(), nullable=False),
        sa.Column("smtp_username", sa.String(255), nullable=False),
        sa.Column("encryption", sa.String(10), nullable=False, server_default="starttls"),
        sa.Column("credential_ref", sa.String(64), nullable=True),
        sa.Column("status", sa.String(12), nullable=False, server_default="NOT_TESTED"),
        sa.Column("last_tested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_test_recipient", sa.String(255), nullable=True),
        sa.Column("last_test_error", sa.Text(), nullable=True),
        sa.Column("updated_by_user_id", sa.String(36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", name="uq_tenant_company_email_settings_tenant"),
        sa.CheckConstraint("status IN ('NOT_TESTED', 'READY', 'FAILED')", name="ck_tenant_company_email_status"),
        sa.CheckConstraint("encryption IN ('starttls', 'ssl', 'none')", name="ck_tenant_company_email_encryption"),
    )
    op.create_index("ix_tenant_company_email_settings_tenant_id", "tenant_company_email_settings", ["tenant_id"])


def downgrade() -> None:
    op.drop_index("ix_tenant_company_email_settings_tenant_id", table_name="tenant_company_email_settings")
    op.drop_table("tenant_company_email_settings")
