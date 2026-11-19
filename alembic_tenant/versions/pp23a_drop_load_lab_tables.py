"""Row 23: drop the Load Lab tables (owner-approved 2026-11-19; code removed in 6be072fd).

Revision ID: pp23a_drop_load_lab_tables
Revises: pp05c_fuel_person_id

Drops load_lab_promote_audits and load_lab_extraction_runs (indexes and constraints go with them). Lab rows are
experimental parse runs only; nothing else references these tables (field learning rows keep no FK to them).
Downgrade recreates both tables EMPTY at their final shape (older Lab migrations alter them on the way down);
the dropped rows are not restored.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "pp23a_drop_load_lab_tables"
down_revision = "pp05c_fuel_person_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP TABLE IF EXISTS load_lab_promote_audits")
    op.execute("DROP TABLE IF EXISTS load_lab_extraction_runs")


def downgrade() -> None:
    jsonb = postgresql.JSONB(astext_type=sa.Text())
    op.create_table(
        "load_lab_extraction_runs",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("source_route", sa.String(length=128), nullable=False, server_default="load_lab"),
        sa.Column("created_by_platform_user_id", sa.String(length=36), nullable=True),
        sa.Column("file_sha256", sa.String(length=64), nullable=False),
        sa.Column("filename", sa.String(length=512), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("extraction_path", sa.String(length=32), nullable=True),
        sa.Column("dedupe_prior_run_id", sa.BigInteger(), nullable=True),
        sa.Column("parser_version", sa.String(length=64), nullable=False),
        sa.Column("schema_version", sa.String(length=64), nullable=False),
        sa.Column("prompt_version", sa.String(length=64), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("ocr_engine_version", sa.String(length=64), nullable=True),
        sa.Column("normalizer_version", sa.String(length=64), nullable=False),
        sa.Column("classification_label", sa.String(length=64), nullable=True),
        sa.Column("relevance", sa.String(length=32), nullable=True),
        sa.Column("normalized_package", jsonb, nullable=True),
        sa.Column("parse_response", jsonb, nullable=True),
        sa.Column("ai_model_output", jsonb, nullable=True),
        sa.Column("field_evidence", jsonb, nullable=True),
        sa.Column("contradictions", jsonb, nullable=True),
        sa.Column("warnings", jsonb, nullable=True),
        sa.Column("pipeline_error", sa.Text(), nullable=True),
        sa.Column("semantic_model_name", sa.String(length=128), nullable=True),
        sa.Column("semantic_prompt_version", sa.String(length=64), nullable=True),
        sa.Column("semantic_schema_version", sa.String(length=64), nullable=True),
        sa.Column("semantic_extract_status", sa.String(length=32), nullable=True),
        sa.Column("semantic_validation_result", jsonb, nullable=True),
        sa.Column("lab_confidence", jsonb, nullable=True),
        sa.Column("lab_review_status", sa.String(length=32), nullable=True),
        sa.Column("lab_review_summary", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["dedupe_prior_run_id"],
            ["load_lab_extraction_runs.id"],
            name="fk_load_lab_runs_dedupe_prior_run",
            ondelete="SET NULL",
        ),
    )
    op.create_index("ix_load_lab_runs_tenant_created", "load_lab_extraction_runs", ["tenant_id", sa.text("id DESC")])
    op.create_index("ix_load_lab_runs_tenant_hash", "load_lab_extraction_runs", ["tenant_id", "file_sha256"])
    op.create_table(
        "load_lab_promote_audits",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("operator_platform_user_id", sa.String(length=36), nullable=True),
        sa.Column("promote_target_type", sa.String(length=32), nullable=False),
        sa.Column("target_load_id", sa.BigInteger(), nullable=True),
        sa.Column("fields_accepted", jsonb, nullable=True),
        sa.Column("fields_blocked", jsonb, nullable=True),
        sa.Column("overwrite_decisions", jsonb, nullable=True),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("outcome_detail", sa.Text(), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(
            ["run_id"], ["load_lab_extraction_runs.id"], name="fk_load_lab_promote_run", ondelete="CASCADE"
        ),
    )
    op.create_index("ix_load_lab_promote_tenant_run", "load_lab_promote_audits", ["tenant_id", "run_id"])
    op.create_index("ix_load_lab_promote_tenant_created", "load_lab_promote_audits", ["tenant_id", sa.text("id DESC")])
