"""Add encrypted tax identifier columns on person_applications (FMP / x5 siblings)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

COLUMNS: tuple[tuple[str, sa.types.TypeEngine], ...] = (
    ("tax_id_encrypted", sa.LargeBinary()),
    ("tax_id_last4", sa.String(4)),
    ("tax_id_type", sa.String(10)),
    ("tax_id_country", sa.String(10)),
)


def upgrade_person_application_tax_pii() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = {c["name"] for c in insp.get_columns("person_applications")}
    for name, col_type in COLUMNS:
        if name not in cols:
            op.add_column("person_applications", sa.Column(name, col_type, nullable=True))


def downgrade_person_application_tax_pii() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = {c["name"] for c in insp.get_columns("person_applications")}
    for name, _ in reversed(COLUMNS):
        if name in cols:
            op.drop_column("person_applications", name)
