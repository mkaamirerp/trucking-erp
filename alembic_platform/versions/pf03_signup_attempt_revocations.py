"""Cancelled signup attempts (owner approval 2026-12-14): hashed attempt identifiers with an expiry.

The pre-OTP signup keeps no state (signed link + cookies). Cancelling must make the emailed link, the continuation cookie and the
signup draft of THAT attempt unusable, so the attempt id is recorded here until the longest link would have expired anyway.
Only a SHA-256 of a random attempt id is stored (no email, no name, no company); expired rows are deleted by the next cancel.

Revision ID: pf03_signup_attempt_revocations
Revises: pf02_tax_form_templates
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pf03_signup_attempt_revocations"
down_revision = "pf02_tax_form_templates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "signup_attempt_revocations",
        sa.Column("attempt_hash", sa.String(64), primary_key=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_signup_attempt_revocations_expires_at", "signup_attempt_revocations", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_signup_attempt_revocations_expires_at", table_name="signup_attempt_revocations")
    op.drop_table("signup_attempt_revocations")
