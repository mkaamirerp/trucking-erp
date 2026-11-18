"""People: rename driver_person_extensions -> person_work_details (rename sheet row 3, owner decision A).

Revision ID: pp03_rename_person_work_details
Revises: pp04_drop_driver_profiles

Pure rename (table, primary key, sequence, constraints, indexes). No column, data or constraint change.
Idempotent: does nothing when the old table is absent.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pp03_rename_person_work_details"
down_revision = "pp04_drop_driver_profiles"
branch_labels = None
depends_on = None

_OLD, _NEW = "driver_person_extensions", "person_work_details"
_PAIRS = (
    ("CONSTRAINT", f"{_OLD}_pkey", f"{_NEW}_pkey"),
    ("CONSTRAINT", f"fk_{_OLD}_tenant_person_to_people", f"fk_{_NEW}_tenant_person_to_people"),
    ("CONSTRAINT", f"uq_{_OLD}_tenant_person", f"uq_{_NEW}_tenant_person"),
)
_INDEXES = ((f"ix_{_OLD}_tenant_id", f"ix_{_NEW}_tenant_id"), (f"ix_{_OLD}_person_id", f"ix_{_NEW}_person_id"))


def _rename(old: str, new: str) -> None:
    insp = sa.inspect(op.get_bind())
    if not insp.has_table(old) or insp.has_table(new):
        return
    op.rename_table(old, new)
    for _kind, a, b in _PAIRS:
        op.execute(sa.text(f'ALTER TABLE "{new}" RENAME CONSTRAINT "{a}" TO "{b}"'))
    for a, b in _INDEXES:
        op.execute(sa.text(f'ALTER INDEX IF EXISTS "{a}" RENAME TO "{b}"'))
    op.execute(sa.text(f'ALTER SEQUENCE IF EXISTS "{old}_id_seq" RENAME TO "{new}_id_seq"'))


def upgrade() -> None:
    _rename(_OLD, _NEW)


def downgrade() -> None:
    insp = sa.inspect(op.get_bind())
    if not insp.has_table(_NEW) or insp.has_table(_OLD):
        return
    op.rename_table(_NEW, _OLD)
    for _kind, a, b in _PAIRS:
        op.execute(sa.text(f'ALTER TABLE "{_OLD}" RENAME CONSTRAINT "{b}" TO "{a}"'))
    for a, b in _INDEXES:
        op.execute(sa.text(f'ALTER INDEX IF EXISTS "{b}" RENAME TO "{a}"'))
    op.execute(sa.text(f'ALTER SEQUENCE IF EXISTS "{_NEW}_id_seq" RENAME TO "{_OLD}_id_seq"'))
