"""Agreement database (slice 3; owner final approval 2026-12-07, Onboarding MASTER §7).

New tenant tables: compensation_agreements, agreement_signatures, payee_bank_accounts, person_tax_claims.
Extends application_access_tokens (application_id nullable, agreement_id added, purpose-specific CHECK, tenant-scoped FK).
No data change: every existing token row satisfies the non-agreement branch of the new CHECK.

Database rules enforced here (not only in code):
- tenant-scoped composite foreign keys everywhere; no DELETE of agreement evidence;
- compensation_agreements: evidence columns are write-once; identity columns never change; one Sent and one
  Accepted-not-applied agreement per subject; application and person must be the same hiring relationship;
- agreement_signatures: append-only, one per agreement, only for an Accepted agreement whose hashes match;
- payee_bank_accounts and person_tax_claims: effective-dated (a future row never replaces the applicable one), history
  kept, sensitive/evidence columns write-once, never deleted.

Revision ID: ag01_agreement_tables
Revises: tl11_cdl_temporary
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "ag01_agreement_tables"
down_revision = "tl11_cdl_temporary"
branch_labels = None
depends_on = None

HEX64 = "~ '^[0-9a-f]{64}$'"


def _hash_check(table: str, col: str, *, nullable: bool = True) -> sa.CheckConstraint:
    expr = f"{col} {HEX64}" if not nullable else f"{col} IS NULL OR {col} {HEX64}"
    return sa.CheckConstraint(expr, name=f"ck_{table}_{col}_hex")


def upgrade() -> None:
    # ------------------------------------------------------------------ compensation_agreements
    op.create_table(
        "compensation_agreements",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("agreement_no", sa.Integer(), nullable=False),
        sa.Column("supersedes_agreement_id", sa.BigInteger(), nullable=True),
        sa.Column("application_id", sa.BigInteger(), nullable=True),
        sa.Column("person_id", sa.BigInteger(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_by_user_id", sa.Integer(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("withdrawn_by_user_id", sa.Integer(), nullable=True),
        sa.Column("withdraw_reason", sa.Text(), nullable=True),
        sa.Column("declined_reason", sa.Text(), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("idempotency_key", sa.String(80), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("applied_profile_id", sa.Integer(), nullable=True),
        # evidence: written once at send / signature, never updated
        sa.Column("terms_snapshot", postgresql.JSONB(), nullable=True),
        sa.Column("terms_sha256", sa.String(64), nullable=True),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("template_code", sa.String(40), nullable=True),
        sa.Column("template_version", sa.String(20), nullable=True),
        sa.Column("template_sha256", sa.String(64), nullable=True),
        sa.Column("unsigned_pdf_key", sa.Text(), nullable=True),
        sa.Column("unsigned_pdf_sha256", sa.String(64), nullable=True),
        sa.Column("signed_pdf_key", sa.Text(), nullable=True),
        sa.Column("signed_pdf_sha256", sa.String(64), nullable=True),
        sa.Column("email_status", sa.String(10), nullable=False, server_default="pending"),
        sa.Column("email_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_email_error", sa.Text(), nullable=True),
        sa.Column("last_email_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "id", name="uq_compensation_agreements_tenant_id_id"),
        sa.ForeignKeyConstraint(["tenant_id", "supersedes_agreement_id"], ["compensation_agreements.tenant_id", "compensation_agreements.id"],
                                name="fk_compensation_agreements_tenant_supersedes", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "application_id"], ["person_applications.tenant_id", "person_applications.id"],
                                name="fk_compensation_agreements_tenant_application", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "person_id"], ["people.tenant_id", "people.id"],
                                name="fk_compensation_agreements_tenant_person", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["applied_profile_id"], ["compensation_profiles.id"],
                                name="fk_compensation_agreements_applied_profile", ondelete="RESTRICT"),
        sa.CheckConstraint("kind IN ('initial_hire', 'compensation_change')", name="ck_compensation_agreements_kind"),
        sa.CheckConstraint("agreement_no > 0", name="ck_compensation_agreements_no_positive"),
        sa.CheckConstraint(
            "status IN ('draft', 'sent', 'accepted', 'declined', 'withdrawn', 'expired', 'superseded')",
            name="ck_compensation_agreements_status"),
        sa.CheckConstraint("application_id IS NOT NULL OR person_id IS NOT NULL", name="ck_compensation_agreements_subject"),
        sa.CheckConstraint(
            "(kind = 'initial_hire' AND application_id IS NOT NULL) OR (kind = 'compensation_change' AND person_id IS NOT NULL AND application_id IS NULL)",
            name="ck_compensation_agreements_kind_subject"),
        sa.CheckConstraint("supersedes_agreement_id IS NULL OR supersedes_agreement_id <> id", name="ck_compensation_agreements_not_self_superseding"),
        sa.CheckConstraint("status NOT IN ('sent', 'accepted') OR (sent_at IS NOT NULL AND expires_at IS NOT NULL)", name="ck_compensation_agreements_sent_has_expiry"),
        sa.CheckConstraint(
            "status NOT IN ('sent', 'accepted', 'declined', 'expired') OR (terms_snapshot IS NOT NULL AND terms_sha256 IS NOT NULL AND effective_from IS NOT NULL "
            "AND template_code IS NOT NULL AND template_version IS NOT NULL AND template_sha256 IS NOT NULL "
            "AND unsigned_pdf_key IS NOT NULL AND unsigned_pdf_sha256 IS NOT NULL)",
            name="ck_compensation_agreements_terms_locked_at_send"),
        sa.CheckConstraint("status <> 'accepted' OR (accepted_at IS NOT NULL AND signed_pdf_key IS NOT NULL AND signed_pdf_sha256 IS NOT NULL)", name="ck_compensation_agreements_accepted_evidence"),
        sa.CheckConstraint("status <> 'declined' OR responded_at IS NOT NULL", name="ck_compensation_agreements_declined_time"),
        sa.CheckConstraint("status <> 'withdrawn' OR (withdrawn_at IS NOT NULL AND withdraw_reason IS NOT NULL)", name="ck_compensation_agreements_withdrawn_evidence"),
        sa.CheckConstraint("(signed_pdf_key IS NULL) = (signed_pdf_sha256 IS NULL)", name="ck_compensation_agreements_signed_pdf_pair"),
        sa.CheckConstraint("(unsigned_pdf_key IS NULL) = (unsigned_pdf_sha256 IS NULL)", name="ck_compensation_agreements_unsigned_pdf_pair"),
        sa.CheckConstraint("(applied_at IS NULL) = (applied_profile_id IS NULL)", name="ck_compensation_agreements_applied_pair"),
        sa.CheckConstraint("applied_at IS NULL OR status IN ('accepted', 'superseded')", name="ck_compensation_agreements_applied_only_when_accepted"),
        sa.CheckConstraint("email_status IN ('pending', 'sent', 'failed')", name="ck_compensation_agreements_email_status"),
        sa.CheckConstraint("email_attempts >= 0", name="ck_compensation_agreements_email_attempts"),
        _hash_check("compensation_agreements", "terms_sha256"),
        _hash_check("compensation_agreements", "template_sha256"),
        _hash_check("compensation_agreements", "unsigned_pdf_sha256"),
        _hash_check("compensation_agreements", "signed_pdf_sha256"),
    )
    op.create_index("uq_compensation_agreements_application_no", "compensation_agreements", ["tenant_id", "application_id", "agreement_no"],
                    unique=True, postgresql_where=sa.text("application_id IS NOT NULL"))
    op.create_index("uq_compensation_agreements_person_no", "compensation_agreements", ["tenant_id", "person_id", "agreement_no"],
                    unique=True, postgresql_where=sa.text("person_id IS NOT NULL"))
    op.create_index("uq_compensation_agreements_idempotency", "compensation_agreements", ["tenant_id", "idempotency_key"],
                    unique=True, postgresql_where=sa.text("idempotency_key IS NOT NULL"))
    for subject in ("application_id", "person_id"):
        short = subject.replace("_id", "")
        op.create_index(f"uq_comp_agr_one_sent_{short}", "compensation_agreements", ["tenant_id", subject],
                        unique=True, postgresql_where=sa.text(f"status = 'sent' AND {subject} IS NOT NULL"))
        op.create_index(f"uq_comp_agr_one_unapplied_accepted_{short}", "compensation_agreements", ["tenant_id", subject],
                        unique=True, postgresql_where=sa.text(f"status = 'accepted' AND applied_at IS NULL AND {subject} IS NOT NULL"))
        op.create_index(f"ix_compensation_agreements_{short}", "compensation_agreements", ["tenant_id", subject, "status"],
                        postgresql_where=sa.text(f"{subject} IS NOT NULL"))

    op.execute("""
        CREATE FUNCTION public.compensation_agreements_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'compensation_agreements is immutable history: DELETE refused';
            END IF;
            IF TG_OP = 'INSERT' THEN
                IF NEW.application_id IS NOT NULL AND NEW.person_id IS NOT NULL AND NOT EXISTS (
                    SELECT 1 FROM public.person_applications a
                    WHERE a.tenant_id = NEW.tenant_id AND a.id = NEW.application_id AND a.person_id = NEW.person_id) THEN
                    RAISE EXCEPTION 'agreement application % and person % are not the same hiring relationship', NEW.application_id, NEW.person_id;
                END IF;
                RETURN NEW;
            END IF;
            -- UPDATE: identity never changes; the person link may be set once (final approval) and must match the application
            IF NEW.id <> OLD.id OR NEW.tenant_id <> OLD.tenant_id OR NEW.kind <> OLD.kind OR NEW.agreement_no <> OLD.agreement_no
               OR NEW.application_id IS DISTINCT FROM OLD.application_id
               OR NEW.supersedes_agreement_id IS DISTINCT FROM OLD.supersedes_agreement_id
               OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
                RAISE EXCEPTION 'compensation_agreements identity columns are immutable';
            END IF;
            IF OLD.person_id IS NOT NULL AND NEW.person_id IS DISTINCT FROM OLD.person_id THEN
                RAISE EXCEPTION 'compensation_agreements.person_id is already linked and cannot change';
            END IF;
            IF NEW.person_id IS NOT NULL AND NEW.application_id IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM public.person_applications a
                WHERE a.tenant_id = NEW.tenant_id AND a.id = NEW.application_id AND a.person_id = NEW.person_id) THEN
                RAISE EXCEPTION 'agreement application % and person % are not the same hiring relationship', NEW.application_id, NEW.person_id;
            END IF;
            -- evidence is written once: terms lock at send, signed evidence at signature
            IF (OLD.terms_snapshot IS NOT NULL AND NEW.terms_snapshot IS DISTINCT FROM OLD.terms_snapshot)
               OR (OLD.terms_sha256 IS NOT NULL AND NEW.terms_sha256 IS DISTINCT FROM OLD.terms_sha256)
               OR (OLD.effective_from IS NOT NULL AND NEW.effective_from IS DISTINCT FROM OLD.effective_from)
               OR (OLD.template_code IS NOT NULL AND NEW.template_code IS DISTINCT FROM OLD.template_code)
               OR (OLD.template_version IS NOT NULL AND NEW.template_version IS DISTINCT FROM OLD.template_version)
               OR (OLD.template_sha256 IS NOT NULL AND NEW.template_sha256 IS DISTINCT FROM OLD.template_sha256)
               OR (OLD.unsigned_pdf_key IS NOT NULL AND NEW.unsigned_pdf_key IS DISTINCT FROM OLD.unsigned_pdf_key)
               OR (OLD.unsigned_pdf_sha256 IS NOT NULL AND NEW.unsigned_pdf_sha256 IS DISTINCT FROM OLD.unsigned_pdf_sha256)
               OR (OLD.signed_pdf_key IS NOT NULL AND NEW.signed_pdf_key IS DISTINCT FROM OLD.signed_pdf_key)
               OR (OLD.signed_pdf_sha256 IS NOT NULL AND NEW.signed_pdf_sha256 IS DISTINCT FROM OLD.signed_pdf_sha256)
               OR (OLD.accepted_at IS NOT NULL AND NEW.accepted_at IS DISTINCT FROM OLD.accepted_at)
               OR (OLD.sent_at IS NOT NULL AND NEW.sent_at IS DISTINCT FROM OLD.sent_at)
               OR (OLD.expires_at IS NOT NULL AND NEW.expires_at IS DISTINCT FROM OLD.expires_at)
               OR (OLD.applied_at IS NOT NULL AND (NEW.applied_at IS DISTINCT FROM OLD.applied_at OR NEW.applied_profile_id IS DISTINCT FROM OLD.applied_profile_id)) THEN
                RAISE EXCEPTION 'compensation_agreements evidence is write-once and cannot be modified';
            END IF;
            -- status only moves forward: terminal states stay terminal; a draft cannot be accepted without being sent
            IF OLD.status IN ('declined', 'withdrawn', 'expired', 'superseded') AND NEW.status <> OLD.status THEN
                RAISE EXCEPTION 'agreement status % is terminal', OLD.status;
            END IF;
            IF OLD.status = 'accepted' AND NEW.status NOT IN ('accepted', 'withdrawn', 'superseded') THEN
                RAISE EXCEPTION 'an accepted agreement can only be withdrawn or superseded';
            END IF;
            IF OLD.status = 'sent' AND NEW.status = 'draft' THEN
                RAISE EXCEPTION 'a sent agreement cannot return to draft: revise it as a new version';
            END IF;
            IF OLD.status = 'draft' AND NEW.status = 'accepted' THEN
                RAISE EXCEPTION 'a draft agreement cannot be accepted without being sent';
            END IF;
            NEW.updated_at := now();
            RETURN NEW;
        END $$;
    """)
    op.execute("CREATE TRIGGER trg_compensation_agreements_guard BEFORE INSERT OR UPDATE OR DELETE ON public.compensation_agreements "
               "FOR EACH ROW EXECUTE FUNCTION public.compensation_agreements_guard()")
    op.execute("CREATE FUNCTION public.append_only_no_truncate() RETURNS trigger LANGUAGE plpgsql AS $$ "
               "BEGIN RAISE EXCEPTION '% is immutable evidence: TRUNCATE refused', TG_TABLE_NAME; END $$")
    op.execute("CREATE TRIGGER trg_compensation_agreements_no_truncate BEFORE TRUNCATE ON public.compensation_agreements "
               "FOR EACH STATEMENT EXECUTE FUNCTION public.append_only_no_truncate()")

    # ------------------------------------------------------------------ application_access_tokens (extended)
    op.alter_column("application_access_tokens", "application_id", existing_type=sa.BigInteger(), nullable=True)
    op.add_column("application_access_tokens", sa.Column("agreement_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        "fk_application_access_tokens_tenant_agreement", "application_access_tokens", "compensation_agreements",
        ["tenant_id", "agreement_id"], ["tenant_id", "id"], ondelete="RESTRICT")
    op.create_index("ix_application_access_tokens_tenant_agreement_id", "application_access_tokens", ["tenant_id", "agreement_id"],
                    postgresql_where=sa.text("agreement_id IS NOT NULL"))
    op.create_check_constraint(
        "ck_application_access_tokens_purpose_subject", "application_access_tokens",
        "(purpose = 'agreement' AND agreement_id IS NOT NULL AND application_id IS NULL) "
        "OR (purpose <> 'agreement' AND application_id IS NOT NULL AND agreement_id IS NULL)")
    op.create_check_constraint(
        "ck_application_access_tokens_agreement_hash_only", "application_access_tokens",
        "purpose <> 'agreement' OR (token_hash IS NOT NULL AND token IS NULL)")

    # ------------------------------------------------------------------ agreement_signatures
    op.create_table(
        "agreement_signatures",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("agreement_id", sa.BigInteger(), nullable=False),
        sa.Column("access_token_id", sa.BigInteger(), nullable=True),
        sa.Column("signer_name", sa.String(200), nullable=False),
        sa.Column("method", sa.String(8), nullable=False),
        sa.Column("drawn_signature_key", sa.Text(), nullable=True),
        sa.Column("drawn_signature_sha256", sa.String(64), nullable=True),
        sa.Column("consent_text_version", sa.String(40), nullable=False),
        sa.Column("consent_text_sha256", sa.String(64), nullable=False),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("presented_pdf_sha256", sa.String(64), nullable=False),
        sa.Column("signed_pdf_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "id", name="uq_agreement_signatures_tenant_id_id"),
        sa.UniqueConstraint("tenant_id", "agreement_id", name="uq_agreement_signatures_one_per_agreement"),
        sa.ForeignKeyConstraint(["tenant_id", "agreement_id"], ["compensation_agreements.tenant_id", "compensation_agreements.id"],
                                name="fk_agreement_signatures_tenant_agreement", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "access_token_id"], ["application_access_tokens.tenant_id", "application_access_tokens.id"],
                                name="fk_agreement_signatures_tenant_token", ondelete="RESTRICT"),
        sa.CheckConstraint("method IN ('typed', 'drawn')", name="ck_agreement_signatures_method"),
        sa.CheckConstraint("btrim(signer_name) <> ''", name="ck_agreement_signatures_signer_name"),
        sa.CheckConstraint(
            "(method = 'drawn' AND drawn_signature_key IS NOT NULL AND drawn_signature_sha256 IS NOT NULL) "
            "OR (method = 'typed' AND drawn_signature_key IS NULL AND drawn_signature_sha256 IS NULL)",
            name="ck_agreement_signatures_method_evidence"),
        _hash_check("agreement_signatures", "drawn_signature_sha256"),
        _hash_check("agreement_signatures", "consent_text_sha256", nullable=False),
        _hash_check("agreement_signatures", "presented_pdf_sha256", nullable=False),
        _hash_check("agreement_signatures", "signed_pdf_sha256", nullable=False),
    )
    op.execute("""
        CREATE FUNCTION public.agreement_signatures_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP <> 'INSERT' THEN
                RAISE EXCEPTION 'agreement_signatures is append-only signed evidence: % refused', TG_OP;
            END IF;
            IF NOT EXISTS (
                SELECT 1 FROM public.compensation_agreements g
                WHERE g.tenant_id = NEW.tenant_id AND g.id = NEW.agreement_id AND g.status = 'accepted'
                  AND g.signed_pdf_sha256 = NEW.signed_pdf_sha256 AND g.unsigned_pdf_sha256 = NEW.presented_pdf_sha256) THEN
                RAISE EXCEPTION 'a signature can only be recorded for an accepted agreement whose presented and signed PDF hashes match';
            END IF;
            IF NEW.access_token_id IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM public.application_access_tokens t
                WHERE t.tenant_id = NEW.tenant_id AND t.id = NEW.access_token_id AND t.agreement_id = NEW.agreement_id) THEN
                RAISE EXCEPTION 'the access token does not belong to this agreement version';
            END IF;
            RETURN NEW;
        END $$;
    """)
    op.execute("CREATE TRIGGER trg_agreement_signatures_guard BEFORE INSERT OR UPDATE OR DELETE ON public.agreement_signatures "
               "FOR EACH ROW EXECUTE FUNCTION public.agreement_signatures_guard()")
    op.execute("CREATE TRIGGER trg_agreement_signatures_no_truncate BEFORE TRUNCATE ON public.agreement_signatures "
               "FOR EACH STATEMENT EXECUTE FUNCTION public.append_only_no_truncate()")

    # ------------------------------------------------------------------ payee_bank_accounts
    op.create_table(
        "payee_bank_accounts",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("payee_id", sa.Integer(), nullable=True),
        sa.Column("application_id", sa.BigInteger(), nullable=True),
        sa.Column("account_holder_name", sa.String(200), nullable=False),
        sa.Column("account_encrypted", sa.Text(), nullable=False),
        sa.Column("account_last4", sa.String(4), nullable=False),
        sa.Column("key_version", sa.SmallInteger(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(10), nullable=False, server_default="active"),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("replaced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_id", sa.BigInteger(), nullable=True),
        sa.Column("void_cheque_document_id", sa.Integer(), nullable=True),
        sa.Column("captured_by", sa.String(16), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "id", name="uq_payee_bank_accounts_tenant_id_id"),
        sa.ForeignKeyConstraint(["tenant_id", "payee_id"], ["payees.tenant_id", "payees.id"],
                                name="fk_payee_bank_accounts_tenant_payee", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "application_id"], ["person_applications.tenant_id", "person_applications.id"],
                                name="fk_payee_bank_accounts_tenant_application", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "replaced_by_id"], ["payee_bank_accounts.tenant_id", "payee_bank_accounts.id"],
                                name="fk_payee_bank_accounts_tenant_replaced_by", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["void_cheque_document_id"], ["people_documents.id"],
                                name="fk_payee_bank_accounts_void_cheque_document", ondelete="RESTRICT"),
        sa.CheckConstraint("payee_id IS NOT NULL OR application_id IS NOT NULL", name="ck_payee_bank_accounts_subject"),
        sa.CheckConstraint("btrim(account_holder_name) <> ''", name="ck_payee_bank_accounts_holder"),
        sa.CheckConstraint("btrim(account_encrypted) <> ''", name="ck_payee_bank_accounts_encrypted_present"),
        sa.CheckConstraint("account_last4 ~ '^[0-9]{4}$'", name="ck_payee_bank_accounts_last4"),
        sa.CheckConstraint("key_version >= 1", name="ck_payee_bank_accounts_key_version"),
        sa.CheckConstraint("status IN ('active', 'replaced')", name="ck_payee_bank_accounts_status"),
        sa.CheckConstraint("captured_by IN ('applicant_link', 'staff')", name="ck_payee_bank_accounts_captured_by"),
        sa.CheckConstraint("(status = 'replaced') = (replaced_at IS NOT NULL)", name="ck_payee_bank_accounts_replaced_pair"),
        sa.CheckConstraint("replaced_by_id IS NULL OR (status = 'replaced' AND replaced_by_id <> id)", name="ck_payee_bank_accounts_replaced_by"),
    )
    op.create_index("uq_payee_bank_accounts_payee_effective", "payee_bank_accounts", ["tenant_id", "payee_id", "effective_from"],
                    unique=True, postgresql_where=sa.text("status = 'active' AND payee_id IS NOT NULL"))
    op.create_index("uq_payee_bank_accounts_application_effective", "payee_bank_accounts", ["tenant_id", "application_id", "effective_from"],
                    unique=True, postgresql_where=sa.text("status = 'active' AND application_id IS NOT NULL"))
    op.execute("""
        CREATE FUNCTION public.payee_bank_accounts_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'payee_bank_accounts keeps history: DELETE refused';
            END IF;
            IF NEW.id <> OLD.id OR NEW.tenant_id <> OLD.tenant_id OR NEW.account_holder_name <> OLD.account_holder_name
               OR NEW.account_encrypted <> OLD.account_encrypted OR NEW.account_last4 <> OLD.account_last4
               OR NEW.key_version <> OLD.key_version OR NEW.effective_from <> OLD.effective_from
               OR NEW.captured_by <> OLD.captured_by OR NEW.created_at <> OLD.created_at
               OR NEW.application_id IS DISTINCT FROM OLD.application_id
               OR (OLD.payee_id IS NOT NULL AND NEW.payee_id IS DISTINCT FROM OLD.payee_id)
               OR (OLD.void_cheque_document_id IS NOT NULL AND NEW.void_cheque_document_id IS DISTINCT FROM OLD.void_cheque_document_id) THEN
                RAISE EXCEPTION 'payee_bank_accounts account data is write-once; only the payee link (once), status and replacement fields change';
            END IF;
            IF OLD.status = 'replaced' AND NEW.status <> 'replaced' THEN
                RAISE EXCEPTION 'a replaced bank account cannot be reactivated: add a new effective-dated row';
            END IF;
            RETURN NEW;
        END $$;
    """)
    op.execute("CREATE TRIGGER trg_payee_bank_accounts_guard BEFORE UPDATE OR DELETE ON public.payee_bank_accounts "
               "FOR EACH ROW EXECUTE FUNCTION public.payee_bank_accounts_guard()")
    op.execute("CREATE TRIGGER trg_payee_bank_accounts_no_truncate BEFORE TRUNCATE ON public.payee_bank_accounts "
               "FOR EACH STATEMENT EXECUTE FUNCTION public.append_only_no_truncate()")

    # ------------------------------------------------------------------ person_tax_claims
    op.create_table(
        "person_tax_claims",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("person_id", sa.BigInteger(), nullable=True),
        sa.Column("application_id", sa.BigInteger(), nullable=True),
        sa.Column("jurisdiction", sa.String(3), nullable=False),
        sa.Column("tax_year", sa.SmallInteger(), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("total_claim_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("verification_status", sa.String(12), nullable=False, server_default="unverified"),
        sa.Column("amount_source", sa.String(16), nullable=True),
        sa.Column("form_kind", sa.String(8), nullable=False),
        sa.Column("submitted_via", sa.String(16), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("employee_confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_document_id", sa.Integer(), nullable=True),
        sa.Column("source_application_document_key", sa.Text(), nullable=True),
        sa.Column("source_form_sha256", sa.String(64), nullable=False),
        sa.Column("template_form_code", sa.String(20), nullable=True),
        sa.Column("template_revision", sa.String(40), nullable=True),
        sa.Column("template_year", sa.SmallInteger(), nullable=True),
        sa.Column("template_jurisdiction", sa.String(3), nullable=True),
        sa.Column("template_sha256", sa.String(64), nullable=True),
        sa.Column("status", sa.String(10), nullable=False, server_default="current"),
        sa.Column("superseded_by_id", sa.BigInteger(), nullable=True),
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "id", name="uq_person_tax_claims_tenant_id_id"),
        sa.ForeignKeyConstraint(["tenant_id", "person_id"], ["people.tenant_id", "people.id"],
                                name="fk_person_tax_claims_tenant_person", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "application_id"], ["person_applications.tenant_id", "person_applications.id"],
                                name="fk_person_tax_claims_tenant_application", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "superseded_by_id"], ["person_tax_claims.tenant_id", "person_tax_claims.id"],
                                name="fk_person_tax_claims_tenant_superseded_by", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["source_document_id"], ["people_documents.id"],
                                name="fk_person_tax_claims_source_document", ondelete="RESTRICT"),
        sa.CheckConstraint("person_id IS NOT NULL OR application_id IS NOT NULL", name="ck_person_tax_claims_subject"),
        sa.CheckConstraint("jurisdiction ~ '^[A-Z]{2}$' OR jurisdiction = 'FED'", name="ck_person_tax_claims_jurisdiction"),
        sa.CheckConstraint("tax_year BETWEEN 2000 AND 2100", name="ck_person_tax_claims_tax_year"),
        sa.CheckConstraint("total_claim_amount IS NULL OR total_claim_amount >= 0", name="ck_person_tax_claims_amount"),
        sa.CheckConstraint("verification_status IN ('unverified', 'verified', 'unreadable')", name="ck_person_tax_claims_verification_status"),
        sa.CheckConstraint("amount_source IS NULL OR amount_source IN ('pdf_field', 'ai_extraction', 'employee_entered')", name="ck_person_tax_claims_amount_source"),
        sa.CheckConstraint("form_kind IN ('fillable', 'scanned')", name="ck_person_tax_claims_form_kind"),
        sa.CheckConstraint("submitted_via IN ('applicant_link', 'employee_portal')", name="ck_person_tax_claims_submitted_via_not_hr"),
        sa.CheckConstraint(
            "verification_status <> 'verified' OR (total_claim_amount IS NOT NULL AND employee_confirmed_at IS NOT NULL AND amount_source IS NOT NULL)",
            name="ck_person_tax_claims_verified_evidence"),
        sa.CheckConstraint("verification_status <> 'unreadable' OR total_claim_amount IS NULL", name="ck_person_tax_claims_unreadable_has_no_amount"),
        sa.CheckConstraint("status IN ('current', 'superseded')", name="ck_person_tax_claims_status"),
        sa.CheckConstraint("(status = 'superseded') = (superseded_at IS NOT NULL)", name="ck_person_tax_claims_superseded_pair"),
        sa.CheckConstraint("superseded_by_id IS NULL OR (status = 'superseded' AND superseded_by_id <> id)", name="ck_person_tax_claims_superseded_by"),
        sa.CheckConstraint("source_document_id IS NOT NULL OR source_application_document_key IS NOT NULL", name="ck_person_tax_claims_source_present"),
        sa.CheckConstraint(
            "(template_form_code IS NULL AND template_revision IS NULL AND template_year IS NULL AND template_jurisdiction IS NULL AND template_sha256 IS NULL) "
            "OR (template_form_code IS NOT NULL AND template_revision IS NOT NULL AND template_year IS NOT NULL AND template_jurisdiction IS NOT NULL AND template_sha256 IS NOT NULL)",
            name="ck_person_tax_claims_template_group"),
        _hash_check("person_tax_claims", "source_form_sha256", nullable=False),
        _hash_check("person_tax_claims", "template_sha256"),
    )
    for subject in ("person_id", "application_id"):
        short = subject.replace("_id", "")
        op.create_index(f"uq_person_tax_claims_current_{short}", "person_tax_claims",
                        ["tenant_id", subject, "jurisdiction", "tax_year", "effective_date"], unique=True,
                        postgresql_where=sa.text(f"status = 'current' AND {subject} IS NOT NULL"))
    op.execute("""
        CREATE FUNCTION public.person_tax_claims_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'person_tax_claims keeps history: DELETE refused';
            END IF;
            IF NEW.id <> OLD.id OR NEW.tenant_id <> OLD.tenant_id OR NEW.jurisdiction <> OLD.jurisdiction
               OR NEW.tax_year <> OLD.tax_year OR NEW.effective_date <> OLD.effective_date
               OR NEW.form_kind <> OLD.form_kind OR NEW.submitted_via <> OLD.submitted_via OR NEW.submitted_at <> OLD.submitted_at
               OR NEW.source_form_sha256 <> OLD.source_form_sha256 OR NEW.created_at <> OLD.created_at
               OR NEW.application_id IS DISTINCT FROM OLD.application_id
               OR (OLD.person_id IS NOT NULL AND NEW.person_id IS DISTINCT FROM OLD.person_id)
               OR (OLD.total_claim_amount IS NOT NULL AND NEW.total_claim_amount IS DISTINCT FROM OLD.total_claim_amount)
               OR (OLD.source_document_id IS NOT NULL AND NEW.source_document_id IS DISTINCT FROM OLD.source_document_id)
               OR (OLD.source_application_document_key IS NOT NULL AND NEW.source_application_document_key IS DISTINCT FROM OLD.source_application_document_key)
               OR (OLD.template_sha256 IS NOT NULL AND (NEW.template_sha256 IS DISTINCT FROM OLD.template_sha256 OR NEW.template_form_code IS DISTINCT FROM OLD.template_form_code
                   OR NEW.template_revision IS DISTINCT FROM OLD.template_revision OR NEW.template_year IS DISTINCT FROM OLD.template_year
                   OR NEW.template_jurisdiction IS DISTINCT FROM OLD.template_jurisdiction))
               OR (OLD.employee_confirmed_at IS NOT NULL AND NEW.employee_confirmed_at IS DISTINCT FROM OLD.employee_confirmed_at) THEN
                RAISE EXCEPTION 'person_tax_claims declaration evidence is write-once; a new signed form creates a new row';
            END IF;
            IF OLD.status = 'superseded' AND NEW.status <> 'superseded' THEN
                RAISE EXCEPTION 'a superseded tax declaration cannot become current again';
            END IF;
            RETURN NEW;
        END $$;
    """)
    op.execute("CREATE TRIGGER trg_person_tax_claims_guard BEFORE UPDATE OR DELETE ON public.person_tax_claims "
               "FOR EACH ROW EXECUTE FUNCTION public.person_tax_claims_guard()")
    op.execute("CREATE TRIGGER trg_person_tax_claims_no_truncate BEFORE TRUNCATE ON public.person_tax_claims "
               "FOR EACH STATEMENT EXECUTE FUNCTION public.append_only_no_truncate()")


def downgrade() -> None:
    for t in ("person_tax_claims", "payee_bank_accounts", "agreement_signatures"):
        op.execute(f"DROP TABLE public.{t}")
        op.execute(f"DROP FUNCTION IF EXISTS public.{t}_guard()")
    op.drop_constraint("ck_application_access_tokens_agreement_hash_only", "application_access_tokens", type_="check")
    op.drop_constraint("ck_application_access_tokens_purpose_subject", "application_access_tokens", type_="check")
    op.drop_index("ix_application_access_tokens_tenant_agreement_id", table_name="application_access_tokens")
    op.drop_constraint("fk_application_access_tokens_tenant_agreement", "application_access_tokens", type_="foreignkey")
    op.drop_column("application_access_tokens", "agreement_id")
    # application_id back to NOT NULL only works when no agreement token remains (they are removed with the agreements below)
    op.execute("DELETE FROM public.application_access_tokens WHERE application_id IS NULL")
    op.alter_column("application_access_tokens", "application_id", existing_type=sa.BigInteger(), nullable=False)
    op.execute("DROP TRIGGER trg_compensation_agreements_guard ON public.compensation_agreements")
    op.execute("DROP TRIGGER trg_compensation_agreements_no_truncate ON public.compensation_agreements")
    op.execute("DROP TABLE public.compensation_agreements")
    op.execute("DROP FUNCTION public.compensation_agreements_guard()")
    op.execute("DROP FUNCTION public.append_only_no_truncate()")
