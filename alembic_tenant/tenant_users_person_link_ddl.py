"""tenant_users -> people identity link (LOCKED model: docs/auth/TENANT_IDENTITY_MODEL.md).

Upgrade (single transaction, shared by the x5 and fmp lineage revisions):
  1. backfill tenant_users.person_id where NULL (match one people row by normalized email, else create it
     from the login's email + current tenant_users names); RAISE if ambiguous - never guess;
  2. RAISE if two logins point at the same person;
  3. person_id NOT NULL + UNIQUE (uq_tenant_users_person_id) + FK fk_tenant_users_person_id -> people(id)
     ON DELETE RESTRICT (replaces the old composite SET NULL FK);
  4. DROP tenant_users.first_name / last_name (names live only on people).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

OLD_COMPOSITE_FK = "fk_tenant_users_person"
NEW_FK = "fk_tenant_users_person_id"
UQ = "uq_tenant_users_person_id"


def _row_desc(r) -> str:
    return f"tenant_users.id={r.id} tenant_id={r.tenant_id} email_norm={r.email_norm!r}"


def upgrade_tenant_users_person_link() -> None:
    conn = op.get_bind()

    # 1. backfill person_id where NULL -------------------------------------------------------------
    orphans = conn.execute(
        sa.text(
            "SELECT id, tenant_id, email_norm, first_name, last_name FROM tenant_users "
            "WHERE person_id IS NULL ORDER BY id"
        )
    ).fetchall()
    for r in orphans:
        matches = conn.execute(
            sa.text(
                "SELECT id FROM people WHERE tenant_id = :t AND lower(btrim(email)) = :e ORDER BY id"
            ),
            {"t": r.tenant_id, "e": r.email_norm},
        ).fetchall()
        if len(matches) > 1:
            raise RuntimeError(
                "tenant_users_person_link: ambiguous backfill, STOP: "
                f"{_row_desc(r)} matches people ids {[m.id for m in matches]}"
            )
        if len(matches) == 1:
            pid = matches[0].id
        else:
            pid = conn.execute(
                sa.text(
                    "INSERT INTO people (tenant_id, first_name, last_name, email, status) "
                    "VALUES (:t, :f, :l, :e, 'ACTIVE') RETURNING id"
                ),
                {
                    "t": r.tenant_id,
                    "f": (r.first_name or "").strip() or r.email_norm,
                    "l": (r.last_name or "").strip() or "-",
                    "e": r.email_norm,
                },
            ).scalar_one()
        conn.execute(sa.text("UPDATE tenant_users SET person_id = :p WHERE id = :i"), {"p": pid, "i": r.id})

    # 2. duplicate check ---------------------------------------------------------------------------
    dups = conn.execute(
        sa.text(
            "SELECT person_id, array_agg(id ORDER BY id) AS login_ids FROM tenant_users "
            "GROUP BY person_id HAVING count(*) > 1"
        )
    ).fetchall()
    if dups:
        raise RuntimeError(
            "tenant_users_person_link: several logins share one person, STOP: "
            + "; ".join(f"person_id={d.person_id} tenant_users.ids={list(d.login_ids)}" for d in dups)
        )

    # 3. constraints -------------------------------------------------------------------------------
    op.execute(f"ALTER TABLE tenant_users DROP CONSTRAINT IF EXISTS {OLD_COMPOSITE_FK}")
    op.execute("ALTER TABLE tenant_users ALTER COLUMN person_id SET NOT NULL")
    op.execute(f"ALTER TABLE tenant_users ADD CONSTRAINT {UQ} UNIQUE (person_id)")
    op.execute(
        f"ALTER TABLE tenant_users ADD CONSTRAINT {NEW_FK} "
        "FOREIGN KEY (person_id) REFERENCES people (id) ON DELETE RESTRICT"
    )

    # 4. names live only on people -----------------------------------------------------------------
    op.execute("ALTER TABLE tenant_users DROP COLUMN IF EXISTS first_name")
    op.execute("ALTER TABLE tenant_users DROP COLUMN IF EXISTS last_name")


def downgrade_tenant_users_person_link() -> None:
    op.execute("ALTER TABLE tenant_users ADD COLUMN IF NOT EXISTS first_name varchar(100) NULL")
    op.execute("ALTER TABLE tenant_users ADD COLUMN IF NOT EXISTS last_name varchar(100) NULL")
    op.execute(
        "UPDATE tenant_users tu SET first_name = p.first_name, last_name = p.last_name "
        "FROM people p WHERE p.id = tu.person_id"
    )
    op.execute(f"ALTER TABLE tenant_users DROP CONSTRAINT IF EXISTS {NEW_FK}")
    op.execute(f"ALTER TABLE tenant_users DROP CONSTRAINT IF EXISTS {UQ}")
    op.execute("ALTER TABLE tenant_users ALTER COLUMN person_id DROP NOT NULL")
    op.execute(
        f"ALTER TABLE tenant_users ADD CONSTRAINT {OLD_COMPOSITE_FK} "
        "FOREIGN KEY (tenant_id, person_id) REFERENCES people (tenant_id, id) ON DELETE SET NULL"
    )
