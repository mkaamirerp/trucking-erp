"""Additive: trip mileage, work hours, POD review, pay runs with source-linked statement lines.

Owner approved 2026-12-04 (docs/owner_instructions/2026-12-04-scenario-01-schema-approved.md, on main).
Only new tables. No existing table, column or row is changed.

Revision ID: py01_scenario_pay
Revises: au02_audit_no_truncate
"""
from __future__ import annotations

from alembic import op

revision = "py01_scenario_pay"
down_revision = "au02_audit_no_truncate"
branch_labels = None
depends_on = None

_TABLES = ("pay_statement_lines", "pay_statements", "pay_runs", "load_pod_reviews", "work_hours", "trip_miles")


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE public.trip_miles (
            id bigserial PRIMARY KEY,
            tenant_id integer NOT NULL,
            trip_id integer NOT NULL REFERENCES public.trips (id) ON DELETE RESTRICT,
            load_id integer,
            movement varchar(8) NOT NULL,
            miles numeric(10,1) NOT NULL,
            origin text NOT NULL,
            destination text NOT NULL,
            source varchar(16) NOT NULL,
            is_sample boolean NOT NULL,
            provenance text NOT NULL,
            recorded_by integer,
            recorded_at timestamptz NOT NULL DEFAULT now(),
            voided_at timestamptz,
            CONSTRAINT fk_trip_miles_load_tenant FOREIGN KEY (tenant_id, load_id)
                REFERENCES public.loads (tenant_id, id) ON DELETE RESTRICT,
            CONSTRAINT ck_trip_miles_movement CHECK (movement IN ('loaded', 'empty')),
            CONSTRAINT ck_trip_miles_source CHECK (source IN ('google', 'manual')),
            CONSTRAINT ck_trip_miles_positive CHECK (miles > 0)
        )
        """
    )
    op.execute("CREATE INDEX ix_trip_miles_tenant_trip ON public.trip_miles (tenant_id, trip_id)")
    op.execute(
        """
        CREATE TABLE public.work_hours (
            id bigserial PRIMARY KEY,
            tenant_id integer NOT NULL,
            person_id bigint NOT NULL,
            trip_id integer REFERENCES public.trips (id) ON DELETE RESTRICT,
            started_at timestamptz NOT NULL,
            ended_at timestamptz NOT NULL,
            source varchar(16) NOT NULL,
            is_sample boolean NOT NULL,
            provenance text NOT NULL,
            recorded_by integer,
            recorded_at timestamptz NOT NULL DEFAULT now(),
            voided_at timestamptz,
            CONSTRAINT fk_work_hours_person_tenant FOREIGN KEY (tenant_id, person_id)
                REFERENCES public.people (tenant_id, id) ON DELETE RESTRICT,
            CONSTRAINT ck_work_hours_source CHECK (source IN ('dispatch_clock', 'manual')),
            CONSTRAINT ck_work_hours_range CHECK (ended_at > started_at)
        )
        """
    )
    op.execute("CREATE INDEX ix_work_hours_tenant_person ON public.work_hours (tenant_id, person_id, ended_at)")
    op.execute(
        """
        CREATE TABLE public.load_pod_reviews (
            id bigserial PRIMARY KEY,
            tenant_id integer NOT NULL,
            load_id integer NOT NULL,
            pod_evidence_id bigint NOT NULL REFERENCES public.load_pod_evidence (id) ON DELETE RESTRICT,
            decision varchar(16) NOT NULL,
            note text,
            reviewed_by integer,
            reviewed_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT fk_load_pod_reviews_load_tenant FOREIGN KEY (tenant_id, load_id)
                REFERENCES public.loads (tenant_id, id) ON DELETE RESTRICT,
            CONSTRAINT ck_load_pod_reviews_decision CHECK (decision IN ('cleared', 'rejected'))
        )
        """
    )
    op.execute("CREATE INDEX ix_load_pod_reviews_tenant_load ON public.load_pod_reviews (tenant_id, load_id)")
    op.execute(
        """
        CREATE TABLE public.pay_runs (
            id bigserial PRIMARY KEY,
            tenant_id integer NOT NULL,
            period_start date NOT NULL,
            period_end date NOT NULL,
            created_by integer,
            created_at timestamptz NOT NULL DEFAULT now(),
            voided_at timestamptz,
            CONSTRAINT uq_pay_runs_tenant_id_id UNIQUE (tenant_id, id),
            CONSTRAINT ck_pay_runs_period CHECK (period_end >= period_start)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE public.pay_statements (
            id bigserial PRIMARY KEY,
            tenant_id integer NOT NULL,
            pay_run_id bigint NOT NULL,
            person_id bigint NOT NULL,
            payee_id integer NOT NULL,
            compensation_profile_id integer NOT NULL REFERENCES public.compensation_profiles (id) ON DELETE RESTRICT,
            terms jsonb NOT NULL,
            blockers jsonb NOT NULL,
            settlement_status varchar(16) NOT NULL,
            settlement_reason text NOT NULL,
            CONSTRAINT ck_pay_statements_settlement CHECK (settlement_status IN ('blocked', 'not_evaluated')),
            CONSTRAINT uq_pay_statements_tenant_id_id UNIQUE (tenant_id, id),
            CONSTRAINT uq_pay_statements_run_person UNIQUE (tenant_id, pay_run_id, person_id),
            CONSTRAINT fk_pay_statements_run_tenant FOREIGN KEY (tenant_id, pay_run_id)
                REFERENCES public.pay_runs (tenant_id, id) ON DELETE RESTRICT,
            CONSTRAINT fk_pay_statements_person_tenant FOREIGN KEY (tenant_id, person_id)
                REFERENCES public.people (tenant_id, id) ON DELETE RESTRICT,
            CONSTRAINT fk_pay_statements_payee_tenant FOREIGN KEY (tenant_id, payee_id)
                REFERENCES public.payees (tenant_id, id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        """
        CREATE TABLE public.pay_statement_lines (
            id bigserial PRIMARY KEY,
            tenant_id integer NOT NULL,
            statement_id bigint NOT NULL,
            kind varchar(12) NOT NULL,
            source_module varchar(24) NOT NULL,
            source_id bigint NOT NULL,
            description text NOT NULL,
            quantity numeric(12,2),
            rate numeric(12,4),
            amount numeric(14,2) NOT NULL,
            currency varchar(3),
            is_sample boolean,
            voided_at timestamptz,
            CONSTRAINT fk_pay_statement_lines_statement_tenant FOREIGN KEY (tenant_id, statement_id)
                REFERENCES public.pay_statements (tenant_id, id) ON DELETE RESTRICT,
            CONSTRAINT ck_pay_statement_lines_kind CHECK (kind IN ('earning', 'deduction'))
        )
        """
    )
    # One source record can be applied once across all runs that are not voided.
    op.execute(
        "CREATE UNIQUE INDEX uq_pay_statement_lines_source_once ON public.pay_statement_lines "
        "(tenant_id, source_module, source_id) WHERE voided_at IS NULL"
    )


def downgrade() -> None:
    for table in _TABLES:
        op.execute(f"DROP TABLE public.{table}")
