"""Company email foundation: the 14 tables, guard triggers and mailbox/token extensions (docs/email/physical_design_v3.sql).

The SQL is validated on disposable PostgreSQL 15.7 (docs/email/validation/RESULTS_2026-12-13.md). The file next to this
revision, ``alembic_tenant/sql/em03_email_foundation.sql``, is the design DDL without its BEGIN/COMMIT (alembic owns the
transaction); docs/email/validation/send_cycle_check.py fails when the two differ.

Downgrade refuses when any new table holds rows (history is never silently dropped).

Revision ID: em03_email_foundation
Revises: em02_company_mailboxes
"""
from __future__ import annotations

from pathlib import Path

from alembic import op

revision = "em03_email_foundation"
down_revision = "em02_company_mailboxes"
branch_labels = None
depends_on = None

TABLES = ("mailbox_credential_generations", "mailbox_connections", "mailbox_connection_configs", "mailbox_module_routes", "mailbox_intake_authorizations", "tenant_email_settings", "tenant_email_event_settings", "email_template_versions", "email_templates", "email_send_requests", "email_send_recipients", "email_send_attempts", "email_delivery_reports", "email_send_payloads")
_SQL = Path(__file__).resolve().parents[1] / "sql" / "em03_email_foundation.sql"


def _statements(sql: str) -> list[str]:
    """Split the design DDL into single statements (asyncpg runs one statement per call). Handles -- comments, '...' strings and $$ bodies."""
    out, buf, i, n = [], [], 0, len(sql)
    in_str = in_dollar = False
    while i < n:
        ch = sql[i]
        if in_dollar:
            if sql.startswith("$$", i):
                in_dollar = False; buf.append("$$"); i += 2; continue
        elif in_str:
            if ch == "'":
                in_str = False
        elif sql.startswith("--", i):
            j = sql.find("\n", i); j = n if j < 0 else j
            i = j; continue
        elif ch == "'":
            in_str = True
        elif sql.startswith("$$", i):
            in_dollar = True; buf.append("$$"); i += 2; continue
        elif ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                out.append(stmt)
            buf = []; i += 1; continue
        buf.append(ch); i += 1
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def upgrade() -> None:
    for stmt in _statements(_SQL.read_text(encoding="utf-8")):
        op.execute(stmt)


def downgrade() -> None:
    bind = op.get_bind()
    for t in TABLES:
        n = bind.exec_driver_sql(f"SELECT count(*) FROM public.{t}").scalar()
        if n:
            raise RuntimeError(f"refusing to downgrade em03: {t} holds {n} rows")
    for t in ("application_access_tokens", "people_document_upload_tokens"):
        op.execute(f"ALTER TABLE public.{t} DROP CONSTRAINT IF EXISTS fk_{'aat' if t.startswith('app') else 'pdut'}_issued_by_request")
        op.execute(f"ALTER TABLE public.{t} DROP CONSTRAINT IF EXISTS ck_{'aat' if t.startswith('app') else 'pdut'}_issued_kind")
        op.execute(f"ALTER TABLE public.{t} DROP COLUMN IF EXISTS issued_kind, DROP COLUMN IF EXISTS issued_by_request_id")
    for t in reversed(TABLES):
        op.execute(f"DROP TABLE public.{t} CASCADE")
    for stmt in _statements("""
        DROP FUNCTION IF EXISTS public.email_refuse_delete() CASCADE; DROP FUNCTION IF EXISTS public.email_refuse_update() CASCADE;
        DROP FUNCTION IF EXISTS public.email_send_request_transition_ok(text, text) CASCADE;
        DROP FUNCTION IF EXISTS public.email_send_requests_guard() CASCADE; DROP FUNCTION IF EXISTS public.email_send_requests_outcome_check() CASCADE;
        DROP FUNCTION IF EXISTS public.email_send_recipients_guard() CASCADE; DROP FUNCTION IF EXISTS public.email_send_attempts_guard() CASCADE;
        DROP FUNCTION IF EXISTS public.email_delivery_reports_guard() CASCADE; DROP FUNCTION IF EXISTS public.mailbox_connection_configs_guard() CASCADE;
        DROP FUNCTION IF EXISTS public.mailbox_connection_configs_pointer_recheck() CASCADE; DROP FUNCTION IF EXISTS public.mailbox_connections_pointer_check() CASCADE;
        DROP FUNCTION IF EXISTS public.mailbox_credential_generations_guard() CASCADE; DROP FUNCTION IF EXISTS public.email_template_versions_guard() CASCADE;
        DROP FUNCTION IF EXISTS public.email_templates_pointer_check() CASCADE;
        DROP INDEX IF EXISTS public.uq_tem_tenant_address_live; DROP INDEX IF EXISTS public.uq_tem_one_master;
        ALTER TABLE public.tenant_email_mailboxes DROP CONSTRAINT IF EXISTS ck_tem_lifecycle, DROP CONSTRAINT IF EXISTS ck_tem_master_not_archived,
            DROP CONSTRAINT IF EXISTS ck_tem_archived_at, DROP CONSTRAINT IF EXISTS uq_tenant_email_mailboxes_tenant_id_id,
            DROP COLUMN IF EXISTS lifecycle, DROP COLUMN IF EXISTS is_master, DROP COLUMN IF EXISTS archived_at, DROP COLUMN IF EXISTS created_by_user_id;
    """):
        op.execute(stmt)

