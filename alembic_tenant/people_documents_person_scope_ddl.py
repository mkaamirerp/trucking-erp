"""Rename driver_documents → people_documents; scope documents to person (FMP / x5 siblings)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

DOC_TABLE_OLD = "driver_documents"
DOC_TABLE = "people_documents"
FILE_TABLE_OLD = "driver_document_files"
FILE_TABLE = "people_document_files"


class PeopleDocumentsMigrationBlocked(RuntimeError):
    """Raised when driver_documents rows cannot be mapped to a person — upgrade must not mutate."""

    def __init__(self, orphan_rows: list[tuple[int, int]]):
        lines = ", ".join(f"(document_id={doc_id}, driver_id={driver_id})" for doc_id, driver_id in orphan_rows)
        super().__init__(
            f"STOP: {len(orphan_rows)} driver_document row(s) have no drivers.person_id: {lines}"
        )
        self.orphan_rows = orphan_rows


def _table_exists(conn: sa.Connection, name: str) -> bool:
    return name in sa.inspect(conn).get_table_names(schema="public")


def _assert_no_orphan_driver_documents(conn: sa.Connection) -> None:
    if not _table_exists(conn, DOC_TABLE_OLD):
        return
    rows = conn.execute(
        sa.text(
            """
            SELECT dd.id, dd.driver_id
            FROM driver_documents dd
            LEFT JOIN drivers d ON d.id = dd.driver_id AND d.tenant_id = dd.tenant_id
            WHERE d.person_id IS NULL
            ORDER BY dd.id
            """
        )
    ).fetchall()
    if rows:
        raise PeopleDocumentsMigrationBlocked([(int(r[0]), int(r[1])) for r in rows])


def _drop_fk_if_exists(conn: sa.Connection, table: str, name: str) -> None:
    if conn.execute(
        sa.text(
            """
            SELECT 1 FROM pg_constraint
            WHERE conrelid = (:tbl)::regclass AND conname = :name
            """
        ),
        {"tbl": f"public.{table}", "name": name},
    ).scalar():
        op.drop_constraint(name, table, type_="foreignkey", schema="public")


def upgrade_people_documents_person_scope() -> None:
    conn = op.get_bind()
    if _table_exists(conn, DOC_TABLE):
        return
    if not _table_exists(conn, DOC_TABLE_OLD):
        return

    _assert_no_orphan_driver_documents(conn)

    op.add_column(DOC_TABLE_OLD, sa.Column("person_id", sa.BigInteger(), nullable=True), schema="public")
    conn.execute(
        sa.text(
            """
            UPDATE driver_documents dd
            SET person_id = d.person_id
            FROM drivers d
            WHERE d.id = dd.driver_id AND d.tenant_id = dd.tenant_id
            """
        )
    )
    null_count = conn.execute(sa.text("SELECT COUNT(*) FROM driver_documents WHERE person_id IS NULL")).scalar()
    if null_count:
        orphan = conn.execute(
            sa.text("SELECT id, driver_id FROM driver_documents WHERE person_id IS NULL ORDER BY id")
        ).fetchall()
        raise PeopleDocumentsMigrationBlocked([(int(r[0]), int(r[1])) for r in orphan])

    op.alter_column(DOC_TABLE_OLD, "person_id", nullable=False, schema="public")

    _drop_fk_if_exists(conn, DOC_TABLE_OLD, "fk_driver_documents_driver_id")
    op.drop_index("ix_driver_documents_driver_id", table_name=DOC_TABLE_OLD, schema="public")
    op.drop_column(DOC_TABLE_OLD, "driver_id", schema="public")

    op.alter_column(DOC_TABLE_OLD, "issue_date", new_column_name="document_date", schema="public")

    op.add_column(
        DOC_TABLE_OLD,
        sa.Column("review_status", sa.String(length=20), nullable=False, server_default="UPLOADED"),
        schema="public",
    )
    op.add_column(DOC_TABLE_OLD, sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True), schema="public")
    op.add_column(DOC_TABLE_OLD, sa.Column("reviewed_by_user_id", sa.Integer(), nullable=True), schema="public")
    op.add_column(DOC_TABLE_OLD, sa.Column("source_application_id", sa.BigInteger(), nullable=True), schema="public")
    op.alter_column(DOC_TABLE_OLD, "review_status", server_default=None, schema="public")

    op.rename_table(DOC_TABLE_OLD, DOC_TABLE, schema="public")

    op.create_index("ix_people_documents_tenant_id_person_id", DOC_TABLE, ["tenant_id", "person_id"], schema="public")
    op.create_foreign_key(
        "fk_people_documents_tenant_person_to_people",
        DOC_TABLE,
        "people",
        ["tenant_id", "person_id"],
        ["tenant_id", "id"],
        source_schema="public",
        referent_schema="public",
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_people_documents_source_application",
        DOC_TABLE,
        "person_applications",
        ["source_application_id"],
        ["id"],
        source_schema="public",
        referent_schema="public",
        ondelete="SET NULL",
    )

    op.alter_column(FILE_TABLE_OLD, "driver_document_id", new_column_name="people_document_id", schema="public")
    _drop_fk_if_exists(conn, FILE_TABLE_OLD, "fk_driver_document_files_driver_document_id")
    op.rename_table(FILE_TABLE_OLD, FILE_TABLE, schema="public")
    op.create_foreign_key(
        "fk_people_document_files_people_document_id",
        FILE_TABLE,
        DOC_TABLE,
        ["people_document_id"],
        ["id"],
        source_schema="public",
        referent_schema="public",
        ondelete="CASCADE",
    )


def downgrade_people_documents_person_scope() -> None:
    conn = op.get_bind()
    if not _table_exists(conn, DOC_TABLE):
        return

    _drop_fk_if_exists(conn, FILE_TABLE, "fk_people_document_files_people_document_id")
    op.rename_table(FILE_TABLE, FILE_TABLE_OLD, schema="public")
    op.alter_column(FILE_TABLE_OLD, "people_document_id", new_column_name="driver_document_id", schema="public")

    _drop_fk_if_exists(conn, DOC_TABLE, "fk_people_documents_source_application")
    _drop_fk_if_exists(conn, DOC_TABLE, "fk_people_documents_tenant_person_to_people")
    op.drop_index("ix_people_documents_tenant_id_person_id", table_name=DOC_TABLE, schema="public")

    op.drop_column(DOC_TABLE, "source_application_id", schema="public")
    op.drop_column(DOC_TABLE, "reviewed_by_user_id", schema="public")
    op.drop_column(DOC_TABLE, "reviewed_at", schema="public")
    op.drop_column(DOC_TABLE, "review_status", schema="public")

    op.rename_table(DOC_TABLE, DOC_TABLE_OLD, schema="public")
    op.alter_column(DOC_TABLE_OLD, "document_date", new_column_name="issue_date", schema="public")

    op.add_column(DOC_TABLE_OLD, sa.Column("driver_id", sa.Integer(), nullable=True), schema="public")
    conn.execute(
        sa.text(
            """
            UPDATE driver_documents dd
            SET driver_id = d.id
            FROM drivers d
            WHERE d.person_id = dd.person_id AND d.tenant_id = dd.tenant_id
              AND d.id = (
                SELECT MIN(d2.id) FROM drivers d2
                WHERE d2.person_id = dd.person_id AND d2.tenant_id = dd.tenant_id
              )
            """
        )
    )
    conn.execute(
        sa.text(
            """
            DELETE FROM driver_document_files f
            USING driver_documents dd
            WHERE f.driver_document_id = dd.id AND dd.driver_id IS NULL
            """
        )
    )
    conn.execute(sa.text("DELETE FROM driver_documents WHERE driver_id IS NULL"))
    op.alter_column(DOC_TABLE_OLD, "driver_id", nullable=False, schema="public")
    op.drop_column(DOC_TABLE_OLD, "person_id", schema="public")

    op.create_foreign_key(
        "fk_driver_documents_driver_id",
        DOC_TABLE_OLD,
        "drivers",
        ["driver_id"],
        ["id"],
        source_schema="public",
        referent_schema="public",
        ondelete="CASCADE",
    )
    op.create_index("ix_driver_documents_driver_id", DOC_TABLE_OLD, ["driver_id"], schema="public")

    op.create_foreign_key(
        "fk_driver_document_files_driver_document_id",
        FILE_TABLE_OLD,
        DOC_TABLE_OLD,
        ["driver_document_id"],
        ["id"],
        source_schema="public",
        referent_schema="public",
        ondelete="CASCADE",
    )
