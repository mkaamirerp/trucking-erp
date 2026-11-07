"""People Directory expansion — compliance scalars + JSONB repeatables on ``people``.

``jobs[]`` → ``people.employment_history``; ``refs[]`` → ``people.personal_references`` (not SQL ``references``).
Additive only. Does not touch ``person_applications`` or onboarding JSON.
Does not create ``person_documents`` (held until owner decision).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

PEOPLE_EXPANSION_COLUMNS: tuple[tuple[str, sa.Column], ...] = (
    (
        "license_issuing_country",
        sa.Column("license_issuing_country", sa.String(length=10), nullable=True),
    ),
    (
        "agree_info_accurate",
        sa.Column(
            "agree_info_accurate",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    ),
    (
        "agree_background_check",
        sa.Column(
            "agree_background_check",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    ),
    (
        "agree_dot_compliance",
        sa.Column(
            "agree_dot_compliance",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    ),
    (
        "application_compliance_acknowledged_at",
        sa.Column("application_compliance_acknowledged_at", sa.DateTime(timezone=True), nullable=True),
    ),
    ("employment_history", sa.Column("employment_history", JSONB, nullable=True)),
    ("personal_references", sa.Column("personal_references", JSONB, nullable=True)),
)


def upgrade_people_directory_expansion() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    tables = set(insp.get_table_names())
    people_cols = {c["name"] for c in insp.get_columns("people")} if "people" in tables else set()

    for name, column in PEOPLE_EXPANSION_COLUMNS:
        if name in people_cols:
            continue
        op.add_column("people", column)


def downgrade_people_directory_expansion() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    tables = set(insp.get_table_names())
    people_cols = {c["name"] for c in insp.get_columns("people")} if "people" in tables else set()
    for name, _column in reversed(PEOPLE_EXPANSION_COLUMNS):
        if name not in people_cols:
            continue
        op.drop_column("people", name)
