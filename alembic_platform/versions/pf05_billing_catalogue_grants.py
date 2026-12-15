"""Billing catalogue and grants (owner 2026-12-15): prices and trial length are set on Platform, never in code; Demo gets an
explicit internal non-billable grant tied to its company id.

platform_catalogue_versions   one row per catalogue version: DRAFT -> PUBLISHED -> RETIRED; trial_days lives here.
platform_catalogue_prices     one price line per package in a version (amounts in cents, CAD).
platform_subscription_grants  dated, reasoned, revocable grants on a company id (INTERNAL_NON_BILLABLE for now).
platform_billing_audit_events append-only audit of every catalogue and grant action.
platform_subscriptions.catalogue_version_id  the version in force when the trial started (snapshot of terms).
Additive only; no existing row is changed.

Revision ID: pf05_billing_catalogue_grants
Revises: pf04_sub_package_trial_start
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pf05_billing_catalogue_grants"
down_revision = "pf04_sub_package_trial_start"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platform_catalogue_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("trial_days", sa.Integer(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_by", sa.String(255), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("publish_reason", sa.Text(), nullable=True),
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("version_no", name="uq_platform_catalogue_versions_version_no"),
        sa.CheckConstraint("status in ('DRAFT','PUBLISHED','RETIRED')", name="ck_platform_catalogue_versions_status"),
        sa.CheckConstraint("trial_days between 1 and 90", name="ck_platform_catalogue_versions_trial_days"),
    )
    # at most one PUBLISHED version at any time
    op.create_index("uq_platform_catalogue_versions_one_published", "platform_catalogue_versions", ["status"], unique=True,
                    postgresql_where=sa.text("status = 'PUBLISHED'"))
    op.create_table(
        "platform_catalogue_prices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version_id", sa.Integer(), sa.ForeignKey("platform_catalogue_versions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("package_code", sa.String(30), nullable=False),
        sa.Column("offered", sa.Boolean(), nullable=False),
        sa.Column("monthly_cents", sa.Integer(), nullable=True),
        sa.Column("annual_cents", sa.Integer(), nullable=True),
        sa.Column("included_units", sa.Integer(), nullable=False),
        sa.Column("included_seats", sa.Integer(), nullable=False),
        sa.Column("extra_unit_cents", sa.Integer(), nullable=True),
        sa.Column("extra_seat_cents", sa.Integer(), nullable=True),
        sa.UniqueConstraint("version_id", "package_code", name="uq_platform_catalogue_prices_version_package"),
        sa.CheckConstraint("coalesce(monthly_cents,0) >= 0 and coalesce(annual_cents,0) >= 0 and coalesce(extra_unit_cents,0) >= 0 "
                           "and coalesce(extra_seat_cents,0) >= 0 and included_units >= 0 and included_seats >= 0",
                           name="ck_platform_catalogue_prices_not_negative"),
    )
    op.create_table(
        "platform_subscription_grants",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.BigInteger(), sa.ForeignKey("platform_tenants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("review_by", sa.Date(), nullable=False),
        sa.Column("granted_by", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by", sa.String(255), nullable=True),
        sa.Column("revoke_reason", sa.Text(), nullable=True),
        sa.CheckConstraint("kind in ('INTERNAL_NON_BILLABLE')", name="ck_platform_subscription_grants_kind"),
    )
    op.create_index("ix_platform_subscription_grants_tenant_id", "platform_subscription_grants", ["tenant_id"])
    op.create_table(
        "platform_billing_audit_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("subject", sa.String(40), nullable=False),
        sa.Column("subject_id", sa.BigInteger(), nullable=True),
        sa.Column("tenant_id", sa.BigInteger(), nullable=True),
        sa.Column("actor", sa.String(255), nullable=False),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_platform_billing_audit_events_created_at", "platform_billing_audit_events", ["created_at"])
    op.add_column("platform_subscriptions", sa.Column("catalogue_version_id", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("platform_subscriptions", "catalogue_version_id")
    op.drop_index("ix_platform_billing_audit_events_created_at", table_name="platform_billing_audit_events")
    op.drop_table("platform_billing_audit_events")
    op.drop_index("ix_platform_subscription_grants_tenant_id", table_name="platform_subscription_grants")
    op.drop_table("platform_subscription_grants")
    op.drop_table("platform_catalogue_prices")
    op.drop_index("uq_platform_catalogue_versions_one_published", table_name="platform_catalogue_versions")
    op.drop_table("platform_catalogue_versions")
