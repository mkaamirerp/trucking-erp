"""Stored currency is ISO (CAD / USD / NULL); BVD quantity unit from the provider profile.

Owner rule 2026-12-04, instruction docs/owner_instructions/2026-12-05-currency-iso-everywhere.md (on main).
``currency_raw`` is never changed. Backfill uses only stored raw values and the profile; a row with no usable
raw keeps NULL and, where the table has a review flag, is flagged. Downgrade drops the checks only.

Revision ID: cur01_currency_iso
Revises: py01_scenario_pay
"""
from __future__ import annotations

from alembic import op
from sqlalchemy import text

from app.services.fuel_canonical import ISO_CURRENCIES, evidenced_currency_map, profile_quantity_unit

revision = "cur01_currency_iso"
down_revision = "py01_scenario_pay"
branch_labels = None
depends_on = None

_TABLES = ("fuel_transactions", "fuel_source_controls", "toll_transactions", "toll_manual_entry_stages",
           "pay_statement_lines")
_FUEL = ("fuel_transactions", "fuel_source_controls")


def upgrade() -> None:
    db = op.get_bind()

    def run(label: str, sql: str, **params) -> None:
        count = db.execute(text(sql), params).rowcount
        print(f"cur01: {label}: {count} rows")

    mapping = evidenced_currency_map()
    for table in _TABLES:
        for raw, iso in mapping.items():
            run(f"{table} currency {raw}->{iso}",
                f"UPDATE public.{table} SET currency = :iso WHERE upper(btrim(currency)) = :raw "
                "AND currency IS DISTINCT FROM :iso", raw=raw, iso=iso)
    for table in _FUEL:
        for raw, iso in mapping.items():
            run(f"{table} backfill from currency_raw {raw}->{iso}",
                f"UPDATE public.{table} SET currency = :iso "
                "WHERE coalesce(btrim(currency), '') = '' AND upper(btrim(currency_raw)) = :raw", raw=raw, iso=iso)
        # A value that is not ISO and has no mapping is evidence: keep it in currency_raw, never guess.
        run(f"{table} unmapped -> NULL + review",
            f"UPDATE public.{table} SET currency_raw = coalesce(currency_raw, currency), currency = NULL "
            "WHERE currency IS NOT NULL AND currency NOT IN ('CAD', 'USD')")
        run(f"{table} no currency -> review",
            f"UPDATE public.{table} SET requires_review = true, "
            "review_reason = coalesce(review_reason, 'CURRENCY_UNMAPPED') "
            "WHERE currency IS NULL AND (requires_review = false OR review_reason IS NULL)")
    for iso in ISO_CURRENCIES:
        unit = profile_quantity_unit("BVD", iso)
        if unit:
            run(f"fuel_transactions BVD {iso} quantity_unit={unit}",
                "UPDATE public.fuel_transactions SET quantity_unit = :unit WHERE source_vendor = 'BVD' "
                "AND currency = :iso AND quantity IS NOT NULL AND quantity_unit IS NULL", unit=unit, iso=iso)
    for table in _TABLES:
        op.execute(f"ALTER TABLE public.{table} ADD CONSTRAINT ck_{table}_currency_iso "
                   "CHECK (currency IN ('CAD', 'USD'))")


def downgrade() -> None:
    for table in _TABLES:
        op.execute(f"ALTER TABLE public.{table} DROP CONSTRAINT ck_{table}_currency_iso")
