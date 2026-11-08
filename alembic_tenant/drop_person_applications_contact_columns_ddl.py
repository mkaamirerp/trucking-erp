"""Drop denormalized contact copies from ``person_applications`` (workflow JSON is SoT).

FMP / x5 sibling revisions call these helpers only — never both on one tenant.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

CONTACT_COLUMNS: tuple[str, ...] = (
    "first_name",
    "last_name",
    "phone",
    "email",
    "street_address",
    "city",
    "region",
    "postal_code",
    "zip_code",
    "country",
    "notes",
)


def upgrade_drop_person_applications_contact_columns() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = {c["name"] for c in insp.get_columns("person_applications")}
    for name in CONTACT_COLUMNS:
        if name in cols:
            op.drop_column("person_applications", name)


def downgrade_drop_person_applications_contact_columns() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = {c["name"] for c in insp.get_columns("person_applications")}
    specs: tuple[tuple[str, sa.types.TypeEngine], ...] = (
        ("first_name", sa.String(100)),
        ("last_name", sa.String(100)),
        ("phone", sa.String(50)),
        ("email", sa.String(255)),
        ("street_address", sa.Text()),
        ("city", sa.String(100)),
        ("region", sa.String(100)),
        ("postal_code", sa.String(20)),
        ("zip_code", sa.String(20)),
        ("country", sa.String(10)),
        ("notes", sa.Text()),
    )
    for name, col_type in specs:
        if name not in cols:
            op.add_column("person_applications", sa.Column(name, col_type, nullable=True))
