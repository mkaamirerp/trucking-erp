"""Platform admin sessions can be ended on the server (owner 2026-12-15, sign-in hardening).

platform_admins.session_version: every session cookie carries the version it was issued under; logout and password change raise it,
so a copied cookie stops working at once instead of living for 8 hours. Additive; existing rows start at 0 and existing cookies
(which carry no version) are treated as version 0, so nobody is signed out by the migration.

Revision ID: pf06_admin_session_version
Revises: pf05_billing_catalogue_grants
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pf06_admin_session_version"
down_revision = "pf05_billing_catalogue_grants"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("platform_admins", sa.Column("session_version", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("platform_admins", "session_version")
