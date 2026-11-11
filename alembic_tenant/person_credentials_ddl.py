"""person_credentials table + copy from people licence columns (FMP / x5 siblings)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


class PersonCredentialsMigrationBlocked(RuntimeError):
    """Raised when copy would violate credential uniqueness — upgrade must not mutate."""

    def __init__(self, message: str, *, person_ids: list[int] | None = None):
        super().__init__(message)
        self.person_ids = person_ids or []


CDL_PEOPLE_COLUMNS = (
    "driver_license_number",
    "license_region",
    "license_issuing_country",
    "license_issue_date",
    "license_expiry",
    "cdl_class",
    "endorsements",
    "restrictions",
    "conditions",
)


def _table_exists(conn: sa.Connection, name: str) -> bool:
    return name in sa.inspect(conn).get_table_names(schema="public")


def _people_has_cdl_data(row: sa.Row) -> bool:
    for col in CDL_PEOPLE_COLUMNS:
        if row._mapping.get(col) is not None:
            if isinstance(row._mapping[col], str) and not str(row._mapping[col]).strip():
                continue
            return True
    return False


def upgrade_person_credentials() -> None:
    conn = op.get_bind()
    if _table_exists(conn, "person_credentials"):
        return

    op.create_table(
        "person_credentials",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("person_id", sa.BigInteger(), nullable=False),
        sa.Column("credential_type", sa.String(length=30), nullable=False),
        sa.Column("number", sa.String(length=100), nullable=True),
        sa.Column("class", sa.String(length=20), nullable=True),
        sa.Column("region", sa.String(length=100), nullable=True),
        sa.Column("country", sa.String(length=10), nullable=True),
        sa.Column("endorsements", sa.Text(), nullable=True),
        sa.Column("restrictions", sa.Text(), nullable=True),
        sa.Column("conditions", sa.Text(), nullable=True),
        sa.Column("issue_date", sa.Date(), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "credential_type IN ('CDL', 'DOT_MEDICAL_CARD', 'MECHANIC_CERT', 'FORKLIFT', 'TDG', 'OTHER')",
            name="ck_person_credentials_credential_type",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "person_id"],
            ["people.tenant_id", "people.id"],
            name="fk_person_credentials_tenant_person_to_people",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="public",
    )
    op.create_index(
        "ix_person_credentials_tenant_person",
        "person_credentials",
        ["tenant_id", "person_id"],
        unique=False,
        schema="public",
    )
    op.create_index(
        "uq_person_credentials_one_current_cdl",
        "person_credentials",
        ["tenant_id", "person_id"],
        unique=True,
        schema="public",
        postgresql_where=sa.text("credential_type = 'CDL' AND is_current"),
    )
    op.execute(
        sa.text(
            """
            CREATE UNIQUE INDEX uq_person_credentials_no_dup_current
            ON person_credentials (
                tenant_id,
                credential_type,
                upper(btrim(number)),
                upper(btrim(coalesce(region, ''))),
                upper(btrim(coalesce(country, '')))
            )
            WHERE is_current AND number IS NOT NULL
            """
        )
    )

    if not _table_exists(conn, "people"):
        return

    cols = {c["name"] for c in sa.inspect(conn).get_columns("people")}
    if "driver_license_number" not in cols:
        return

    people_rows = conn.execute(
        sa.text(
            f"""
            SELECT id, tenant_id,
                driver_license_number, license_region, license_issuing_country,
                license_issue_date, license_expiry, cdl_class,
                endorsements, restrictions, conditions,
                dot_medical_card_expiry
            FROM people
            ORDER BY tenant_id, id
            """
        )
    ).fetchall()

    ins = sa.text(
        """
        INSERT INTO person_credentials (
            tenant_id, person_id, credential_type,
            number, class, region, country,
            endorsements, restrictions, conditions,
            issue_date, expiry_date, is_current
        ) VALUES (
            :tenant_id, :person_id, :credential_type,
            :number, :class, :region, :country,
            :endorsements, :restrictions, :conditions,
            :issue_date, :expiry_date, true
        )
        """
    )

    for row in people_rows:
        pid = int(row.id)
        tid = int(row.tenant_id)
        if _people_has_cdl_data(row):
            try:
                conn.execute(
                    ins,
                    {
                        "tenant_id": tid,
                        "person_id": pid,
                        "credential_type": "CDL",
                        "number": row.driver_license_number,
                        "class": row.cdl_class,
                        "region": row.license_region,
                        "country": row.license_issuing_country,
                        "endorsements": row.endorsements,
                        "restrictions": row.restrictions,
                        "conditions": row.conditions,
                        "issue_date": row.license_issue_date,
                        "expiry_date": row.license_expiry,
                    },
                )
            except sa.exc.IntegrityError as exc:
                raise PersonCredentialsMigrationBlocked(
                    f"STOP: duplicate current credential while copying CDL for person_id={pid}: {exc.orig}",
                    person_ids=[pid],
                ) from exc
        dot = row.dot_medical_card_expiry
        if dot is not None:
            try:
                conn.execute(
                    ins,
                    {
                        "tenant_id": tid,
                        "person_id": pid,
                        "credential_type": "DOT_MEDICAL_CARD",
                        "number": None,
                        "class": None,
                        "region": None,
                        "country": None,
                        "endorsements": None,
                        "restrictions": None,
                        "conditions": None,
                        "issue_date": None,
                        "expiry_date": dot,
                    },
                )
            except sa.exc.IntegrityError as exc:
                raise PersonCredentialsMigrationBlocked(
                    f"STOP: duplicate credential while copying DOT medical for person_id={pid}: {exc.orig}",
                    person_ids=[pid],
                ) from exc


def downgrade_person_credentials() -> None:
    conn = op.get_bind()
    if not _table_exists(conn, "person_credentials"):
        return
    op.drop_index("uq_person_credentials_no_dup_current", table_name="person_credentials", schema="public")
    op.drop_index("uq_person_credentials_one_current_cdl", table_name="person_credentials", schema="public")
    op.drop_index("ix_person_credentials_tenant_person", table_name="person_credentials", schema="public")
    op.drop_table("person_credentials", schema="public")
