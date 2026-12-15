"""Subscription groundwork (owner 2026-12-15): keep the package chosen at signup and the real trial start.

package_code: FREE_TRIAL | BASIC | PRO | ENTERPRISE as chosen at signup (intent only; status stays TRIAL_ACTIVE until billing exists).
trial_started_at: when the company was actually created (provisioning succeeded). Existing rows stay NULL: their original
trial_ends_at is preserved, never recomputed. Additive and nullable; no data is changed.

Revision ID: pf04_sub_package_trial_start
Revises: pf03_signup_attempt_revocations
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pf04_sub_package_trial_start"
down_revision = "pf03_signup_attempt_revocations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("platform_subscriptions", sa.Column("package_code", sa.String(30), nullable=True))
    op.add_column("platform_subscriptions", sa.Column("trial_started_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("platform_subscriptions", "trial_started_at")
    op.drop_column("platform_subscriptions", "package_code")
