"""Drop licence/medical scalar columns from people (canonical data in person_credentials)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

LICENCE_COLUMNS = (
    "driver_license_number",
    "license_region",
    "license_issuing_country",
    "license_issue_date",
    "license_expiry",
    "cdl_class",
    "endorsements",
    "restrictions",
    "conditions",
    "dot_medical_card_expiry",
)


def _table_exists(conn: sa.Connection, name: str) -> bool:
    return name in sa.inspect(conn).get_table_names(schema="public")


def upgrade_drop_people_licence_columns() -> None:
    conn = op.get_bind()
    if not _table_exists(conn, "people"):
        return
    cols = {c["name"] for c in sa.inspect(conn).get_columns("people")}
    for name in LICENCE_COLUMNS:
        if name in cols:
            op.drop_column("people", name, schema="public")


def downgrade_drop_people_licence_columns() -> None:
    conn = op.get_bind()
    if not _table_exists(conn, "people"):
        return
    cols = {c["name"] for c in sa.inspect(conn).get_columns("people")}
    if "driver_license_number" not in cols:
        op.add_column("people", sa.Column("driver_license_number", sa.String(100), nullable=True), schema="public")
    if "license_region" not in cols:
        op.add_column("people", sa.Column("license_region", sa.String(100), nullable=True), schema="public")
    if "license_issuing_country" not in cols:
        op.add_column("people", sa.Column("license_issuing_country", sa.String(10), nullable=True), schema="public")
    if "license_issue_date" not in cols:
        op.add_column("people", sa.Column("license_issue_date", sa.Date(), nullable=True), schema="public")
    if "license_expiry" not in cols:
        op.add_column("people", sa.Column("license_expiry", sa.Date(), nullable=True), schema="public")
    if "cdl_class" not in cols:
        op.add_column("people", sa.Column("cdl_class", sa.String(50), nullable=True), schema="public")
    if "endorsements" not in cols:
        op.add_column("people", sa.Column("endorsements", sa.Text(), nullable=True), schema="public")
    if "restrictions" not in cols:
        op.add_column("people", sa.Column("restrictions", sa.Text(), nullable=True), schema="public")
    if "conditions" not in cols:
        op.add_column("people", sa.Column("conditions", sa.Text(), nullable=True), schema="public")
    if "dot_medical_card_expiry" not in cols:
        op.add_column("people", sa.Column("dot_medical_card_expiry", sa.Date(), nullable=True), schema="public")

    if not _table_exists(conn, "person_credentials"):
        return

    conn.execute(
        sa.text(
            """
            UPDATE people p SET
                driver_license_number = c.number,
                license_region = c.region,
                license_issuing_country = c.country,
                license_issue_date = c.issue_date,
                license_expiry = c.expiry_date,
                cdl_class = c.class,
                endorsements = c.endorsements,
                restrictions = c.restrictions,
                conditions = c.conditions
            FROM person_credentials c
            WHERE c.tenant_id = p.tenant_id
              AND c.person_id = p.id
              AND c.credential_type = 'CDL'
              AND c.is_current
            """
        )
    )
    conn.execute(
        sa.text(
            """
            UPDATE people p SET dot_medical_card_expiry = c.expiry_date
            FROM person_credentials c
            WHERE c.tenant_id = p.tenant_id
              AND c.person_id = p.id
              AND c.credential_type = 'DOT_MEDICAL_CARD'
              AND c.is_current
            """
        )
    )
