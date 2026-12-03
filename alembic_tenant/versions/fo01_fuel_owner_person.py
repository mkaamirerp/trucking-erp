"""Fuel finds the owner-operator through the truck's dated owner Person; approved fuel names (GR-6 A5-A7, C1, C5).

Revision ID: fo01_fuel_owner_person
Revises: rr01_no_default_role
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "fo01_fuel_owner_person"
down_revision = "rr01_no_default_role"
branch_labels = None
depends_on = None

# (old, new). Order matters: the longer name that contains another comes first.
_TEXT_RENAMES = (
    ("NOT_APPLICABLE_COMPANY_DRIVER", "NOT_APPLICABLE_EMPLOYEE"),
    ("MISSING_DRIVER_PAYEE", "MISSING_PAYEE"),
    ("COMPANY_DRIVER_CASH_ADVANCE", "EMPLOYEE_CASH_ADVANCE"),
    ("COMPANY_DRIVER_NO_OO_CHARGE", "EMPLOYEE_NO_OO_CHARGE"),
    ("DRIVER_DEDUCTION", "PERSON_DEDUCTION"),
)
# Exact JSON text fragments, as jsonb prints them.
_JSON_RENAMES = (
    ('"driver_not_payee":', '"person_not_payee":'),
    ('"is_company_driver":', '"is_employee":'),
    ('"policy": "company_driver"', '"policy": "employee"'),
)
_SOURCE_TYPES = "'PDF', 'STRUCTURED_FILE', 'SFTP_FILE', '{manual}', 'API'"


def _rename_values(text_renames, json_renames) -> None:
    for old, new in text_renames:
        for column in ("financial_responsibility", "oo_pricing_status", "oo_pricing_reason"):
            op.execute(f"UPDATE fuel_transactions SET {column} = '{new}' WHERE {column} = '{old}'")
    expression = "oo_pricing_inputs_json::text"
    for old, new in (*[(f'"{o}"', f'"{n}"') for o, n in text_renames], *json_renames):
        expression = f"replace({expression}, '{old}', '{new}')"
    # exec_driver_sql: the JSON fragments contain colons that must not be read as parameters.
    op.get_bind().exec_driver_sql(
        f"UPDATE fuel_transactions SET oo_pricing_inputs_json = ({expression})::jsonb "
        f"WHERE oo_pricing_inputs_json IS NOT NULL AND ({expression}) <> oo_pricing_inputs_json::text"
    )


def _rename_manual(old: str, new: str) -> None:
    op.drop_constraint("ck_fuel_source_batches_source_type", "fuel_source_batches", type_="check")
    op.execute(f"UPDATE fuel_source_batches SET source_type = '{new}' WHERE source_type = '{old}'")
    op.execute(f"UPDATE fuel_provider_connections SET connection_method = '{new}' WHERE connection_method = '{old}'")
    op.create_check_constraint(
        "ck_fuel_source_batches_source_type", "fuel_source_batches",
        f"source_type IN ({_SOURCE_TYPES.format(manual=new)})",
    )


def upgrade() -> None:
    op.add_column("truck_ownership_history", sa.Column("owner_person_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        "fk_truck_ownership_history_owner_person", "truck_ownership_history", "people",
        ["tenant_id", "owner_person_id"], ["tenant_id", "id"], ondelete="RESTRICT",
    )
    op.drop_column("truck_ownership_history", "owner_operator_payee_id")
    _rename_values(_TEXT_RENAMES, _JSON_RENAMES)
    _rename_manual("MANUAL_DRIVER", "MANUAL_ENTRY")


def downgrade() -> None:
    _rename_manual("MANUAL_ENTRY", "MANUAL_DRIVER")
    _rename_values(
        tuple((new, old) for old, new in _TEXT_RENAMES), tuple((new, old) for old, new in _JSON_RENAMES)
    )
    op.add_column("truck_ownership_history", sa.Column("owner_operator_payee_id", sa.Integer(), nullable=True))
    op.drop_constraint("fk_truck_ownership_history_owner_person", "truck_ownership_history", type_="foreignkey")
    op.drop_column("truck_ownership_history", "owner_person_id")
