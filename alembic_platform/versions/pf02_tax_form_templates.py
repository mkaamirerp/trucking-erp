"""Official blank government tax forms, maintained centrally by the platform (owner final approval 2026-12-07, §3).

Shared reference data for all companies (like the global broker tables). Tenant rows (person_tax_claims) record the form
code, revision, year, jurisdiction and sha256 they used and never reference this table across databases. A revised form
in the same tax year is a new row; published rows are never overwritten (only is_active can change); never deleted.

Revision ID: pf02_tax_form_templates
Revises: pf01_offer_validity_days
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "pf02_tax_form_templates"
down_revision = "pf01_offer_validity_days"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platform_tax_form_templates",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("country_code", sa.String(2), nullable=False),
        sa.Column("jurisdiction", sa.String(3), nullable=False),
        sa.Column("tax_year", sa.SmallInteger(), nullable=False),
        sa.Column("form_code", sa.String(20), nullable=False),
        sa.Column("revision", sa.String(40), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("field_map", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("source_reference", sa.Text(), nullable=True),
        sa.Column("published_by_platform_admin_id", sa.Integer(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.UniqueConstraint("country_code", "jurisdiction", "tax_year", "form_code", "revision", name="uq_platform_tax_form_templates_revision"),
        sa.UniqueConstraint("sha256", name="uq_platform_tax_form_templates_sha256"),
        sa.ForeignKeyConstraint(["published_by_platform_admin_id"], ["platform_admins.id"],
                                name="fk_platform_tax_form_templates_published_by", ondelete="RESTRICT"),
        sa.CheckConstraint("country_code ~ '^[A-Z]{2}$'", name="ck_platform_tax_form_templates_country"),
        sa.CheckConstraint("jurisdiction ~ '^[A-Z]{2}$' OR jurisdiction = 'FED'", name="ck_platform_tax_form_templates_jurisdiction"),
        sa.CheckConstraint("tax_year BETWEEN 2000 AND 2100", name="ck_platform_tax_form_templates_tax_year"),
        sa.CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="ck_platform_tax_form_templates_sha256_hex"),
        sa.CheckConstraint("btrim(form_code) <> '' AND btrim(revision) <> '' AND btrim(storage_key) <> ''", name="ck_platform_tax_form_templates_present"),
    )
    op.create_index("ix_platform_tax_form_templates_lookup", "platform_tax_form_templates",
                    ["country_code", "jurisdiction", "tax_year", "form_code", "effective_from"])
    op.execute("""
        CREATE FUNCTION public.platform_tax_form_templates_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'platform_tax_form_templates keeps every published form: DELETE refused';
            END IF;
            IF NEW.id <> OLD.id OR NEW.country_code <> OLD.country_code OR NEW.jurisdiction <> OLD.jurisdiction
               OR NEW.tax_year <> OLD.tax_year OR NEW.form_code <> OLD.form_code OR NEW.revision <> OLD.revision
               OR NEW.effective_from <> OLD.effective_from OR NEW.storage_key <> OLD.storage_key OR NEW.sha256 <> OLD.sha256
               OR NEW.field_map IS DISTINCT FROM OLD.field_map OR NEW.published_at <> OLD.published_at THEN
                RAISE EXCEPTION 'a published tax form template is never overwritten: add a new revision (only is_active can change)';
            END IF;
            RETURN NEW;
        END $$;
    """)
    op.execute("CREATE TRIGGER trg_platform_tax_form_templates_guard BEFORE UPDATE OR DELETE ON public.platform_tax_form_templates "
               "FOR EACH ROW EXECUTE FUNCTION public.platform_tax_form_templates_guard()")
    op.execute("CREATE FUNCTION public.platform_tax_form_templates_no_truncate() RETURNS trigger LANGUAGE plpgsql AS $$ "
               "BEGIN RAISE EXCEPTION 'platform_tax_form_templates: TRUNCATE refused'; END $$")
    op.execute("CREATE TRIGGER trg_platform_tax_form_templates_no_truncate BEFORE TRUNCATE ON public.platform_tax_form_templates "
               "FOR EACH STATEMENT EXECUTE FUNCTION public.platform_tax_form_templates_no_truncate()")


def downgrade() -> None:
    op.execute("DROP TABLE public.platform_tax_form_templates")
    op.execute("DROP FUNCTION public.platform_tax_form_templates_guard()")
    op.execute("DROP FUNCTION public.platform_tax_form_templates_no_truncate()")
