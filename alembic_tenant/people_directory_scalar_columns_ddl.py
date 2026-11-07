"""People Directory — scalar columns on ``people`` (FMP / x5 siblings).

Owner lock 2026-11-06 (session): onboarding tables + JSON unchanged; every scalar
person fact has a column on ``people``. No ``person_credentials`` / document tables
in this revision. Driver = ``person_roles`` (e.g. DRIVER), not a parallel identity.

Additive only: does not drop ``phone`` / ``zip_code`` or alter ``person_applications``.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

PEOPLE_SCALAR_ADDITIONS: tuple[tuple[str, sa.Column], ...] = (
    ("middle_name", sa.Column("middle_name", sa.String(length=100), nullable=True)),
    ("date_of_birth", sa.Column("date_of_birth", sa.Date(), nullable=True)),
    ("sex", sa.Column("sex", sa.String(length=20), nullable=True)),
    ("height", sa.Column("height", sa.String(length=20), nullable=True)),
    ("mobile_phone", sa.Column("mobile_phone", sa.String(length=50), nullable=True)),
    ("home_phone", sa.Column("home_phone", sa.String(length=50), nullable=True)),
    ("work_phone", sa.Column("work_phone", sa.String(length=50), nullable=True)),
    (
        "emergency_contact_name",
        sa.Column("emergency_contact_name", sa.String(length=200), nullable=True),
    ),
    (
        "emergency_contact_relationship",
        sa.Column("emergency_contact_relationship", sa.String(length=50), nullable=True),
    ),
    (
        "emergency_contact_phone",
        sa.Column("emergency_contact_phone", sa.String(length=50), nullable=True),
    ),
    ("tax_id_encrypted", sa.Column("tax_id_encrypted", sa.LargeBinary(), nullable=True)),
    ("tax_id_last4", sa.Column("tax_id_last4", sa.String(length=4), nullable=True)),
    ("tax_id_type", sa.Column("tax_id_type", sa.String(length=10), nullable=True)),
    ("tax_id_country", sa.Column("tax_id_country", sa.String(length=10), nullable=True)),
    ("nationality", sa.Column("nationality", sa.String(length=100), nullable=True)),
    (
        "driver_license_number",
        sa.Column("driver_license_number", sa.String(length=100), nullable=True),
    ),
    ("license_region", sa.Column("license_region", sa.String(length=100), nullable=True)),
    ("license_issue_date", sa.Column("license_issue_date", sa.Date(), nullable=True)),
    ("license_expiry", sa.Column("license_expiry", sa.Date(), nullable=True)),
    ("cdl_class", sa.Column("cdl_class", sa.String(length=50), nullable=True)),
    ("endorsements", sa.Column("endorsements", sa.Text(), nullable=True)),
    ("restrictions", sa.Column("restrictions", sa.Text(), nullable=True)),
    ("conditions", sa.Column("conditions", sa.Text(), nullable=True)),
    ("dot_medical_card_expiry", sa.Column("dot_medical_card_expiry", sa.Date(), nullable=True)),
    ("years_experience", sa.Column("years_experience", sa.String(length=50), nullable=True)),
    ("total_miles", sa.Column("total_miles", sa.String(length=50), nullable=True)),
    ("equipment_types", sa.Column("equipment_types", sa.Text(), nullable=True)),
    (
        "accidents_last_3_years",
        sa.Column("accidents_last_3_years", sa.String(length=50), nullable=True),
    ),
    (
        "violations_last_3_years",
        sa.Column("violations_last_3_years", sa.String(length=50), nullable=True),
    ),
    (
        "employment_relationship_type",
        sa.Column("employment_relationship_type", sa.String(length=50), nullable=True),
    ),
    (
        "driver_operating_subtype",
        sa.Column("driver_operating_subtype", sa.String(length=50), nullable=True),
    ),
    (
        "is_team_driver",
        sa.Column(
            "is_team_driver",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    ),
    ("team_role_type", sa.Column("team_role_type", sa.String(length=50), nullable=True)),
    (
        "provides_own_truck",
        sa.Column(
            "provides_own_truck",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    ),
    (
        "provides_own_trailer",
        sa.Column(
            "provides_own_trailer",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    ),
    (
        "equipment_contribution_type",
        sa.Column("equipment_contribution_type", sa.String(length=50), nullable=True),
    ),
    (
        "insurance_commercial_approved",
        sa.Column(
            "insurance_commercial_approved",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    ),
    ("hire_date", sa.Column("hire_date", sa.Date(), nullable=True)),
    ("termination_date", sa.Column("termination_date", sa.Date(), nullable=True)),
)


def upgrade_people_directory_scalar_columns() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    existing = {c["name"] for c in insp.get_columns("people")}
    for name, column in PEOPLE_SCALAR_ADDITIONS:
        if name in existing:
            continue
        op.add_column("people", column)


def downgrade_people_directory_scalar_columns() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    existing = {c["name"] for c in insp.get_columns("people")}
    for name, _column in reversed(PEOPLE_SCALAR_ADDITIONS):
        if name not in existing:
            continue
        op.drop_column("people", name)
