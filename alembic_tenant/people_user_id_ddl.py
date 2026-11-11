"""People.user_id: permanent tenant-scoped external ID (FMP / x5 siblings)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

USER_ID_EXPR = "left(replace(gen_random_uuid()::text, '-', ''), 24)"


def upgrade_people_user_id() -> None:
    op.execute(
        """
        ALTER TABLE people
        ADD COLUMN IF NOT EXISTS user_id varchar(24) NULL;
        """
    )
    op.execute(
        f"""
        UPDATE people
        SET user_id = {USER_ID_EXPR}
        WHERE user_id IS NULL;
        """
    )
    conn = op.get_bind()
    total = conn.execute(sa.text("SELECT COUNT(*) FROM people")).scalar_one()
    distinct = conn.execute(
        sa.text("SELECT COUNT(DISTINCT (tenant_id, user_id)) FROM people")
    ).scalar_one()
    if int(total) != int(distinct):
        raise RuntimeError(
            "people.user_id backfill failed uniqueness check: "
            f"COUNT(*)={total} != COUNT(DISTINCT (tenant_id, user_id))={distinct}; STOP"
        )

    op.execute(
        """
        ALTER TABLE people
        ALTER COLUMN user_id SET NOT NULL;
        """
    )
    op.execute(
        f"""
        ALTER TABLE people
        ALTER COLUMN user_id SET DEFAULT {USER_ID_EXPR};
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_people_tenant_user_id
        ON people (tenant_id, user_id);
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION people_user_id_immutable()
        RETURNS TRIGGER AS $$
        BEGIN
          IF OLD.user_id IS DISTINCT FROM NEW.user_id THEN
            RAISE EXCEPTION 'people.user_id is immutable';
          END IF;
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute("DROP TRIGGER IF EXISTS trg_people_user_id_immutable ON people;")
    op.execute(
        """
        CREATE TRIGGER trg_people_user_id_immutable
        BEFORE UPDATE ON people
        FOR EACH ROW
        EXECUTE PROCEDURE people_user_id_immutable();
        """
    )


def downgrade_people_user_id() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_people_user_id_immutable ON people;")
    op.execute("DROP FUNCTION IF EXISTS people_user_id_immutable();")
    op.execute("DROP INDEX IF EXISTS uq_people_tenant_user_id;")
    op.execute("ALTER TABLE people DROP COLUMN IF EXISTS user_id;")
