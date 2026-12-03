"""A person holds each role once (AGY P1-11); a new role is active by default (owner decision, P1-12).

Revision ID: pr01_person_role_once
Revises: au01_one_audit_trail
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pr01_person_role_once"
down_revision = "au01_one_audit_trail"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_person_roles_tenant_person_role", "person_roles", ["tenant_id", "person_id", "role_code"]
    )
    op.alter_column("person_roles", "is_active", server_default=sa.text("true"))


def downgrade() -> None:
    op.alter_column("person_roles", "is_active", server_default=sa.text("false"))
    op.drop_constraint("uq_person_roles_tenant_person_role", "person_roles", type_="unique")
