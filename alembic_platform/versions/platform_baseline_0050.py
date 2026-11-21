"""Platform baseline: the complete Platform schema as of the former revision 0050_platform_admin_login_tables.

Revision ID: platform_baseline_0050
Revises: (none: root of the Platform migration line)

WHY THIS EXISTS (owner direction 2026-11-21): the original Platform chain (now in alembic_platform/history/, files
unmodified) could not build an empty database: it alters tables only the retired legacy alembic/ tree created. A new
installation must reach head with a plain alembic -c alembic_platform.ini upgrade head: this revision creates every
required Platform object (tables, sequences, defaults, primary/unique keys, indexes, foreign keys, check constraints)
with ordinary DDL. No stamp, no copied database, no legacy tree.

WHAT IT DELIBERATELY DOES NOT CREATE (residue that exists only on installations that ran the old history; none is
referenced by any model or code; see app/db/table_ownership.py PLATFORM_PROTECTED and docs/db/DATABASE_ARCHITECTURE.md):
  tables  : plans, plan_features, platform_audit_log, platform_workspace_claims, signup_attempts, signup_otp_tokens,
            slug_reservations
  columns : platform_tenants.{signup_attempt_id, provision_started_at, provision_error, created_from_claim_id} (+ their
            index and the foreign key to platform_workspace_claims), platform_otp_tokens.failed_attempts
  other   : 17 tenant-domain enum types and the view platform_forbidden_tables found in the existing database.

FUTURE MIGRATIONS chain normally: ``down_revision = "platform_baseline_0050"`` (then each new head).
EXISTING DATABASES: the old chain files are not kept in the tree (git history only). A dev database at the former
revision 0050 is rebuilt, not stamped. Only a database whose schema really is the former 0050 (e.g. a restored backup,
see backups/*/trucking_erp.alembic_version.txt) may be moved with the one-time
``alembic -c alembic_platform.ini stamp --purge platform_baseline_0050``. Fresh installations never stamp.
See docs/db/DATABASE_ARCHITECTURE.md.
"""
from __future__ import annotations

from alembic import op

