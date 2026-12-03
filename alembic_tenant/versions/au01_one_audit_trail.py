"""One audit trail: audit_events only, append-only (AGY P1-10).

Revision ID: au01_one_audit_trail
Revises: tenant_baseline

Drops audit_log, tenant_audit_logs and audit_events.legacy_tenant_audit_log_id, and refuses UPDATE and DELETE on
audit_events. Refuses to run if either old table still has rows. Downgrade recreates them empty.
"""
from __future__ import annotations

from alembic import op

revision = "au01_one_audit_trail"
down_revision = "tenant_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM public.audit_log) OR EXISTS (SELECT 1 FROM public.tenant_audit_logs) THEN
                RAISE EXCEPTION 'au01: audit_log / tenant_audit_logs hold rows; not dropping them';
            END IF;
        END $$;
        """
    )
    op.execute("DROP TABLE public.audit_log")
    op.execute("DROP TABLE public.tenant_audit_logs")
    op.execute("ALTER TABLE public.audit_events DROP COLUMN legacy_tenant_audit_log_id")
    op.execute(
        """
        CREATE FUNCTION public.audit_events_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'audit_events is append-only: % refused', TG_OP;
        END $$;
        """
    )
    op.execute(
        "CREATE TRIGGER trg_audit_events_append_only BEFORE UPDATE OR DELETE ON public.audit_events "
        "FOR EACH ROW EXECUTE FUNCTION public.audit_events_append_only()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER trg_audit_events_append_only ON public.audit_events")
    op.execute("DROP FUNCTION public.audit_events_append_only()")
    op.execute(
        r"""
CREATE TABLE public.audit_log (
    id integer NOT NULL,
    tenant_id integer,
    actor_user_id integer,
    action character varying(120) NOT NULL,
    target_type character varying(120) NOT NULL,
    target_id character varying(120),
    metadata jsonb,
    ip character varying(45),
    user_agent text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.audit_log_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.audit_log_id_seq OWNED BY public.audit_log.id;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.audit_log ALTER COLUMN id SET DEFAULT nextval('public.audit_log_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.audit_log
    ADD CONSTRAINT audit_log_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_audit_log_actor_user_id ON public.audit_log USING btree (actor_user_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_audit_log_tenant_id ON public.audit_log USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.tenant_audit_logs (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    actor_user_id integer,
    action character varying(64) NOT NULL,
    object_type character varying(64) NOT NULL,
    object_id character varying(128),
    details_json json,
    ip character varying(64),
    user_agent character varying(256),
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.tenant_audit_logs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.tenant_audit_logs_id_seq OWNED BY public.tenant_audit_logs.id;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_audit_logs ALTER COLUMN id SET DEFAULT nextval('public.tenant_audit_logs_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_audit_logs
    ADD CONSTRAINT tenant_audit_logs_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_tenant_audit_logs_action ON public.tenant_audit_logs USING btree (action);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_tenant_audit_logs_object ON public.tenant_audit_logs USING btree (object_type, object_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_tenant_audit_logs_tenant_id ON public.tenant_audit_logs USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE public.audit_events ADD COLUMN legacy_tenant_audit_log_id bigint;
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX ux_audit_events_legacy_tenant_audit_log_id ON public.audit_events USING btree (legacy_tenant_audit_log_id) WHERE (legacy_tenant_audit_log_id IS NOT NULL);
"""
    )
