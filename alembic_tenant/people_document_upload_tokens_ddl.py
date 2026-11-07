"""People-scoped document upload tokens (applicant links; no person_applications FK)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


def _table_exists(conn: sa.Connection, name: str) -> bool:
    return name in sa.inspect(conn).get_table_names(schema="public")


def upgrade_people_document_upload_tokens() -> None:
    conn = op.get_bind()
    if _table_exists(conn, "people_document_upload_tokens"):
        return

    op.create_table(
        "people_document_upload_tokens",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("person_id", sa.BigInteger(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("document_ids", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "person_id"],
            ["people.tenant_id", "people.id"],
            name="fk_people_document_upload_tokens_person",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("token_hash", name="uq_people_document_upload_tokens_token_hash"),
        schema="public",
    )
    op.create_index(
        "ix_people_document_upload_tokens_tenant_person",
        "people_document_upload_tokens",
        ["tenant_id", "person_id"],
        unique=False,
        schema="public",
    )


def downgrade_people_document_upload_tokens() -> None:
    conn = op.get_bind()
    if not _table_exists(conn, "people_document_upload_tokens"):
        return
    op.drop_index(
        "ix_people_document_upload_tokens_tenant_person",
        table_name="people_document_upload_tokens",
        schema="public",
    )
    op.drop_table("people_document_upload_tokens", schema="public")
