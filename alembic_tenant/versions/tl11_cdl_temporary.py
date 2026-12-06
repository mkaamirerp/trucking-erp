"""Temporary driving licence as a person_credentials type (owner approval 2026-12-07).

A valid, verified temporary paper licence can satisfy the driving-authorization requirement while the permanent licence
is expired or on its way. The permanent CDL row is untouched; one current CDL_TEMPORARY per person; verification evidence
(who, when, which document) is recorded on the row. Driving authorization itself is derived in code, never stored.

Revision ID: tl11_cdl_temporary
Revises: tl10_pay_run_bank_rate
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "tl11_cdl_temporary"
down_revision = "tl10_pay_run_bank_rate"
branch_labels = None
depends_on = None

OLD = "credential_type IN ('CDL', 'DOT_MEDICAL_CARD', 'MECHANIC_CERT', 'FORKLIFT', 'TDG', 'OTHER')"
NEW = "credential_type IN ('CDL', 'CDL_TEMPORARY', 'DOT_MEDICAL_CARD', 'MECHANIC_CERT', 'FORKLIFT', 'TDG', 'OTHER')"


def upgrade() -> None:
    op.drop_constraint("ck_person_credentials_credential_type", "person_credentials", type_="check")
    op.create_check_constraint("ck_person_credentials_credential_type", "person_credentials", NEW)
    op.add_column("person_credentials", sa.Column("verified_by_user_id", sa.Integer(), nullable=True))
    op.add_column("person_credentials", sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("person_credentials", sa.Column("evidence_document_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_person_credentials_evidence_document", "person_credentials", "people_documents",
        ["evidence_document_id"], ["id"], ondelete="RESTRICT",
    )
    op.create_index(
        "uq_person_credentials_one_current_cdl_temporary", "person_credentials", ["tenant_id", "person_id"],
        unique=True, postgresql_where=sa.text("credential_type = 'CDL_TEMPORARY' AND is_current"),
    )
    op.create_check_constraint(
        "ck_person_credentials_verification_pair", "person_credentials",
        "(verified_at IS NULL) = (verified_by_user_id IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_person_credentials_verification_pair", "person_credentials", type_="check")
    op.drop_index("uq_person_credentials_one_current_cdl_temporary", table_name="person_credentials")
    op.drop_constraint("fk_person_credentials_evidence_document", "person_credentials", type_="foreignkey")
    op.drop_column("person_credentials", "evidence_document_id")
    op.drop_column("person_credentials", "verified_at")
    op.drop_column("person_credentials", "verified_by_user_id")
    op.drop_constraint("ck_person_credentials_credential_type", "person_credentials", type_="check")
    op.create_check_constraint("ck_person_credentials_credential_type", "person_credentials", OLD)
