"""People employee_number column, per-tenant sequence, backfill, unique index (FMP/x5 siblings)."""

from __future__ import annotations

from alembic import op


def upgrade_people_employee_number() -> None:
    op.execute(
        """
        ALTER TABLE people
        ADD COLUMN IF NOT EXISTS employee_number INTEGER NULL;
        """
    )
    op.execute(
        """
        CREATE SEQUENCE IF NOT EXISTS people_employee_number_seq
        START WITH 300
        INCREMENT BY 1
        NO MINVALUE
        NO MAXVALUE
        CACHE 1;
        """
    )
    op.execute(
        """
        WITH ordered AS (
            SELECT id,
                   (ROW_NUMBER() OVER (ORDER BY id) + 299)::int AS num
            FROM people
            WHERE employee_number IS NULL
        )
        UPDATE people p
        SET employee_number = o.num
        FROM ordered o
        WHERE p.id = o.id;
        """
    )
    op.execute(
        """
        SELECT setval(
            'people_employee_number_seq',
            GREATEST(
                (SELECT COALESCE(MAX(employee_number), 299) FROM people),
                299
            ),
            true
        );
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_people_tenant_employee_number
        ON people (tenant_id, employee_number)
        WHERE employee_number IS NOT NULL;
        """
    )


def downgrade_people_employee_number() -> None:
    op.execute("DROP INDEX IF EXISTS uq_people_tenant_employee_number")
    op.execute("ALTER TABLE people DROP COLUMN IF EXISTS employee_number")
    op.execute("DROP SEQUENCE IF EXISTS people_employee_number_seq")
