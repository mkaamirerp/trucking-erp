"""Fleet: unit numbers are never reused. Uppercase identifiers, trailer unit-number history, backfill both histories.

Revision ID: fr04_fleet_unit_history_normalize
Revises: fr03_fleet_status_out_of_service

Order: 1) collision checks (nothing is changed if any fails), 2) uppercase unit_number, vin, plate_number and
plate_region on trucks and trailers, 3) create trailer_unit_number_history, 4) backfill both history tables with
every current unit number that has no row yet (retired units included). Existing history rows are never edited.
The trailer VIN unique index (uq_trailers_tenant_vin) already exists and is left as it is.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "fr04_fleet_unit_history_normalize"
down_revision = "fr03_fleet_status_out_of_service"
branch_labels = None
depends_on = None

BACKFILL_REASON = "backfill: number at fr04"
UNITS = (("trucks", "truck_unit_number_history", "truck_id"), ("trailers", "trailer_unit_number_history", "trailer_id"))


def _stop(message: str) -> None:
    raise RuntimeError(f"fr04 STOP, nothing was changed: {message}")


def _collision_checks(conn) -> None:
    for table, _history, _fk in UNITS:
        for column in ("unit_number", "vin"):
            rows = conn.execute(sa.text(
                f"SELECT tenant_id, upper(btrim({column})) AS value, array_agg(id ORDER BY id) AS ids FROM {table} "
                f"WHERE {column} IS NOT NULL AND btrim({column}) <> '' "
                f"GROUP BY tenant_id, upper(btrim({column})) HAVING count(*) > 1"
            )).all()
            if rows:
                _stop(f"{table}.{column} would become identical after uppercasing: "
                      + "; ".join(f"tenant {r.tenant_id} {r.value!r} ids {list(r.ids)}" for r in rows))
    # A truck that already has unit-number history rows but none for its current number: the backfill row could
    # overlap Fuel's existing intervals, so a person must look at it first.
    rows = conn.execute(sa.text(
        "SELECT t.tenant_id, t.id FROM trucks t WHERE EXISTS (SELECT 1 FROM truck_unit_number_history h "
        "WHERE h.tenant_id = t.tenant_id AND h.truck_id = t.id) AND NOT EXISTS (SELECT 1 FROM truck_unit_number_history h "
        "WHERE h.tenant_id = t.tenant_id AND h.truck_id = t.id AND upper(btrim(h.unit_number)) = upper(btrim(t.unit_number)))"
    )).all()
    if rows:
        _stop("trucks with history rows but none for the current number: " + "; ".join(f"tenant {r.tenant_id} truck {r.id}" for r in rows))


def upgrade() -> None:
    conn = op.get_bind()
    _collision_checks(conn)

    for table, _history, _fk in UNITS:
        op.execute(
            f"UPDATE {table} SET unit_number = upper(btrim(unit_number)), vin = upper(btrim(vin)), "
            "plate_number = upper(btrim(plate_number)), plate_region = upper(btrim(plate_region))"
        )

    op.create_table(
        "trailer_unit_number_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("trailer_id", sa.Integer(), nullable=False),
        sa.Column("unit_number", sa.String(length=50), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column("changed_by", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_trailer_unit_number_history_tenant_id_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "trailer_id"], ["trailers.tenant_id", "trailers.id"],
            name="fk_trailer_unit_number_history_trailer_tenant", ondelete="RESTRICT",
        ),
    )
    op.create_index("ix_trailer_unit_number_history_tenant_id", "trailer_unit_number_history", ["tenant_id"])
    op.create_index("ix_trailer_unit_number_history_tenant_trailer", "trailer_unit_number_history", ["tenant_id", "trailer_id"])
    op.create_index("ix_trailer_unit_number_history_tenant_unit_from", "trailer_unit_number_history", ["tenant_id", "unit_number", "effective_from"])

    for table, history, fk in UNITS:
        op.execute(
            f"INSERT INTO {history} (tenant_id, {fk}, unit_number, effective_from, effective_to, reason) "
            f"SELECT t.tenant_id, t.id, t.unit_number, t.created_at, NULL, '{BACKFILL_REASON}' FROM {table} t "
            f"WHERE NOT EXISTS (SELECT 1 FROM {history} h WHERE h.tenant_id = t.tenant_id AND h.{fk} = t.id "
            "AND upper(btrim(h.unit_number)) = upper(btrim(t.unit_number)))"
        )


def downgrade() -> None:
    # The uppercasing cannot be undone (the original capitalisation is not kept); the rows the backfill added are removed.
    op.execute(f"DELETE FROM truck_unit_number_history WHERE reason = '{BACKFILL_REASON}'")
    op.drop_index("ix_trailer_unit_number_history_tenant_unit_from", table_name="trailer_unit_number_history")
    op.drop_index("ix_trailer_unit_number_history_tenant_trailer", table_name="trailer_unit_number_history")
    op.drop_index("ix_trailer_unit_number_history_tenant_id", table_name="trailer_unit_number_history")
    op.drop_table("trailer_unit_number_history")