revision = "platform_baseline_0050"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
CREATE TABLE public.global_booking_broker_aliases (
    id integer NOT NULL,
    global_broker_id integer NOT NULL,
    alias character varying(255) NOT NULL,
    is_active boolean DEFAULT true NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.global_booking_broker_aliases_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.global_booking_broker_aliases_id_seq OWNED BY public.global_booking_broker_aliases.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.global_booking_broker_audit_events (
    id integer NOT NULL,
    global_broker_id integer NOT NULL,
    action character varying(64) NOT NULL,
    detail text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.global_booking_broker_audit_events_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.global_booking_broker_audit_events_id_seq OWNED BY public.global_booking_broker_audit_events.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.global_booking_broker_domains (
    id integer NOT NULL,
    global_broker_id integer NOT NULL,
    domain character varying(255) NOT NULL,
    is_active boolean DEFAULT true NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.global_booking_broker_domains_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.global_booking_broker_domains_id_seq OWNED BY public.global_booking_broker_domains.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.global_booking_broker_duplicate_candidates (
    id integer NOT NULL,
    broker_id_low integer NOT NULL,
    broker_id_high integer NOT NULL,
    match_signals text DEFAULT '[]'::text NOT NULL,
    review_status character varying(32) DEFAULT 'open'::character varying NOT NULL,
    duplicate_review_reason_code character varying(64),
    note text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.global_booking_broker_duplicate_candidates_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.global_booking_broker_duplicate_candidates_id_seq OWNED BY public.global_booking_broker_duplicate_candidates.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.global_booking_broker_known_senders (
    id integer NOT NULL,
    global_broker_id integer NOT NULL,
    email_normalized character varying(320) NOT NULL,
    is_active boolean DEFAULT true NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.global_booking_broker_known_senders_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.global_booking_broker_known_senders_id_seq OWNED BY public.global_booking_broker_known_senders.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.global_booking_broker_merge_previews (
    id integer NOT NULL,
    source_global_broker_id integer NOT NULL,
    survivor_global_broker_id integer NOT NULL,
    duplicate_candidate_id integer,
    preview_hash character varying(64) NOT NULL,
    preview_payload text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.global_booking_broker_merge_previews_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.global_booking_broker_merge_previews_id_seq OWNED BY public.global_booking_broker_merge_previews.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.global_booking_brokers (
    id integer NOT NULL,
    name character varying(255) NOT NULL,
    legal_name character varying(500),
    display_name character varying(255),
    mc_number character varying(100),
    dot_number character varying(32),
    canonical_status character varying(32) DEFAULT 'pending'::character varying NOT NULL,
    notes text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    cvor_number character varying(50),
    merged_into_global_broker_id integer,
    merged_at timestamp with time zone
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.global_booking_brokers_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.global_booking_brokers_id_seq OWNED BY public.global_booking_brokers.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.onboarding_token_lookup (
    id integer NOT NULL,
    token character varying(64) NOT NULL,
    tenant_id bigint NOT NULL,
    application_id bigint NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    created_at timestamp with time zone NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.onboarding_token_lookup_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.onboarding_token_lookup_id_seq OWNED BY public.onboarding_token_lookup.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_admin_auth_events (
    id bigint NOT NULL,
    occurred_at timestamp with time zone DEFAULT now() NOT NULL,
    event character varying(32) NOT NULL,
    admin_id integer,
    email_fingerprint character varying(32) NOT NULL,
    ip character varying(45),
    user_agent text
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.platform_admin_auth_events_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.platform_admin_auth_events_id_seq OWNED BY public.platform_admin_auth_events.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_admin_login_challenges (
    id character varying(36) NOT NULL,
    admin_id integer NOT NULL,
    code_hash character varying(64) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    consumed_at timestamp with time zone,
    attempts integer DEFAULT 0 NOT NULL,
    superseded_at timestamp with time zone
);
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_admin_login_fail_streaks (
    id bigint NOT NULL,
    email_fingerprint character varying(32) NOT NULL,
    streak_count integer NOT NULL,
    window_started_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.platform_admin_login_fail_streaks_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.platform_admin_login_fail_streaks_id_seq OWNED BY public.platform_admin_login_fail_streaks.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_admins (
    id integer NOT NULL,
    platform_user_id character varying(36) NOT NULL,
    email character varying(255) NOT NULL,
    password_hash character varying(255) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    is_super_admin boolean DEFAULT false NOT NULL,
    must_change_password boolean DEFAULT false NOT NULL,
    last_login_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    created_by_admin_id integer
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.platform_admins_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.platform_admins_id_seq OWNED BY public.platform_admins.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_extraction_sanitized_patterns (
    id integer NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    broker_family_key character varying(128) NOT NULL,
    field_path character varying(256) NOT NULL,
    source_label_pattern character varying(256) NOT NULL,
    source_section_pattern character varying(256) DEFAULT ''::character varying NOT NULL,
    value_shape_class character varying(64) NOT NULL,
    section_role character varying(64) DEFAULT 'unknown'::character varying NOT NULL,
    positive_count integer DEFAULT 0 NOT NULL,
    negative_count integer DEFAULT 0 NOT NULL,
    confidence numeric(5,4),
    maturity character varying(32) DEFAULT 'observation'::character varying NOT NULL,
    notes text
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.platform_extraction_sanitized_patterns_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.platform_extraction_sanitized_patterns_id_seq OWNED BY public.platform_extraction_sanitized_patterns.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_gmail_mailbox_index (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    gmail_address_norm character varying(255) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.platform_gmail_mailbox_index_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.platform_gmail_mailbox_index_id_seq OWNED BY public.platform_gmail_mailbox_index.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_login_failure_events (
    id bigint NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    tenant_id bigint NOT NULL,
    tenant_slug character varying(63) NOT NULL,
    tenant_auth_mode character varying(20) NOT NULL,
    reason_code character varying(64) NOT NULL,
    email_fingerprint character varying(32) NOT NULL,
    request_id character varying(64),
    request_host character varying(255)
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.platform_login_failure_events_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.platform_login_failure_events_id_seq OWNED BY public.platform_login_failure_events.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_login_otp_challenges (
    id character varying(36) NOT NULL,
    tenant_id bigint NOT NULL,
    email_norm character varying(255) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    password_verified_at timestamp with time zone NOT NULL,
    otp_verified_at timestamp with time zone,
    session_issued_at timestamp with time zone
);
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_login_password_fail_streaks (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    email_fingerprint character varying(32) NOT NULL,
    streak_count integer DEFAULT 0 NOT NULL,
    window_started_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.platform_login_password_fail_streaks_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.platform_login_password_fail_streaks_id_seq OWNED BY public.platform_login_password_fail_streaks.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_login_unlock_step_up_pending (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    email_fingerprint character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.platform_login_unlock_step_up_pending_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.platform_login_unlock_step_up_pending_id_seq OWNED BY public.platform_login_unlock_step_up_pending.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_onboarding_payloads (
    id integer NOT NULL,
    tenant_id integer,
    payload_json jsonb NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    consumed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    status character varying(20) DEFAULT 'PENDING'::character varying NOT NULL,
    updated_at timestamp with time zone,
    public_id character varying(36) NOT NULL,
    normalized_email character varying(255),
    normalized_slug character varying(63)
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.platform_onboarding_payloads_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.platform_onboarding_payloads_id_seq OWNED BY public.platform_onboarding_payloads.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_otp_tokens (
    id integer NOT NULL,
    purpose character varying(50) NOT NULL,
    email character varying(255) NOT NULL,
    user_id character varying(36),
    otp_hash character varying(128) NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    consumed_at timestamp with time zone,
    request_ip character varying(45),
    user_agent text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    onboarding_payload_id integer,
    superseded_at timestamp with time zone,
    tenant_id bigint,
    login_challenge_id character varying(36)
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.platform_otp_tokens_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.platform_otp_tokens_id_seq OWNED BY public.platform_otp_tokens.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_owner_profiles (
    id character varying(36) NOT NULL,
    first_name character varying(100) NOT NULL,
    last_name character varying(100) NOT NULL,
    email character varying(254) NOT NULL,
    email_normalized character varying(254) NOT NULL,
    phone character varying(32) NOT NULL,
    email_verified_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    address_street text,
    address_city character varying(100),
    address_region character varying(100),
    address_postal_code character varying(20),
    address_country character varying(10)
);
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_security_events (
    id integer NOT NULL,
    event_type character varying(50) NOT NULL,
    email character varying(255),
    user_id character varying(36),
    tenant_id integer,
    ip character varying(45),
    user_agent text,
    metadata jsonb,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.platform_security_events_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.platform_security_events_id_seq OWNED BY public.platform_security_events.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_subscriptions (
    id integer NOT NULL,
    tenant_id bigint NOT NULL,
    plan character varying(50) DEFAULT 'TRIAL'::character varying NOT NULL,
    status character varying(50) DEFAULT 'TRIAL_ACTIVE'::character varying NOT NULL,
    trial_ends_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.platform_subscriptions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.platform_subscriptions_id_seq OWNED BY public.platform_subscriptions.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_tenants (
    id integer NOT NULL,
    name character varying(200) NOT NULL,
    slug character varying(150) NOT NULL,
    status character varying(30) DEFAULT 'PROVISIONING'::character varying NOT NULL,
    plan character varying(50),
    modules_enabled jsonb,
    privacy_mode character varying(30) DEFAULT 'standard'::character varying NOT NULL,
    audit_visibility_mode character varying(30) DEFAULT 'tenant_support'::character varying NOT NULL,
    email_provider_type character varying(50) DEFAULT 'platform_smtp'::character varying NOT NULL,
    email_last_tested_at timestamp with time zone,
    email_last_test_result character varying(255),
    db_host character varying(255),
    db_port integer,
    db_name character varying(255),
    db_user character varying(255),
    ssl_mode character varying(30),
    provisioning_mode character varying(20),
    db_status character varying(20) DEFAULT 'NOT_PROVISIONED'::character varying,
    db_last_error text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    db_last_error_at timestamp with time zone,
    provisioned_at timestamp with time zone,
    base_currency character(3) DEFAULT 'USD'::bpchar NOT NULL,
    timezone text DEFAULT 'America/Toronto'::text NOT NULL,
    country_code character(2),
    billing_status text,
    billing_provider text,
    tenant_auth_mode character varying(20) DEFAULT 'platform'::character varying NOT NULL,
    broker_auto_create_from_global boolean DEFAULT true NOT NULL,
    person_setup_ui_mode character varying(20) DEFAULT 'combined'::character varying NOT NULL,
    doc_request_link_expiry_days integer DEFAULT 21 NOT NULL,
    owner_profile_id character varying(36),
    owner_person_user_id character(24),
    CONSTRAINT chk_platform_tenants_base_currency_len CHECK ((char_length(base_currency) = 3))
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.platform_tenants_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.platform_tenants_id_seq OWNED BY public.platform_tenants.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_users (
    id character varying(36) NOT NULL,
    email character varying(255) NOT NULL,
    first_name character varying(100),
    last_name character varying(100),
    phone character varying(50),
    password_hash character varying(255),
    is_email_verified boolean DEFAULT false NOT NULL,
    status character varying(20) DEFAULT 'ACTIVE'::character varying NOT NULL,
    verification_token_hash character varying(128),
    verification_token_expires_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    session_version integer DEFAULT 1 NOT NULL,
    password_reset_token_hash character varying(255),
    password_reset_expires_at timestamp with time zone,
    username character varying(255),
    theme character varying(20) DEFAULT 'dark'::character varying NOT NULL
);
"""
    )
    op.execute(
        """
CREATE TABLE public.platform_workspace_intake_requests (
    id character varying(36) NOT NULL,
    first_name character varying(100) NOT NULL,
    last_name character varying(100) NOT NULL,
    email character varying(255) NOT NULL,
    phone_number character varying(30) NOT NULL,
    selected_package_code character varying(32) NOT NULL,
    status character varying(20) NOT NULL,
    intake_token_hash character varying(64) NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    consumed_at timestamp with time zone,
    continuation_token_hash character varying(64),
    continuation_expires_at timestamp with time zone,
    client_ip_hash character varying(64),
    user_agent_hash character varying(64),
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);
"""
    )
    op.execute(
        """
CREATE TABLE public.reserved_slugs (
    id integer NOT NULL,
    slug character varying(63) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.reserved_slugs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.reserved_slugs_id_seq OWNED BY public.reserved_slugs.id;
"""
    )
    op.execute(
        """
CREATE TABLE public.tenant_integration_secrets (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    integration_type character varying(50) DEFAULT 'email_mailbox'::character varying NOT NULL,
    provider character varying(50) NOT NULL,
    credential_ref character varying(64) NOT NULL,
    encrypted_payload bytea NOT NULL,
    key_version integer DEFAULT 1 NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        """
CREATE SEQUENCE public.tenant_integration_secrets_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        """
ALTER SEQUENCE public.tenant_integration_secrets_id_seq OWNED BY public.tenant_integration_secrets.id;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_aliases ALTER COLUMN id SET DEFAULT nextval('public.global_booking_broker_aliases_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_audit_events ALTER COLUMN id SET DEFAULT nextval('public.global_booking_broker_audit_events_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_domains ALTER COLUMN id SET DEFAULT nextval('public.global_booking_broker_domains_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_duplicate_candidates ALTER COLUMN id SET DEFAULT nextval('public.global_booking_broker_duplicate_candidates_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_known_senders ALTER COLUMN id SET DEFAULT nextval('public.global_booking_broker_known_senders_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_merge_previews ALTER COLUMN id SET DEFAULT nextval('public.global_booking_broker_merge_previews_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_brokers ALTER COLUMN id SET DEFAULT nextval('public.global_booking_brokers_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.onboarding_token_lookup ALTER COLUMN id SET DEFAULT nextval('public.onboarding_token_lookup_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_admin_auth_events ALTER COLUMN id SET DEFAULT nextval('public.platform_admin_auth_events_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_admin_login_fail_streaks ALTER COLUMN id SET DEFAULT nextval('public.platform_admin_login_fail_streaks_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_admins ALTER COLUMN id SET DEFAULT nextval('public.platform_admins_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_extraction_sanitized_patterns ALTER COLUMN id SET DEFAULT nextval('public.platform_extraction_sanitized_patterns_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_gmail_mailbox_index ALTER COLUMN id SET DEFAULT nextval('public.platform_gmail_mailbox_index_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_login_failure_events ALTER COLUMN id SET DEFAULT nextval('public.platform_login_failure_events_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_login_password_fail_streaks ALTER COLUMN id SET DEFAULT nextval('public.platform_login_password_fail_streaks_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_login_unlock_step_up_pending ALTER COLUMN id SET DEFAULT nextval('public.platform_login_unlock_step_up_pending_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_onboarding_payloads ALTER COLUMN id SET DEFAULT nextval('public.platform_onboarding_payloads_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_otp_tokens ALTER COLUMN id SET DEFAULT nextval('public.platform_otp_tokens_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_security_events ALTER COLUMN id SET DEFAULT nextval('public.platform_security_events_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_subscriptions ALTER COLUMN id SET DEFAULT nextval('public.platform_subscriptions_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_tenants ALTER COLUMN id SET DEFAULT nextval('public.platform_tenants_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.reserved_slugs ALTER COLUMN id SET DEFAULT nextval('public.reserved_slugs_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.tenant_integration_secrets ALTER COLUMN id SET DEFAULT nextval('public.tenant_integration_secrets_id_seq'::regclass);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_aliases
    ADD CONSTRAINT global_booking_broker_aliases_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_audit_events
    ADD CONSTRAINT global_booking_broker_audit_events_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_domains
    ADD CONSTRAINT global_booking_broker_domains_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_duplicate_candidates
    ADD CONSTRAINT global_booking_broker_duplicate_candidates_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_known_senders
    ADD CONSTRAINT global_booking_broker_known_senders_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_merge_previews
    ADD CONSTRAINT global_booking_broker_merge_previews_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_brokers
    ADD CONSTRAINT global_booking_brokers_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.onboarding_token_lookup
    ADD CONSTRAINT onboarding_token_lookup_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_admin_auth_events
    ADD CONSTRAINT platform_admin_auth_events_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_admin_login_challenges
    ADD CONSTRAINT platform_admin_login_challenges_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_admin_login_fail_streaks
    ADD CONSTRAINT platform_admin_login_fail_streaks_email_fingerprint_key UNIQUE (email_fingerprint);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_admin_login_fail_streaks
    ADD CONSTRAINT platform_admin_login_fail_streaks_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_admins
    ADD CONSTRAINT platform_admins_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_extraction_sanitized_patterns
    ADD CONSTRAINT platform_extraction_sanitized_patterns_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_gmail_mailbox_index
    ADD CONSTRAINT platform_gmail_mailbox_index_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_login_failure_events
    ADD CONSTRAINT platform_login_failure_events_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_login_otp_challenges
    ADD CONSTRAINT platform_login_otp_challenges_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_login_password_fail_streaks
    ADD CONSTRAINT platform_login_password_fail_streaks_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_login_unlock_step_up_pending
    ADD CONSTRAINT platform_login_unlock_step_up_pending_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_onboarding_payloads
    ADD CONSTRAINT platform_onboarding_payloads_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_otp_tokens
    ADD CONSTRAINT platform_otp_tokens_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_owner_profiles
    ADD CONSTRAINT platform_owner_profiles_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_security_events
    ADD CONSTRAINT platform_security_events_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_subscriptions
    ADD CONSTRAINT platform_subscriptions_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_tenants
    ADD CONSTRAINT platform_tenants_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_users
    ADD CONSTRAINT platform_users_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_workspace_intake_requests
    ADD CONSTRAINT platform_workspace_intake_requests_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.reserved_slugs
    ADD CONSTRAINT reserved_slugs_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.reserved_slugs
    ADD CONSTRAINT reserved_slugs_slug_key UNIQUE (slug);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.tenant_integration_secrets
    ADD CONSTRAINT tenant_integration_secrets_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_duplicate_candidates
    ADD CONSTRAINT uq_global_booking_broker_dup_pair UNIQUE (broker_id_low, broker_id_high);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_gmail_mailbox_index
    ADD CONSTRAINT uq_platform_gmail_mailbox_index_norm UNIQUE (gmail_address_norm);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_owner_profiles
    ADD CONSTRAINT uq_platform_owner_profiles_email_normalized UNIQUE (email_normalized);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_tenants
    ADD CONSTRAINT uq_platform_tenants_slug UNIQUE (slug);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_users
    ADD CONSTRAINT uq_platform_users_email UNIQUE (email);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_workspace_intake_requests
    ADD CONSTRAINT uq_platform_workspace_intake_token_hash UNIQUE (intake_token_hash);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_login_password_fail_streaks
    ADD CONSTRAINT uq_plpfs_tenant_fp UNIQUE (tenant_id, email_fingerprint);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_login_unlock_step_up_pending
    ADD CONSTRAINT uq_plusup_tenant_fp UNIQUE (tenant_id, email_fingerprint);
"""
    )
    op.execute(
        """
CREATE INDEX ix_gbb_dup_candidates_high ON public.global_booking_broker_duplicate_candidates USING btree (broker_id_high);
"""
    )
    op.execute(
        """
CREATE INDEX ix_gbb_dup_candidates_low ON public.global_booking_broker_duplicate_candidates USING btree (broker_id_low);
"""
    )
    op.execute(
        """
CREATE INDEX ix_gbb_dup_candidates_review_status ON public.global_booking_broker_duplicate_candidates USING btree (review_status);
"""
    )
    op.execute(
        """
CREATE INDEX ix_gbb_merge_previews_created ON public.global_booking_broker_merge_previews USING btree (created_at);
"""
    )
    op.execute(
        """
CREATE INDEX ix_gbb_merge_previews_hash ON public.global_booking_broker_merge_previews USING btree (preview_hash);
"""
    )
    op.execute(
        """
CREATE INDEX ix_global_booking_broker_aliases_broker_id ON public.global_booking_broker_aliases USING btree (global_broker_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_global_booking_broker_audit_events_broker_id ON public.global_booking_broker_audit_events USING btree (global_broker_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_global_booking_broker_audit_events_created_at ON public.global_booking_broker_audit_events USING btree (created_at);
"""
    )
    op.execute(
        """
CREATE INDEX ix_global_booking_broker_domains_broker_id ON public.global_booking_broker_domains USING btree (global_broker_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_global_booking_broker_known_senders_broker_id ON public.global_booking_broker_known_senders USING btree (global_broker_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_global_booking_brokers_canonical_status ON public.global_booking_brokers USING btree (canonical_status);
"""
    )
    op.execute(
        """
CREATE INDEX ix_global_booking_brokers_merged_into ON public.global_booking_brokers USING btree (merged_into_global_broker_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_onboarding_token_lookup_application_id ON public.onboarding_token_lookup USING btree (application_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_onboarding_token_lookup_tenant_id ON public.onboarding_token_lookup USING btree (tenant_id);
"""
    )
    op.execute(
        """
CREATE UNIQUE INDEX ix_onboarding_token_lookup_token ON public.onboarding_token_lookup USING btree (token);
"""
    )
    op.execute(
        """
CREATE INDEX ix_otp_tokens_email_created ON public.platform_otp_tokens USING btree (email, created_at);
"""
    )
    op.execute(
        """
CREATE INDEX ix_otp_tokens_onboarding_payload_id ON public.platform_otp_tokens USING btree (onboarding_payload_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_pesp_active ON public.platform_extraction_sanitized_patterns USING btree (is_active);
"""
    )
    op.execute(
        """
CREATE INDEX ix_pesp_broker_family ON public.platform_extraction_sanitized_patterns USING btree (broker_family_key);
"""
    )
    op.execute(
        """
CREATE INDEX ix_pesp_field_path ON public.platform_extraction_sanitized_patterns USING btree (field_path);
"""
    )
    op.execute(
        """
CREATE INDEX ix_pesp_maturity ON public.platform_extraction_sanitized_patterns USING btree (maturity);
"""
    )
    op.execute(
        """
CREATE INDEX ix_pesp_section_role ON public.platform_extraction_sanitized_patterns USING btree (section_role);
"""
    )
    op.execute(
        """
CREATE UNIQUE INDEX ix_pesp_unique_tuples ON public.platform_extraction_sanitized_patterns USING btree (broker_family_key, field_path, source_label_pattern, source_section_pattern, value_shape_class);
"""
    )
    op.execute(
        """
CREATE INDEX ix_pesp_value_shape ON public.platform_extraction_sanitized_patterns USING btree (value_shape_class);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_admin_auth_events_email_fingerprint ON public.platform_admin_auth_events USING btree (email_fingerprint);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_admin_auth_events_event ON public.platform_admin_auth_events USING btree (event);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_admin_auth_events_occurred_at ON public.platform_admin_auth_events USING btree (occurred_at);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_admin_login_challenges_admin_id ON public.platform_admin_login_challenges USING btree (admin_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_admins_created_by_admin_id ON public.platform_admins USING btree (created_by_admin_id);
"""
    )
    op.execute(
        """
CREATE UNIQUE INDEX ix_platform_admins_email ON public.platform_admins USING btree (email);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_admins_platform_user_id ON public.platform_admins USING btree (platform_user_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_gmail_mailbox_index_tenant_id ON public.platform_gmail_mailbox_index USING btree (tenant_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_login_failure_events_created_at ON public.platform_login_failure_events USING btree (created_at);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_login_failure_events_email_fingerprint ON public.platform_login_failure_events USING btree (email_fingerprint);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_login_failure_events_reason_code ON public.platform_login_failure_events USING btree (reason_code);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_login_failure_events_tenant_id ON public.platform_login_failure_events USING btree (tenant_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_login_otp_challenges_tid_email ON public.platform_login_otp_challenges USING btree (tenant_id, email_norm);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_login_password_fail_streaks_tenant_fp ON public.platform_login_password_fail_streaks USING btree (tenant_id, email_fingerprint);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_login_unlock_step_up_pending_tenant_id ON public.platform_login_unlock_step_up_pending USING btree (tenant_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_onboarding_payloads_normalized_email ON public.platform_onboarding_payloads USING btree (normalized_email);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_onboarding_payloads_normalized_slug ON public.platform_onboarding_payloads USING btree (normalized_slug);
"""
    )
    op.execute(
        """
CREATE UNIQUE INDEX ix_platform_onboarding_payloads_public_id ON public.platform_onboarding_payloads USING btree (public_id);
"""
    )
    op.execute(
        """
CREATE UNIQUE INDEX ix_platform_onboarding_payloads_tenant_id ON public.platform_onboarding_payloads USING btree (tenant_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_otp_tokens_login_challenge_id ON public.platform_otp_tokens USING btree (login_challenge_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_otp_tokens_login_step_up_lookup ON public.platform_otp_tokens USING btree (purpose, tenant_id, email);
"""
    )
    op.execute(
        """
CREATE UNIQUE INDEX ix_platform_owner_profiles_email_normalized ON public.platform_owner_profiles USING btree (email_normalized);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_tenants_owner_profile_id ON public.platform_tenants USING btree (owner_profile_id);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_users_username ON public.platform_users USING btree (username);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_workspace_intake_requests_email ON public.platform_workspace_intake_requests USING btree (email);
"""
    )
    op.execute(
        """
CREATE INDEX ix_platform_workspace_intake_requests_status_expires ON public.platform_workspace_intake_requests USING btree (status, expires_at);
"""
    )
    op.execute(
        """
CREATE UNIQUE INDEX ix_tenant_integration_secrets_credential_ref ON public.tenant_integration_secrets USING btree (credential_ref);
"""
    )
    op.execute(
        """
CREATE INDEX ix_tenant_integration_secrets_tenant_type ON public.tenant_integration_secrets USING btree (tenant_id, integration_type);
"""
    )
    op.execute(
        """
CREATE UNIQUE INDEX uq_global_booking_broker_aliases_alias_active ON public.global_booking_broker_aliases USING btree (alias) WHERE (is_active IS TRUE);
"""
    )
    op.execute(
        """
CREATE UNIQUE INDEX uq_global_booking_broker_domains_domain_active ON public.global_booking_broker_domains USING btree (domain) WHERE (is_active IS TRUE);
"""
    )
    op.execute(
        """
CREATE UNIQUE INDEX uq_global_booking_broker_known_senders_email_active ON public.global_booking_broker_known_senders USING btree (email_normalized) WHERE (is_active IS TRUE);
"""
    )
    op.execute(
        """
CREATE UNIQUE INDEX uq_platform_onboarding_payloads_pending_email ON public.platform_onboarding_payloads USING btree (normalized_email) WHERE ((tenant_id IS NULL) AND ((status)::text = 'PENDING'::text) AND (normalized_email IS NOT NULL));
"""
    )
    op.execute(
        """
CREATE UNIQUE INDEX uq_platform_onboarding_payloads_pending_slug ON public.platform_onboarding_payloads USING btree (normalized_slug) WHERE ((tenant_id IS NULL) AND ((status)::text = 'PENDING'::text) AND (normalized_slug IS NOT NULL));
"""
    )
    op.execute(
        """
CREATE UNIQUE INDEX uq_platform_users_username_lower ON public.platform_users USING btree (lower((username)::text)) WHERE (username IS NOT NULL);
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_brokers
    ADD CONSTRAINT fk_global_booking_brokers_merged_into FOREIGN KEY (merged_into_global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_otp_tokens
    ADD CONSTRAINT fk_otp_tokens_onboarding_payload_id FOREIGN KEY (onboarding_payload_id) REFERENCES public.platform_onboarding_payloads(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_otp_tokens
    ADD CONSTRAINT fk_platform_otp_tokens_login_challenge_id FOREIGN KEY (login_challenge_id) REFERENCES public.platform_login_otp_challenges(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_otp_tokens
    ADD CONSTRAINT fk_platform_otp_tokens_tenant_id FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_tenants
    ADD CONSTRAINT fk_platform_tenants_owner_profile_id FOREIGN KEY (owner_profile_id) REFERENCES public.platform_owner_profiles(id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_aliases
    ADD CONSTRAINT global_booking_broker_aliases_global_broker_id_fkey FOREIGN KEY (global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_audit_events
    ADD CONSTRAINT global_booking_broker_audit_events_global_broker_id_fkey FOREIGN KEY (global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_domains
    ADD CONSTRAINT global_booking_broker_domains_global_broker_id_fkey FOREIGN KEY (global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_duplicate_candidates
    ADD CONSTRAINT global_booking_broker_duplicate_candidates_broker_id_high_fkey FOREIGN KEY (broker_id_high) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_duplicate_candidates
    ADD CONSTRAINT global_booking_broker_duplicate_candidates_broker_id_low_fkey FOREIGN KEY (broker_id_low) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_known_senders
    ADD CONSTRAINT global_booking_broker_known_senders_global_broker_id_fkey FOREIGN KEY (global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_merge_previews
    ADD CONSTRAINT global_booking_broker_merge_prev_survivor_global_broker_id_fkey FOREIGN KEY (survivor_global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_merge_previews
    ADD CONSTRAINT global_booking_broker_merge_previe_source_global_broker_id_fkey FOREIGN KEY (source_global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.global_booking_broker_merge_previews
    ADD CONSTRAINT global_booking_broker_merge_preview_duplicate_candidate_id_fkey FOREIGN KEY (duplicate_candidate_id) REFERENCES public.global_booking_broker_duplicate_candidates(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_admin_login_challenges
    ADD CONSTRAINT platform_admin_login_challenges_admin_id_fkey FOREIGN KEY (admin_id) REFERENCES public.platform_admins(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_admins
    ADD CONSTRAINT platform_admins_created_by_admin_id_fkey FOREIGN KEY (created_by_admin_id) REFERENCES public.platform_admins(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_admins
    ADD CONSTRAINT platform_admins_platform_user_id_fkey FOREIGN KEY (platform_user_id) REFERENCES public.platform_users(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_gmail_mailbox_index
    ADD CONSTRAINT platform_gmail_mailbox_index_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_login_failure_events
    ADD CONSTRAINT platform_login_failure_events_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_login_otp_challenges
    ADD CONSTRAINT platform_login_otp_challenges_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_login_password_fail_streaks
    ADD CONSTRAINT platform_login_password_fail_streaks_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_login_unlock_step_up_pending
    ADD CONSTRAINT platform_login_unlock_step_up_pending_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_onboarding_payloads
    ADD CONSTRAINT platform_onboarding_payloads_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_otp_tokens
    ADD CONSTRAINT platform_otp_tokens_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.platform_users(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.platform_subscriptions
    ADD CONSTRAINT platform_subscriptions_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        """
ALTER TABLE ONLY public.tenant_integration_secrets
    ADD CONSTRAINT tenant_integration_secrets_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;
"""
    )


def downgrade() -> None:
    raise NotImplementedError(
        "platform_baseline_0050 is the root of the Platform line and is not reversible; restore from a backup instead."
    )
