"""Tenant baseline: the complete Tenant (company) schema, one root revision.

Revision ID: tenant_baseline
Revises: (none: root of the Tenant migration line)

Owner decision 2026-11-21: the 160 historical Tenant revisions were replaced by this single root; history is not kept in the
tree (git history only). A company database is created by alembic -c alembic_tenant.ini upgrade head (provisioning does
exactly that) and gets every Tenant table, constraint, index, sequence, the people.user_id immutability trigger and the
fuel charge-category reference rows.

Derived from the schema the old chain produced at its last head, MINUS the junk found in the audit: dead driver/employee
tables, the run-date-named employees_legacy_* table, the roles/permissions/role_permissions tables with their hard-coded
tenant_id=1 seed (access is the policy matrix, seeded per company by provisioning), the 13 payroll enum types no table uses,
and the pay_runs / pay_run_items tables (payroll is being redesigned; new tables arrive as ordinary Tenant migrations).
Verified by tests/test_migration_boundary_db.py: autogenerate against the models is empty, tables == app/db/table_ownership.py.

FUTURE MIGRATIONS chain normally: down_revision = "tenant_baseline" (then each new head).
"""
from __future__ import annotations

from alembic import op

revision = "tenant_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        r"""
CREATE TYPE public.gross_calc_type AS ENUM (
    'CPM',
    'PERCENT_REVENUE',
    'FLAT_PER_LOAD',
    'HOURLY',
    'SALARY',
    'HYBRID'
);
"""
    )
    op.execute(
        r"""
CREATE TYPE public.payee_type AS ENUM (
    'DRIVER',
    'CARRIER'
);
"""
    )
    op.execute(
        r"""
CREATE TYPE public.settlement_frequency AS ENUM (
    'WEEKLY',
    'BIWEEKLY',
    'SEMI_MONTHLY',
    'MONTHLY'
);
"""
    )
    op.execute(
        r"""
CREATE TYPE public.worker_type AS ENUM (
    'EMPLOYEE_DRIVER',
    'CONTRACTOR_COMPANY_DRIVER',
    'OWNER_OPERATOR_LEASED_ON',
    'THIRD_PARTY_CARRIER'
);
"""
    )
    op.execute(
        r"""
CREATE FUNCTION public.people_user_id_immutable() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
        BEGIN
          IF OLD.user_id IS DISTINCT FROM NEW.user_id THEN
            RAISE EXCEPTION 'people.user_id is immutable';
          END IF;
          RETURN NEW;
        END;
        $$;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.application_access_tokens (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    application_id bigint NOT NULL,
    token character varying(64),
    token_hash character varying(64),
    expires_at timestamp with time zone NOT NULL,
    revoked_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    purpose character varying(32) DEFAULT 'invite'::character varying NOT NULL,
    completed_at timestamp with time zone
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.application_access_tokens_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.application_access_tokens_id_seq OWNED BY public.application_access_tokens.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.audit_events (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    event_at timestamp with time zone DEFAULT now() NOT NULL,
    actor_type character varying(16) NOT NULL,
    actor_user_id bigint,
    actor_label character varying(128),
    module character varying(32) NOT NULL,
    entity_type character varying(64) NOT NULL,
    entity_id character varying(128) NOT NULL,
    entity_label character varying(256),
    action character varying(64) NOT NULL,
    subaction character varying(64),
    request_id character varying(64),
    correlation_id character varying(64),
    source character varying(32) NOT NULL,
    reason_code character varying(64),
    reason_note text,
    visibility character varying(32) DEFAULT 'normal'::character varying NOT NULL,
    changed_fields jsonb,
    snapshot_before jsonb,
    snapshot_after jsonb,
    context_json jsonb,
    legacy_tenant_audit_log_id bigint,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_audit_events_action_nonempty CHECK ((length((action)::text) > 0)),
    CONSTRAINT ck_audit_events_actor_type CHECK (((actor_type)::text = ANY ((ARRAY['user'::character varying, 'system'::character varying, 'api'::character varying, 'webhook'::character varying, 'job'::character varying, 'import'::character varying])::text[]))),
    CONSTRAINT ck_audit_events_entity_id_nonempty CHECK ((length((entity_id)::text) > 0)),
    CONSTRAINT ck_audit_events_entity_type_nonempty CHECK ((length((entity_type)::text) > 0)),
    CONSTRAINT ck_audit_events_module_nonempty CHECK ((length((module)::text) > 0)),
    CONSTRAINT ck_audit_events_source CHECK (((source)::text = ANY ((ARRAY['ui'::character varying, 'api'::character varying, 'background_job'::character varying, 'webhook'::character varying, 'import'::character varying, 'system_rule'::character varying])::text[]))),
    CONSTRAINT ck_audit_events_visibility CHECK (((visibility)::text = ANY ((ARRAY['normal'::character varying, 'sensitive'::character varying, 'admin_sensitive'::character varying, 'finance_sensitive'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.audit_events_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.audit_events_id_seq OWNED BY public.audit_events.id;
"""
    )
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
CREATE TABLE public.broker_aliases (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    broker_id integer NOT NULL,
    alias character varying(255) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    archived_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    alias_type character varying(32) NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.broker_aliases_id_seq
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
ALTER SEQUENCE public.broker_aliases_id_seq OWNED BY public.broker_aliases.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.broker_contacts (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    broker_id integer NOT NULL,
    name character varying(255) NOT NULL,
    phone character varying(50),
    extension character varying(20),
    email character varying(255),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    is_active boolean NOT NULL,
    archived_at timestamp with time zone,
    first_name character varying(120),
    last_name character varying(120),
    role character varying(120),
    department character varying(120),
    fax character varying(50),
    is_primary boolean NOT NULL,
    notes text
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.broker_contacts_id_seq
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
ALTER SEQUENCE public.broker_contacts_id_seq OWNED BY public.broker_contacts.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.broker_domains (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    broker_id integer NOT NULL,
    domain character varying(255) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    archived_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    is_primary boolean NOT NULL,
    notes text
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.broker_domains_id_seq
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
ALTER SEQUENCE public.broker_domains_id_seq OWNED BY public.broker_domains.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.broker_known_senders (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    broker_id integer NOT NULL,
    email_normalized character varying(320) NOT NULL,
    notes text,
    is_active boolean DEFAULT true NOT NULL,
    archived_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.broker_known_senders_id_seq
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
ALTER SEQUENCE public.broker_known_senders_id_seq OWNED BY public.broker_known_senders.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.brokers (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    name character varying(255) NOT NULL,
    mc_number character varying(100),
    phone character varying(50),
    email character varying(255),
    notes text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    is_active boolean NOT NULL,
    archived_at timestamp with time zone,
    legal_name character varying(500),
    display_name character varying(255),
    dot_number character varying(32),
    scac character varying(16),
    phone_secondary character varying(50),
    email_secondary character varying(255),
    website character varying(512),
    address_line1 character varying(255),
    address_line2 character varying(255),
    address_city character varying(120),
    address_region character varying(120),
    address_postal character varying(32),
    address_country character varying(2),
    classification_notes text,
    internal_notes text,
    intake_blocked boolean DEFAULT false NOT NULL,
    auto_created boolean DEFAULT false NOT NULL,
    auto_create_origin character varying(64),
    auto_create_needs_review boolean DEFAULT false NOT NULL,
    platform_global_broker_id integer
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.brokers_id_seq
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
ALTER SEQUENCE public.brokers_id_seq OWNED BY public.brokers.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.company_profile (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    legal_name character varying(255) NOT NULL,
    address_street character varying(255),
    address_city character varying(100),
    address_region character varying(100),
    address_postal character varying(20),
    address_country character varying(2),
    company_phone character varying(50),
    company_email character varying(255),
    usdot_number character varying(50),
    mc_number character varying(50),
    cvor_number character varying(50),
    operator_license character varying(100),
    hst_number character varying(50),
    w9_storage_key character varying(255),
    w9_original_filename character varying(255),
    setup_completed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.company_profile_id_seq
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
ALTER SEQUENCE public.company_profile_id_seq OWNED BY public.company_profile.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.compensation_profiles (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    payee_id integer NOT NULL,
    effective_from date NOT NULL,
    effective_to date,
    worker_type_snapshot public.worker_type NOT NULL,
    gross_calc_type public.gross_calc_type NOT NULL,
    percent_rate numeric(6,4),
    cpm_loaded numeric(8,4),
    cpm_empty numeric(8,4),
    hourly_rate numeric(10,4),
    salary_amount numeric(12,2),
    flat_amount numeric(12,2),
    dispatch_fee_enabled boolean DEFAULT false NOT NULL,
    dispatch_fee_rate numeric(6,4) DEFAULT 0.0000 NOT NULL,
    dispatch_fee_basis text DEFAULT 'GROSS'::text NOT NULL,
    settlement_frequency public.settlement_frequency DEFAULT 'BIWEEKLY'::public.settlement_frequency NOT NULL,
    allow_negative_settlement boolean DEFAULT true NOT NULL,
    participates_in_fuel_discount_program boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_compensation_profiles_cpm_empty_nonnegative CHECK (((cpm_empty IS NULL) OR (cpm_empty >= (0)::numeric))),
    CONSTRAINT ck_compensation_profiles_cpm_loaded_positive CHECK (((cpm_loaded IS NULL) OR (cpm_loaded > (0)::numeric))),
    CONSTRAINT ck_compensation_profiles_dispatch_fee_rate_fraction CHECK (((dispatch_fee_rate >= (0)::numeric) AND (dispatch_fee_rate <= (1)::numeric))),
    CONSTRAINT ck_compensation_profiles_effective_range CHECK (((effective_to IS NULL) OR (effective_to >= effective_from))),
    CONSTRAINT ck_compensation_profiles_percent_rate_fraction CHECK (((percent_rate IS NULL) OR ((percent_rate > (0)::numeric) AND (percent_rate <= (1)::numeric))))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.compensation_profiles_id_seq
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
ALTER SEQUENCE public.compensation_profiles_id_seq OWNED BY public.compensation_profiles.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.customs_broker_contacts (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    customs_broker_id integer NOT NULL,
    full_name character varying(255) NOT NULL,
    role_label character varying(100),
    phone character varying(50),
    email character varying(255),
    fax character varying(50),
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.customs_broker_contacts_id_seq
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
ALTER SEQUENCE public.customs_broker_contacts_id_seq OWNED BY public.customs_broker_contacts.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.customs_brokers (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    legal_name character varying(255) NOT NULL,
    address_line1 character varying(255),
    address_line2 character varying(255),
    city character varying(100),
    admin_area character varying(50),
    postal_code character varying(20),
    country_code character varying(2),
    phone_primary character varying(50),
    phone_secondary character varying(50),
    fax character varying(50),
    generic_email character varying(255),
    website_url character varying(512),
    notes text,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.customs_brokers_id_seq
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
ALTER SEQUENCE public.customs_brokers_id_seq OWNED BY public.customs_brokers.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.dispatch_trips (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    trip_number character varying(32) NOT NULL,
    job_type character varying(32) NOT NULL,
    status character varying(32) DEFAULT 'active'::character varying NOT NULL,
    load_id integer,
    trailer_move_id integer,
    assigned_at timestamp with time zone DEFAULT now() NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_dispatch_trips_exactly_one_target CHECK (((
CASE
    WHEN (load_id IS NOT NULL) THEN 1
    ELSE 0
END +
CASE
    WHEN (trailer_move_id IS NOT NULL) THEN 1
    ELSE 0
END) = 1)),
    CONSTRAINT ck_dispatch_trips_job_type_matches_fk CHECK (((((job_type)::text = 'freight_load'::text) AND (load_id IS NOT NULL) AND (trailer_move_id IS NULL)) OR (((job_type)::text = 'trailer_move'::text) AND (trailer_move_id IS NOT NULL) AND (load_id IS NULL))))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.dispatch_trips_id_seq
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
ALTER SEQUENCE public.dispatch_trips_id_seq OWNED BY public.dispatch_trips.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.domain_event_outbox (
    id bigint NOT NULL,
    event_id uuid NOT NULL,
    event_type character varying(128) NOT NULL,
    aggregate_type character varying(64) NOT NULL,
    aggregate_id character varying(128) NOT NULL,
    tenant_id integer NOT NULL,
    payload jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    published_at timestamp with time zone,
    attempt_count integer DEFAULT 0 NOT NULL,
    last_error text
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.domain_event_outbox_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.domain_event_outbox_id_seq OWNED BY public.domain_event_outbox.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.people_document_files (
    id integer NOT NULL,
    people_document_id integer NOT NULL,
    storage_key character varying(1024) NOT NULL,
    original_filename character varying(255),
    content_type character varying(100),
    file_size_bytes bigint,
    sha256 character varying(64),
    is_active boolean DEFAULT true NOT NULL,
    uploaded_at timestamp with time zone DEFAULT now() NOT NULL,
    deactivated_at timestamp with time zone,
    deactivated_reason character varying(255),
    tenant_id integer NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.driver_document_files_id_seq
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
ALTER SEQUENCE public.driver_document_files_id_seq OWNED BY public.people_document_files.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.people_documents (
    id integer NOT NULL,
    doc_type character varying(50) NOT NULL,
    title character varying(255),
    document_date date,
    expiry_date date,
    status character varying(30) DEFAULT 'ACTIVE'::character varying NOT NULL,
    notes text,
    is_current boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    is_active boolean NOT NULL,
    deactivated_at timestamp with time zone,
    deactivated_reason character varying(255),
    doc_subtype character varying(50),
    issuing_country_snapshot character varying(10),
    tenant_id integer NOT NULL,
    person_id bigint NOT NULL,
    review_status character varying(20) NOT NULL,
    reviewed_at timestamp with time zone,
    reviewed_by_user_id integer,
    source_application_id bigint
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.driver_documents_id_seq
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
ALTER SEQUENCE public.driver_documents_id_seq OWNED BY public.people_documents.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.driver_equipment_defaults (
    tenant_id integer NOT NULL,
    default_truck_id integer,
    equipment_binding_mode character varying(24) DEFAULT 'pooled'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    person_id bigint NOT NULL,
    CONSTRAINT ck_equipment_defaults_binding_mode CHECK (((equipment_binding_mode)::text = ANY ((ARRAY['dedicated'::character varying, 'owner_bound'::character varying, 'shift_based'::character varying, 'pooled'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.email_intake_qr_extractions (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    thread_id integer NOT NULL,
    message_id integer NOT NULL,
    attachment_id integer,
    raw_value text NOT NULL,
    normalized_value text,
    extracted_from_source_type character varying(32) DEFAULT 'other'::character varying NOT NULL,
    page_number integer,
    format_hint character varying(64),
    decoder_backend character varying(64),
    parse_status character varying(32) DEFAULT 'ok'::character varying NOT NULL,
    confidence numeric(5,2),
    notes text,
    linked_broker_id integer,
    linked_load_id integer,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    workspace_draft_id uuid
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.email_intake_qr_extractions_id_seq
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
ALTER SEQUENCE public.email_intake_qr_extractions_id_seq OWNED BY public.email_intake_qr_extractions.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.email_intake_review_events (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    email_intake_review_id integer NOT NULL,
    event_type character varying(64) NOT NULL,
    actor_kind character varying(24) DEFAULT 'system'::character varying NOT NULL,
    actor_tenant_user_id bigint,
    actor_platform_user_id character varying(64),
    old_value_json json,
    new_value_json json,
    reason_code character varying(128),
    payload_note text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.email_intake_review_events_id_seq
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
ALTER SEQUENCE public.email_intake_review_events_id_seq OWNED BY public.email_intake_review_events.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.email_intake_reviews (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    email_thread_id integer NOT NULL,
    primary_code character varying(128) NOT NULL,
    detail_json json,
    status character varying(32) DEFAULT 'open'::character varying NOT NULL,
    claimed_by_tenant_user_id bigint,
    claimed_at timestamp with time zone,
    resolved_at timestamp with time zone,
    dismissed_at timestamp with time zone,
    last_routing_reason_snapshot text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.email_intake_reviews_id_seq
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
ALTER SEQUENCE public.email_intake_reviews_id_seq OWNED BY public.email_intake_reviews.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.email_message_attachments (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    message_id integer NOT NULL,
    provider character varying(30) NOT NULL,
    external_attachment_id character varying(255) NOT NULL,
    filename character varying(512),
    mime_type character varying(255),
    size_bytes integer,
    is_inline boolean DEFAULT false NOT NULL,
    storage_key character varying(1024),
    download_status character varying(30) DEFAULT 'metadata_only'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    content_sha256 character varying(64)
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.email_message_attachments_id_seq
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
ALTER SEQUENCE public.email_message_attachments_id_seq OWNED BY public.email_message_attachments.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.email_messages (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    thread_id integer NOT NULL,
    provider character varying(30) NOT NULL,
    external_message_id character varying(255) NOT NULL,
    external_thread_id character varying(255) NOT NULL,
    direction character varying(20),
    from_email character varying(320),
    to_json json,
    cc_json json,
    bcc_json json,
    subject character varying(998),
    sent_at timestamp with time zone,
    received_at timestamp with time zone,
    snippet text,
    body_text text,
    body_html text,
    has_attachments boolean DEFAULT false NOT NULL,
    extraction_status character varying(30),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.email_messages_id_seq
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
ALTER SEQUENCE public.email_messages_id_seq OWNED BY public.email_messages.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.email_threads (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    provider character varying(30) NOT NULL,
    external_thread_id character varying(255) NOT NULL,
    subject character varying(998),
    participants_json json,
    snippet text,
    last_message_at timestamp with time zone,
    message_count integer DEFAULT 0 NOT NULL,
    unread_count integer DEFAULT 0 NOT NULL,
    linked_load_id integer,
    status character varying(30) DEFAULT 'active'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    intake_bucket character varying(32) DEFAULT 'needs_review'::character varying NOT NULL,
    confidence_level character varying(16),
    confidence_score numeric(5,2),
    routing_reason text,
    workspace_draft_id uuid,
    CONSTRAINT ck_email_threads_intake_bucket_allowed CHECK (((intake_bucket)::text = ANY ((ARRAY['new_load'::character varying, 'needs_review'::character varying, 'linked'::character varying, 'disregarded'::character varying, 'background'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.email_threads_id_seq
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
ALTER SEQUENCE public.email_threads_id_seq OWNED BY public.email_threads.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.equipment_current_attachments (
    tenant_id integer NOT NULL,
    truck_id integer NOT NULL,
    trailer_id integer,
    confirmed_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    version integer DEFAULT 1 NOT NULL,
    person_id bigint,
    CONSTRAINT ck_equipment_attachments_version_positive CHECK ((version >= 1))
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.extraction_field_learning_events (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    origin_type character varying(32) NOT NULL,
    origin_id bigint NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    field_path character varying(512) NOT NULL,
    event_kind character varying(32) NOT NULL,
    proposed_value_json jsonb,
    final_value_json jsonb,
    previous_value_json jsonb,
    correction_type character varying(32),
    source_label character varying(256),
    source_section character varying(256),
    source_text text,
    source_page integer,
    response_contract character varying(64),
    parser_version character varying(128),
    event_meta jsonb,
    actor_user_id character varying(36)
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.extraction_field_learning_events_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.extraction_field_learning_events_id_seq OWNED BY public.extraction_field_learning_events.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fleet_documents (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    entity_type character varying(20) NOT NULL,
    entity_id integer NOT NULL,
    doc_type character varying(50),
    doc_number character varying(100),
    issued_date date,
    expiry_date date,
    storage_key character varying(512),
    notes text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fleet_documents_id_seq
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
ALTER SEQUENCE public.fleet_documents_id_seq OWNED BY public.fleet_documents.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_bvd (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    import_id uuid NOT NULL,
    row_type text NOT NULL,
    invoice_number text,
    invoice_date text,
    start_date text,
    end_date text,
    due_date text,
    client_name text,
    client_address text,
    client_phone text,
    client_email text,
    card_number text,
    hst_number text,
    qst_number text,
    auth_code text,
    driver_name text,
    unit_number text,
    transaction_date text,
    site_number text,
    site_name text,
    site_city text,
    prov_st text,
    prod text,
    qty text,
    retail text,
    billed text,
    pre_tax_amt text,
    hst text,
    gst text,
    pst text,
    qst text,
    disc_rate text,
    disc_amt text,
    final_amt text,
    cur text,
    row_label text,
    product text,
    final_amount text,
    legend_code text,
    legend_product_name text,
    source_file_name text,
    source_file_sha256 text,
    source_storage_ref text,
    source_page integer,
    source_row_number integer,
    uploaded_at timestamp with time zone,
    uploaded_by text,
    processing_started_at timestamp with time zone,
    processing_completed_at timestamp with time zone,
    processing_duration_ms bigint,
    processed_by text,
    parser_version text,
    parse_status text,
    review_status text,
    reviewed_at timestamp with time zone,
    reviewed_by text,
    review_reason text,
    extraction_warnings jsonb,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    express_code text,
    express_tractor text,
    express_trailer text,
    express_cdl text,
    express_trip_number text,
    amount_cashed text,
    express_fee text,
    payee_raw text,
    notes_raw text
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_bvd_field_correction (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    import_id uuid NOT NULL,
    fuel_bvd_id bigint NOT NULL,
    field_name text NOT NULL,
    extracted_value text NOT NULL,
    reviewed_value text NOT NULL,
    reviewed_by text NOT NULL,
    reviewed_at timestamp with time zone DEFAULT now() NOT NULL,
    correction_reason text
);
"""
    )
    op.execute(
        r"""
ALTER TABLE public.fuel_bvd_field_correction ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.fuel_bvd_field_correction_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);
"""
    )
    op.execute(
        r"""
ALTER TABLE public.fuel_bvd ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.fuel_bvd_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_bvd_import_stage (
    stage_id uuid NOT NULL,
    tenant_id bigint NOT NULL,
    provider_code text DEFAULT 'BVD'::text NOT NULL,
    status text DEFAULT 'ACTIVE'::text NOT NULL,
    source_file_name text,
    source_file_sha256 text,
    source_storage_ref text,
    parser_version text,
    parse_status text,
    extraction_warnings jsonb,
    uploaded_at timestamp with time zone,
    uploaded_by text,
    processing_started_at timestamp with time zone,
    processing_completed_at timestamp with time zone,
    processing_duration_ms bigint,
    invoice_number text,
    invoice_date text,
    start_date text,
    end_date text,
    expires_at timestamp with time zone NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_bvd_stage_field_correction (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    stage_id uuid NOT NULL,
    stage_row_id bigint NOT NULL,
    field_name text NOT NULL,
    extracted_value text NOT NULL,
    reviewed_value text NOT NULL,
    reviewed_by text NOT NULL,
    reviewed_at timestamp with time zone NOT NULL,
    correction_reason text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
ALTER TABLE public.fuel_bvd_stage_field_correction ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.fuel_bvd_stage_field_correction_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_bvd_stage_row (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    stage_id uuid NOT NULL,
    row_type text NOT NULL,
    source_page integer,
    source_row_number integer,
    invoice_number text,
    invoice_date text,
    start_date text,
    end_date text,
    due_date text,
    client_name text,
    client_address text,
    client_phone text,
    client_email text,
    card_number text,
    hst_number text,
    qst_number text,
    auth_code text,
    driver_name text,
    unit_number text,
    transaction_date text,
    site_number text,
    site_name text,
    site_city text,
    prov_st text,
    prod text,
    qty text,
    retail text,
    billed text,
    pre_tax_amt text,
    hst text,
    gst text,
    pst text,
    qst text,
    disc_rate text,
    disc_amt text,
    final_amt text,
    cur text,
    row_label text,
    product text,
    final_amount text,
    legend_code text,
    legend_product_name text,
    express_code text,
    express_tractor text,
    express_trailer text,
    express_cdl text,
    express_trip_number text,
    amount_cashed text,
    express_fee text,
    payee_raw text,
    notes_raw text
);
"""
    )
    op.execute(
        r"""
ALTER TABLE public.fuel_bvd_stage_row ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.fuel_bvd_stage_row_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_card_account_assignments (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    provider_code character varying(40) NOT NULL,
    account_reference character varying(128),
    card_or_account_id character varying(64) NOT NULL,
    truck_id integer,
    owner_operator_payee_id integer,
    effective_from timestamp with time zone NOT NULL,
    effective_to timestamp with time zone,
    reason character varying(255),
    changed_by character varying(36),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    person_id bigint
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_card_account_assignments_id_seq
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
ALTER SEQUENCE public.fuel_card_account_assignments_id_seq OWNED BY public.fuel_card_account_assignments.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_charge_category (
    id integer NOT NULL,
    code character varying(64) NOT NULL,
    display_name character varying(128) NOT NULL,
    description text,
    active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_charge_category_id_seq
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
ALTER SEQUENCE public.fuel_charge_category_id_seq OWNED BY public.fuel_charge_category.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_extraction_corrections (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    batch_id integer NOT NULL,
    entity_type character varying(20) NOT NULL,
    entity_id integer NOT NULL,
    field_name character varying(64) NOT NULL,
    parsed_value jsonb,
    reviewed_value jsonb,
    reason text NOT NULL,
    reviewed_by character varying(36) NOT NULL,
    reviewed_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_fuel_extraction_corrections_entity_type CHECK (((entity_type)::text = ANY ((ARRAY['TRANSACTION'::character varying, 'CONTROL'::character varying])::text[]))),
    CONSTRAINT ck_fuel_extraction_corrections_reason_nonempty CHECK ((char_length(btrim(reason)) > 0))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_extraction_corrections_id_seq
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
ALTER SEQUENCE public.fuel_extraction_corrections_id_seq OWNED BY public.fuel_extraction_corrections.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_manual_entry_stage (
    stage_id uuid NOT NULL,
    tenant_id bigint NOT NULL,
    provider_code text DEFAULT 'MANUAL_ENTRY'::text NOT NULL,
    status text DEFAULT 'ACTIVE'::text NOT NULL,
    entry_method text DEFAULT 'DIRECT'::text NOT NULL,
    draft_json jsonb DEFAULT '{}'::jsonb NOT NULL,
    extraction_raw jsonb,
    validation_snapshot jsonb,
    requires_review boolean DEFAULT false NOT NULL,
    source_file_name text,
    source_file_sha256 text,
    source_storage_ref text,
    uploaded_at timestamp with time zone,
    uploaded_by text,
    processed_batch_id bigint,
    expires_at timestamp with time zone NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_nationwide (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    import_id uuid NOT NULL,
    row_type text NOT NULL,
    account_code text,
    invoice_number text,
    invoice_start_date text,
    invoice_end_date text,
    due_date text,
    customer_name text,
    card_number text,
    unit_number text,
    transaction_date text,
    city text,
    prov_st text,
    product text,
    volume text,
    ex_gst_per_unit text,
    total text,
    network text,
    currency text,
    usa_discount text,
    missed_disc text,
    oon_fees text,
    control_type text,
    row_label text,
    control_line_raw text,
    declared_amount text,
    gst text,
    pst text,
    qst text,
    control_volume text,
    source_file_name text,
    source_file_sha256 text,
    source_storage_ref text,
    source_page integer,
    source_row_number integer,
    uploaded_at timestamp with time zone,
    uploaded_by text,
    processing_started_at timestamp with time zone,
    processing_completed_at timestamp with time zone,
    processing_duration_ms bigint,
    processed_by text,
    parser_version text,
    parse_status text,
    review_status text,
    reviewed_at timestamp with time zone,
    reviewed_by text,
    review_reason text,
    extraction_warnings jsonb,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_nationwide_field_correction (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    import_id uuid NOT NULL,
    fuel_nationwide_id bigint NOT NULL,
    field_name text NOT NULL,
    extracted_value text NOT NULL,
    reviewed_value text NOT NULL,
    reviewed_by text NOT NULL,
    reviewed_at timestamp with time zone DEFAULT now() NOT NULL,
    correction_reason text
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_nationwide_field_correction_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.fuel_nationwide_field_correction_id_seq OWNED BY public.fuel_nationwide_field_correction.id;
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_nationwide_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.fuel_nationwide_id_seq OWNED BY public.fuel_nationwide.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_nationwide_import_stage (
    stage_id uuid NOT NULL,
    tenant_id bigint NOT NULL,
    provider_code text DEFAULT 'NATIONWIDE'::text NOT NULL,
    status text DEFAULT 'ACTIVE'::text NOT NULL,
    source_file_name text,
    source_file_sha256 text,
    source_storage_ref text,
    parser_version text,
    parse_status text,
    extraction_warnings jsonb,
    uploaded_at timestamp with time zone,
    uploaded_by text,
    processing_started_at timestamp with time zone,
    processing_completed_at timestamp with time zone,
    processing_duration_ms bigint,
    invoice_number text,
    invoice_start_date text,
    invoice_end_date text,
    due_date text,
    expires_at timestamp with time zone NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_nationwide_stage_field_correction (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    stage_id uuid NOT NULL,
    stage_row_id bigint NOT NULL,
    field_name text NOT NULL,
    extracted_value text NOT NULL,
    reviewed_value text NOT NULL,
    reviewed_by text NOT NULL,
    reviewed_at timestamp with time zone DEFAULT now() NOT NULL,
    correction_reason text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_nationwide_stage_field_correction_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.fuel_nationwide_stage_field_correction_id_seq OWNED BY public.fuel_nationwide_stage_field_correction.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_nationwide_stage_row (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    stage_id uuid NOT NULL,
    row_type text NOT NULL,
    account_code text,
    invoice_number text,
    invoice_start_date text,
    invoice_end_date text,
    due_date text,
    customer_name text,
    card_number text,
    unit_number text,
    transaction_date text,
    city text,
    prov_st text,
    product text,
    volume text,
    ex_gst_per_unit text,
    total text,
    network text,
    currency text,
    usa_discount text,
    missed_disc text,
    oon_fees text,
    control_type text,
    row_label text,
    control_line_raw text,
    declared_amount text,
    gst text,
    pst text,
    qst text,
    control_volume text,
    source_page integer,
    source_row_number integer
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_nationwide_stage_row_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.fuel_nationwide_stage_row_id_seq OWNED BY public.fuel_nationwide_stage_row.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_oo_pricing_rules (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    owner_operator_payee_id integer NOT NULL,
    pricing_mode character varying(40) NOT NULL,
    fixed_discount_per_unit numeric(14,6),
    percent_of_provider_discount numeric(10,6),
    rule_version character varying(64),
    effective_from timestamp with time zone NOT NULL,
    effective_to timestamp with time zone,
    notes text,
    created_by character varying(36),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_fuel_oo_pricing_rules_percent_range CHECK (((percent_of_provider_discount IS NULL) OR ((percent_of_provider_discount >= (0)::numeric) AND (percent_of_provider_discount <= (1)::numeric)))),
    CONSTRAINT ck_fuel_oo_pricing_rules_pricing_mode CHECK (((pricing_mode)::text = ANY ((ARRAY['NO_DISCOUNT'::character varying, 'FULL_PROVIDER_DISCOUNT'::character varying, 'FIXED_DISCOUNT'::character varying, 'PERCENT_OF_PROVIDER_DISCOUNT'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_oo_pricing_rules_id_seq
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
ALTER SEQUENCE public.fuel_oo_pricing_rules_id_seq OWNED BY public.fuel_oo_pricing_rules.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_provider_category_mapping (
    id integer NOT NULL,
    tenant_id integer,
    provider_code character varying(40) NOT NULL,
    provider_section character varying(255) NOT NULL,
    normalized_reason_key character varying(255) NOT NULL,
    raw_example character varying(255),
    canonical_category_code character varying(64) NOT NULL,
    mapping_source character varying(40) NOT NULL,
    approved_by character varying(36),
    approved_at timestamp with time zone,
    active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_fuel_provider_category_mapping_source CHECK (((mapping_source)::text = ANY ((ARRAY['PROVIDER_RULE'::character varying, 'SYSTEM_MAPPING'::character varying, 'TENANT_MAPPING'::character varying, 'MANUAL'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_provider_category_mapping_id_seq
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
ALTER SEQUENCE public.fuel_provider_category_mapping_id_seq OWNED BY public.fuel_provider_category_mapping.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_provider_connections (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    provider_code character varying(40) NOT NULL,
    connection_method character varying(40) NOT NULL,
    display_name character varying(255),
    account_reference character varying(128),
    enabled boolean DEFAULT false NOT NULL,
    credential_ref character varying(64),
    config_json jsonb DEFAULT '{}'::jsonb NOT NULL,
    auto_sync_enabled boolean DEFAULT false NOT NULL,
    sync_frequency character varying(40),
    last_sync_at timestamp with time zone,
    last_sync_status character varying(64),
    last_sync_result text,
    last_tested_at timestamp with time zone,
    last_test_status character varying(64),
    last_test_result text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    created_by character varying(36),
    updated_by character varying(36),
    CONSTRAINT ck_fuel_provider_connections_config_json_object CHECK ((jsonb_typeof(config_json) = 'object'::text))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_provider_connections_id_seq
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
ALTER SEQUENCE public.fuel_provider_connections_id_seq OWNED BY public.fuel_provider_connections.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_source_batches (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    provider_code character varying(40) NOT NULL,
    provider_connection_id integer,
    account_reference character varying(128),
    source_type character varying(40) NOT NULL,
    invoice_number character varying(128),
    invoice_date date,
    statement_start date,
    statement_end date,
    due_date date,
    source_storage_ref character varying(512),
    source_hash character varying(64),
    remote_filename character varying(512),
    remote_timestamp character varying(128),
    imported_at timestamp with time zone DEFAULT now() NOT NULL,
    parser_rule_version character varying(64),
    status character varying(40) DEFAULT 'UPLOADED'::character varying NOT NULL,
    reviewed_by character varying(36),
    reviewed_at timestamp with time zone,
    finalized_by character varying(36),
    finalized_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    created_by character varying(36),
    updated_by character varying(36),
    provider_profile_code character varying(64),
    layout_status character varying(64),
    review_version integer DEFAULT 1 NOT NULL,
    review_started_by character varying(36),
    review_started_at timestamp with time zone,
    problem_summary_json jsonb,
    source_import_ref character varying(128),
    CONSTRAINT ck_fuel_source_batches_source_type CHECK (((source_type)::text = ANY ((ARRAY['PDF'::character varying, 'STRUCTURED_FILE'::character varying, 'SFTP_FILE'::character varying, 'MANUAL_DRIVER'::character varying, 'API'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_source_batches_id_seq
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
ALTER SEQUENCE public.fuel_source_batches_id_seq OWNED BY public.fuel_source_batches.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_source_controls (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    batch_id integer NOT NULL,
    source_vendor character varying(40) NOT NULL,
    account_reference character varying(128),
    provider_control_identity character varying(128),
    control_label_raw character varying(255),
    control_type_raw character varying(64),
    control_type character varying(40) NOT NULL,
    control_scope_raw character varying(64),
    control_scope character varying(20) NOT NULL,
    scope_card_or_account_id character varying(64),
    scope_unit_number_snapshot character varying(64),
    scope_product_raw character varying(64),
    invoice_number character varying(128),
    source_row_order integer,
    source_row_id character varying(128),
    currency_raw character varying(16),
    currency character varying(3),
    quantity numeric(14,4),
    declared_amount numeric(14,4),
    tax_amount numeric(14,4),
    hst_amount numeric(14,4),
    gst_amount numeric(14,4),
    pst_amount numeric(14,4),
    qst_amount numeric(14,4),
    discount_amount numeric(14,4),
    pre_tax_amount numeric(14,4),
    provider_raw jsonb DEFAULT '{}'::jsonb NOT NULL,
    requires_review boolean DEFAULT false NOT NULL,
    review_reason character varying(64),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    review_status character varying(20) DEFAULT 'PENDING'::character varying NOT NULL,
    reviewed_by character varying(36),
    reviewed_at timestamp with time zone,
    parsed_row_role character varying(20) DEFAULT 'CONTROL'::character varying NOT NULL,
    reviewed_row_role character varying(20),
    CONSTRAINT ck_fuel_source_controls_control_scope CHECK (((control_scope)::text = ANY ((ARRAY['BATCH'::character varying, 'INVOICE'::character varying, 'STATEMENT'::character varying, 'CARD'::character varying, 'UNIT'::character varying, 'GROUP'::character varying, 'PRODUCT'::character varying, 'CURRENCY'::character varying, 'TAX'::character varying, 'OTHER'::character varying, 'UNKNOWN'::character varying])::text[]))),
    CONSTRAINT ck_fuel_source_controls_control_type CHECK (((control_type)::text = ANY ((ARRAY['CARD_TOTAL'::character varying, 'INVOICE_SUMMARY'::character varying, 'INVOICE_TOTAL'::character varying, 'STATEMENT_TOTAL'::character varying, 'CURRENCY_TOTAL'::character varying, 'UNIT_SUBTOTAL'::character varying, 'GROUP_SUBTOTAL'::character varying, 'PRODUCT_SUBTOTAL'::character varying, 'TAX_CONTROL'::character varying, 'DISCOUNT_CONTROL'::character varying, 'PROVIDER_DECLARED_TOTAL'::character varying, 'CALCULATED_DETAIL_TOTAL'::character varying, 'VARIANCE'::character varying, 'OTHER'::character varying, 'UNKNOWN'::character varying])::text[]))),
    CONSTRAINT ck_fuel_source_controls_provider_raw_object CHECK ((jsonb_typeof(provider_raw) = 'object'::text))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_source_controls_id_seq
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
ALTER SEQUENCE public.fuel_source_controls_id_seq OWNED BY public.fuel_source_controls.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_transaction_classification_event (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    fuel_transaction_id integer NOT NULL,
    previous_category character varying(64),
    proposed_category character varying(64) NOT NULL,
    source character varying(40),
    mapping_id integer,
    reason_code character varying(64),
    metadata_json jsonb,
    ai_model character varying(128),
    ai_prompt_version character varying(64),
    ai_confidence numeric(6,5),
    actor_user_id character varying(36),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_fuel_txn_classification_event_source CHECK (((source IS NULL) OR ((source)::text = ANY ((ARRAY['PROVIDER_RULE'::character varying, 'SYSTEM_MAPPING'::character varying, 'TENANT_MAPPING'::character varying, 'MANUAL'::character varying, 'AI'::character varying])::text[]))))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_transaction_classification_event_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.fuel_transaction_classification_event_id_seq OWNED BY public.fuel_transaction_classification_event.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_transaction_financial_event (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    fuel_transaction_id integer NOT NULL,
    previous_financial_responsibility character varying(64),
    new_financial_responsibility character varying(64),
    previous_settlement_deduction_candidate boolean,
    new_settlement_deduction_candidate boolean,
    previous_owner_operator_payee_id integer,
    new_owner_operator_payee_id integer,
    previous_owner_operator_charge_amount numeric(14,4),
    new_owner_operator_charge_amount numeric(14,4),
    previous_oo_charge_unit_price numeric(14,6),
    new_oo_charge_unit_price numeric(14,6),
    reason_code character varying(64),
    source character varying(40),
    metadata_json jsonb,
    actor_user_id character varying(36),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    previous_settlement_deduction_basis_amount numeric(14,4),
    new_settlement_deduction_basis_amount numeric(14,4),
    previous_person_id bigint,
    new_person_id bigint
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_transaction_financial_event_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.fuel_transaction_financial_event_id_seq OWNED BY public.fuel_transaction_financial_event.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.fuel_transactions (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    batch_id integer NOT NULL,
    provider_transaction_identity character varying(128),
    source_row_order integer NOT NULL,
    source_row_id character varying(128),
    source_vendor character varying(40) NOT NULL,
    account_reference character varying(128),
    provider_event_type_raw character varying(64),
    provider_event_type character varying(20) NOT NULL,
    transaction_datetime_source text NOT NULL,
    transaction_timezone_source character varying(40) NOT NULL,
    transaction_timezone character varying(64),
    transaction_utc_offset character varying(16),
    transaction_date date,
    transaction_datetime timestamp with time zone,
    unit_number_snapshot character varying(64),
    card_or_account_id character varying(64),
    driver_name_snapshot character varying(255),
    merchant_site character varying(255),
    site_number character varying(64),
    site_name character varying(255),
    city character varying(128),
    province_state character varying(64),
    country character varying(64),
    product character varying(64),
    product_code_raw character varying(64),
    product_description_raw character varying(255),
    quantity_unit character varying(16),
    unit_price_basis character varying(40),
    currency_raw character varying(16),
    currency character varying(3),
    processing_network character varying(64),
    merchant_network character varying(64),
    quantity numeric(14,4),
    unit_price numeric(14,6),
    provider_discount_rate numeric(10,6),
    provider_discount_amount numeric(14,4),
    tax_amount numeric(14,4),
    hst_amount numeric(14,4),
    gst_amount numeric(14,4),
    pst_amount numeric(14,4),
    qst_amount numeric(14,4),
    missed_discount_amount numeric(14,4),
    out_of_network_fee numeric(14,4),
    pre_tax_amount numeric(14,4),
    billed_amount numeric(14,4),
    retail_amount numeric(14,4),
    total_amount numeric(14,4),
    provider_raw jsonb DEFAULT '{}'::jsonb NOT NULL,
    truck_id integer,
    owner_operator_payee_id integer,
    classification character varying(64),
    financial_responsibility character varying(64),
    pricing_agreement_ref character varying(64),
    settlement_ref character varying(64),
    owner_operator_charge_amount numeric(14,4),
    downstream_module character varying(40),
    downstream_ack_status character varying(40),
    downstream_ack_ref character varying(128),
    gate_status character varying(40),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    oo_pricing_mode character varying(40),
    oo_pricing_rule_id integer,
    oo_pricing_rule_version character varying(64),
    oo_charge_unit_price numeric(14,6),
    oo_benefit_per_unit numeric(14,6),
    oo_pricing_status character varying(40),
    oo_pricing_reason character varying(64),
    oo_pricing_inputs_json jsonb,
    review_status character varying(20) DEFAULT 'PENDING'::character varying NOT NULL,
    reviewed_by character varying(36),
    reviewed_at timestamp with time zone,
    requires_review boolean DEFAULT false NOT NULL,
    review_reason character varying(64),
    parsed_row_role character varying(20) DEFAULT 'TRANSACTION'::character varying NOT NULL,
    reviewed_row_role character varying(20),
    provider_section_raw character varying(255),
    provider_reference_raw character varying(255),
    provider_reason_raw character varying(255),
    classification_status character varying(255),
    classification_source character varying(255),
    principal_amount numeric(14,4),
    provider_fee_amount numeric(14,4),
    classification_mapping_id integer,
    settlement_deduction_candidate boolean,
    settlement_deduction_basis_amount numeric(14,4),
    person_id bigint,
    CONSTRAINT ck_fuel_transactions_provider_event_type CHECK (((provider_event_type)::text = ANY ((ARRAY['PURCHASE'::character varying, 'CREDIT'::character varying, 'REFUND'::character varying, 'REVERSAL'::character varying, 'VOID'::character varying, 'OTHER'::character varying, 'UNKNOWN'::character varying])::text[]))),
    CONSTRAINT ck_fuel_transactions_provider_raw_object CHECK ((jsonb_typeof(provider_raw) = 'object'::text)),
    CONSTRAINT ck_fuel_transactions_timezone_source CHECK (((transaction_timezone_source)::text = ANY ((ARRAY['PROVIDER_SUPPLIED'::character varying, 'PROVIDER_LOCAL_NO_ZONE'::character varying, 'DATE_ONLY'::character varying, 'UNKNOWN'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.fuel_transactions_id_seq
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
ALTER SEQUENCE public.fuel_transactions_id_seq OWNED BY public.fuel_transactions.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.future_movement_plan_loads (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    plan_id bigint NOT NULL,
    load_id integer NOT NULL,
    sequence_hint integer,
    inbound_trip_id integer,
    released_at timestamp with time zone,
    converted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.future_movement_plan_loads_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.future_movement_plan_loads_id_seq OWNED BY public.future_movement_plan_loads.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.future_movement_plans (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    status character varying(32) NOT NULL,
    origin_kind character varying(32) DEFAULT 'manual'::character varying NOT NULL,
    pickup_terminal_id integer,
    planned_start_at timestamp with time zone,
    expected_completion_at timestamp with time zone,
    truck_id integer,
    trailer_id integer,
    converted_trip_id integer,
    conversion_idempotency_key character varying(128),
    notes text,
    concurrency_version integer DEFAULT 1 NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    created_by_user_id bigint,
    person_id bigint
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.future_movement_plans_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.future_movement_plans_id_seq OWNED BY public.future_movement_plans.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.load_commercial_evidence (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    load_id integer NOT NULL,
    evidence_kind character varying(32) DEFAULT 'rate_confirmation_pdf'::character varying NOT NULL,
    file_sha256 character varying(64) NOT NULL,
    storage_key text NOT NULL,
    retention_class character varying(32) DEFAULT 'commercial_permanent'::character varying NOT NULL,
    filename text,
    accepted_parse_json jsonb NOT NULL,
    parse_schema_version character varying(64),
    workspace_draft_id uuid NOT NULL,
    promoted_by_platform_user_id character varying(36),
    promoted_at timestamp with time zone NOT NULL,
    CONSTRAINT ck_load_commercial_evidence_retention_class CHECK (((retention_class)::text = 'commercial_permanent'::text))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.load_commercial_evidence_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.load_commercial_evidence_id_seq OWNED BY public.load_commercial_evidence.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.load_custody_events (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    load_id integer NOT NULL,
    event_type character varying(64) NOT NULL,
    occurred_at timestamp with time zone NOT NULL,
    recorded_at timestamp with time zone DEFAULT now() NOT NULL,
    custody_owner_after character varying(32) NOT NULL,
    placement_after character varying(32) NOT NULL,
    trip_id integer,
    terminal_id integer,
    trailer_id integer,
    actor_user_id bigint,
    source character varying(32) NOT NULL,
    notes text,
    idempotency_key character varying(128),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    corrects_event_id bigint,
    correction_reason text,
    reconciliation_status character varying(32)
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.load_custody_events_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.load_custody_events_id_seq OWNED BY public.load_custody_events.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.load_customs_snapshots (
    load_id integer NOT NULL,
    tenant_id integer NOT NULL,
    legal_name_snapshot character varying(255),
    address_line1_snapshot character varying(255),
    address_line2_snapshot character varying(255),
    city_snapshot character varying(100),
    admin_area_snapshot character varying(50),
    postal_code_snapshot character varying(20),
    country_code_snapshot character varying(2),
    phone_primary_snapshot character varying(50),
    phone_secondary_snapshot character varying(50),
    fax_snapshot character varying(50),
    generic_email_snapshot character varying(255),
    website_url_snapshot character varying(512),
    customs_broker_id_at_confirm integer,
    confirmed_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.load_dispatch_instructions (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    load_id integer NOT NULL,
    inbound_trip_id integer,
    terminal_id integer,
    instruction_type character varying(64) NOT NULL,
    notes text,
    actor_user_id bigint,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.load_dispatch_instructions_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.load_dispatch_instructions_id_seq OWNED BY public.load_dispatch_instructions.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.load_notes (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    load_id integer NOT NULL,
    author_user_id character varying(36),
    body text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.load_notes_id_seq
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
ALTER SEQUENCE public.load_notes_id_seq OWNED BY public.load_notes.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.load_pod_evidence (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    load_id integer NOT NULL,
    storage_key text NOT NULL,
    file_sha256 character varying(64) NOT NULL,
    original_filename text,
    content_type character varying(100),
    file_size_bytes bigint NOT NULL,
    uploaded_at timestamp with time zone DEFAULT now() NOT NULL,
    actor_user_id integer,
    actor_label character varying(128)
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.load_pod_evidence_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.load_pod_evidence_id_seq OWNED BY public.load_pod_evidence.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.load_stop_actions (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    load_stop_id integer NOT NULL,
    action_type character varying(30) NOT NULL,
    occurred_at timestamp with time zone DEFAULT now() NOT NULL,
    notes text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.load_stop_actions_id_seq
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
ALTER SEQUENCE public.load_stop_actions_id_seq OWNED BY public.load_stop_actions.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.load_stops (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    load_id integer NOT NULL,
    stop_type character varying(20) NOT NULL,
    sequence integer DEFAULT 0 NOT NULL,
    scheduled_at timestamp with time zone,
    arrived_at timestamp with time zone,
    departed_at timestamp with time zone,
    notes text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    facility_name character varying(255),
    street character varying(255),
    city character varying(100),
    state_or_province character varying(50),
    postal_code character varying(20),
    country character varying(2),
    reference_number character varying(100),
    appointment_type character varying(50),
    appointment_date date,
    appointment_time_text character varying(50),
    commodity_notes text
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.load_stops_id_seq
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
ALTER SEQUENCE public.load_stops_id_seq OWNED BY public.load_stops.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.load_workspace_drafts (
    id uuid NOT NULL,
    tenant_id integer NOT NULL,
    concurrency_version integer DEFAULT 1 NOT NULL,
    status character varying(32) DEFAULT 'draft'::character varying NOT NULL,
    draft_schema_version integer DEFAULT 1 NOT NULL,
    draft_json jsonb DEFAULT '{}'::jsonb NOT NULL,
    source_channel character varying(32) NOT NULL,
    created_by_platform_user_id character varying(36),
    updated_by_platform_user_id character varying(36),
    email_thread_id integer,
    pdf_storage_key text,
    pdf_retention_class character varying(16) DEFAULT 'workspace_ttl'::character varying NOT NULL,
    pdf_sha256 character varying(64),
    pdf_filename text,
    pdf_size_bytes bigint,
    pdf_upload_state character varying(16) DEFAULT 'idle'::character varying NOT NULL,
    pdf_pending_storage_key text,
    pdf_upload_session_id uuid,
    pdf_upload_lease_expires_at timestamp with time zone,
    accepted_parse_json jsonb,
    accepted_parse_schema_version character varying(64),
    accepted_parse_pdf_sha256 character varying(64),
    expires_at timestamp with time zone NOT NULL,
    promoted_load_id integer,
    promoted_at timestamp with time zone,
    promotion_idempotency_key character varying(128),
    discarded_at timestamp with time zone,
    discard_reason text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_load_workspace_drafts_pdf_retention_class CHECK (((pdf_retention_class)::text = ANY ((ARRAY['workspace_ttl'::character varying, 'commercial_permanent'::character varying])::text[]))),
    CONSTRAINT ck_load_workspace_drafts_pdf_upload_state CHECK (((pdf_upload_state)::text = ANY ((ARRAY['idle'::character varying, 'uploading'::character varying, 'ready'::character varying])::text[]))),
    CONSTRAINT ck_load_workspace_drafts_promoted_load_id_status CHECK (((((status)::text = 'promoted'::text) AND (promoted_load_id IS NOT NULL)) OR (((status)::text <> 'promoted'::text) AND (promoted_load_id IS NULL)))),
    CONSTRAINT ck_load_workspace_drafts_status CHECK (((status)::text = ANY ((ARRAY['draft'::character varying, 'promoted'::character varying, 'discarded'::character varying, 'expired'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.loads (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    load_number character varying(50) NOT NULL,
    broker_id integer,
    rate numeric(12,2),
    miles integer,
    status character varying(32) DEFAULT 'draft'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    truck_id integer,
    trailer_id integer,
    equipment_type character varying(50),
    customer_rate numeric(14,2),
    current_location character varying(255),
    last_ping_at timestamp with time zone,
    location_source character varying(50),
    broker_contact_id integer,
    broker_name_snapshot character varying(255),
    broker_contact_name_snapshot character varying(255),
    broker_contact_phone_snapshot character varying(50),
    broker_contact_extension_snapshot character varying(20),
    broker_contact_email_snapshot character varying(255),
    broker_load_reference character varying(100),
    mode character varying(50),
    trailer_type character varying(50),
    trailer_size character varying(20),
    commodity character varying(255),
    estimated_weight integer,
    hazmat_flag boolean DEFAULT false,
    temperature_requirement character varying(50),
    pallet_case_count character varying(50),
    internal_notes text,
    customs_broker_id integer,
    document_snapshot_confirmed_at timestamp with time zone,
    document_snapshot_confirmed_by_user_id character varying(36),
    document_snapshot_version integer DEFAULT 0 NOT NULL,
    active_dispatch_trip_id integer,
    trip_number character varying(32),
    broker_match_method character varying(32),
    broker_match_confidence_tier character varying(8),
    broker_match_explanation text,
    review_required boolean DEFAULT false NOT NULL,
    is_duplicate_of_load_id integer,
    concurrency_version integer NOT NULL,
    active_trip_id integer,
    custody_owner character varying(32) DEFAULT 'unknown'::character varying NOT NULL,
    custody_trip_id integer,
    custody_terminal_id integer,
    custody_placement character varying(32) DEFAULT 'unknown'::character varying NOT NULL,
    custody_trailer_id integer,
    custody_since_at timestamp with time zone,
    last_custody_event_id bigint,
    operational_references jsonb DEFAULT '[]'::jsonb NOT NULL,
    promotion_origin_workspace_draft_id uuid,
    person_id bigint,
    CONSTRAINT ck_loads_operational_references_is_array CHECK ((jsonb_typeof(operational_references) = 'array'::text))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.loads_id_seq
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
ALTER SEQUENCE public.loads_id_seq OWNED BY public.loads.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.pay_entries (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    pay_period_id integer NOT NULL,
    pay_profile_id integer,
    entry_type character varying(20) NOT NULL,
    quantity numeric(14,2),
    rate_amount numeric(12,4),
    amount numeric(14,2),
    notes text,
    is_manual boolean DEFAULT true NOT NULL,
    status character varying(20) DEFAULT 'ACTIVE'::character varying NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    deactivated_at timestamp with time zone,
    deactivated_reason character varying(255),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    work_date date DEFAULT CURRENT_DATE NOT NULL,
    reference_code character varying(100) DEFAULT ''::character varying NOT NULL,
    created_by character varying(100),
    updated_by character varying(100),
    person_id bigint NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.pay_entries_id_seq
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
ALTER SEQUENCE public.pay_entries_id_seq OWNED BY public.pay_entries.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.pay_periods (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    name character varying(100) NOT NULL,
    start_date date NOT NULL,
    end_date date NOT NULL,
    status character varying(20) DEFAULT 'DRAFT'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    closed_at timestamp with time zone
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.pay_periods_id_seq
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
ALTER SEQUENCE public.pay_periods_id_seq OWNED BY public.pay_periods.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.pay_profiles (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    pay_type character varying(20) NOT NULL,
    rate_amount numeric(12,4),
    rate_unit character varying(30),
    percentage_basis_points integer,
    currency character varying(10) DEFAULT 'USD'::character varying NOT NULL,
    notes text,
    effective_start date DEFAULT CURRENT_DATE NOT NULL,
    effective_end date,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    person_id bigint NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.pay_profiles_id_seq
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
ALTER SEQUENCE public.pay_profiles_id_seq OWNED BY public.pay_profiles.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.payees (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    payee_type public.payee_type NOT NULL,
    worker_type public.worker_type NOT NULL,
    display_name text NOT NULL,
    person_id bigint,
    is_active boolean DEFAULT true NOT NULL,
    carrier_mc_number text,
    carrier_dot_number text,
    incorporation_name text,
    tax_id_last4 character(4),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.payees_id_seq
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
ALTER SEQUENCE public.payees_id_seq OWNED BY public.payees.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.people (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    first_name character varying(100) NOT NULL,
    last_name character varying(100) NOT NULL,
    phone character varying(50),
    email character varying(255),
    street_address text,
    city character varying(100),
    region character varying(100),
    postal_code character varying(20),
    country character varying(10),
    notes text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    platform_user_id character varying(36),
    zip_code character varying(20),
    status character varying(16) DEFAULT 'ACTIVE'::character varying NOT NULL,
    middle_name character varying(100),
    date_of_birth date,
    sex character varying(20),
    height character varying(20),
    mobile_phone character varying(50),
    home_phone character varying(50),
    work_phone character varying(50),
    emergency_contact_name character varying(200),
    emergency_contact_relationship character varying(50),
    emergency_contact_phone character varying(50),
    tax_id_encrypted bytea,
    tax_id_last4 character varying(4),
    tax_id_type character varying(10),
    tax_id_country character varying(10),
    nationality character varying(100),
    years_experience character varying(50),
    total_miles character varying(50),
    equipment_types text,
    accidents_last_3_years character varying(50),
    violations_last_3_years character varying(50),
    employment_relationship_type character varying(50),
    driver_operating_subtype character varying(50),
    is_team_driver boolean DEFAULT false NOT NULL,
    team_role_type character varying(50),
    provides_own_truck boolean DEFAULT false NOT NULL,
    provides_own_trailer boolean DEFAULT false NOT NULL,
    equipment_contribution_type character varying(50),
    insurance_commercial_approved boolean DEFAULT false NOT NULL,
    hire_date date,
    termination_date date,
    agree_info_accurate boolean DEFAULT false NOT NULL,
    agree_background_check boolean DEFAULT false NOT NULL,
    agree_dot_compliance boolean DEFAULT false NOT NULL,
    application_compliance_acknowledged_at timestamp with time zone,
    employment_history jsonb,
    personal_references jsonb,
    employee_number integer,
    user_id character varying(24) DEFAULT "left"(replace((gen_random_uuid())::text, '-'::text, ''::text), 24) NOT NULL,
    CONSTRAINT ck_people_status_lifecycle CHECK (((status)::text = ANY ((ARRAY['ACTIVE'::character varying, 'SUSPENDED'::character varying, 'DISABLED'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.people_document_upload_tokens (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    person_id bigint NOT NULL,
    token_hash character varying(64) NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    revoked_at timestamp with time zone,
    document_ids jsonb DEFAULT '[]'::jsonb NOT NULL,
    created_by_user_id integer,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.people_document_upload_tokens_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.people_document_upload_tokens_id_seq OWNED BY public.people_document_upload_tokens.id;
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.people_employee_number_seq
    START WITH 300
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.people_hire_packets (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    person_id bigint NOT NULL,
    source_application_id bigint NOT NULL,
    application_type character varying(50),
    requested_role_code character varying(50),
    submitted_at timestamp with time zone,
    approved_at timestamp with time zone,
    approved_by_user_id integer,
    packet jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.people_hire_packets_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.people_hire_packets_id_seq OWNED BY public.people_hire_packets.id;
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.people_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.people_id_seq OWNED BY public.people.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.person_applications (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    person_id bigint,
    status character varying(20) DEFAULT 'DRAFT'::character varying NOT NULL,
    source character varying(30),
    submitted_at timestamp with time zone,
    intake_payload jsonb,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    reviewed_at timestamp with time zone,
    reviewed_by_user_id bigint,
    approved_at timestamp with time zone,
    approved_by_user_id bigint,
    rejection_reason text,
    application_type character varying(50) DEFAULT 'DRIVER'::character varying NOT NULL,
    requested_role_code character varying(50) DEFAULT 'DRIVER'::character varying NOT NULL,
    onboarded_at timestamp with time zone,
    onboarded_by_user_id bigint,
    setup_status character varying(32) DEFAULT 'pending'::character varying NOT NULL,
    intake_submitted_snapshot jsonb,
    intake_review_audit jsonb DEFAULT '[]'::jsonb NOT NULL,
    current_workflow_lane character varying(32) DEFAULT 'processing'::character varying NOT NULL,
    tax_id_encrypted bytea,
    tax_id_last4 character varying(4),
    tax_id_type character varying(10),
    tax_id_country character varying(10)
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.person_applications_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.person_applications_id_seq OWNED BY public.person_applications.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.person_credentials (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    person_id bigint NOT NULL,
    credential_type character varying(30) NOT NULL,
    number character varying(100),
    class character varying(20),
    region character varying(100),
    country character varying(10),
    endorsements text,
    restrictions text,
    conditions text,
    issue_date date,
    expiry_date date,
    is_current boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_person_credentials_credential_type CHECK (((credential_type)::text = ANY ((ARRAY['CDL'::character varying, 'DOT_MEDICAL_CARD'::character varying, 'MECHANIC_CERT'::character varying, 'FORKLIFT'::character varying, 'TDG'::character varying, 'OTHER'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.person_credentials_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.person_credentials_id_seq OWNED BY public.person_credentials.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.person_phones (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    label character varying(50),
    phone character varying(30) NOT NULL,
    extension character varying(10),
    is_primary boolean DEFAULT false NOT NULL,
    is_verified boolean DEFAULT false NOT NULL,
    notes character varying(255),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    deactivated_at timestamp with time zone,
    deactivated_reason character varying(255),
    person_id bigint NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.person_phones_id_seq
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
ALTER SEQUENCE public.person_phones_id_seq OWNED BY public.person_phones.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.person_roles (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    person_id bigint NOT NULL,
    role_code text NOT NULL,
    is_active boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    is_primary boolean DEFAULT false NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.person_roles_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.person_roles_id_seq OWNED BY public.person_roles.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.person_work_details (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    person_id bigint NOT NULL,
    employment_relationship_type character varying(50) NOT NULL,
    driver_operating_subtype character varying(50) NOT NULL,
    is_team_driver boolean DEFAULT false NOT NULL,
    team_role_type character varying(50),
    provides_own_truck boolean DEFAULT false NOT NULL,
    provides_own_trailer boolean DEFAULT false NOT NULL,
    equipment_contribution_type character varying(50) NOT NULL,
    insurance_commercial_approved boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.person_work_details_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.person_work_details_id_seq OWNED BY public.person_work_details.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.rbac_member_limits (
    tenant_id integer NOT NULL,
    member_source character varying(16) NOT NULL,
    member_id bigint NOT NULL,
    item_id character varying(32) NOT NULL,
    cap character varying(8) NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.rbac_member_policies (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    member_source character varying(16) NOT NULL,
    member_id bigint NOT NULL,
    policy_id bigint NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.rbac_member_policies_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.rbac_member_policies_id_seq OWNED BY public.rbac_member_policies.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.rbac_policies (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    name character varying(80) NOT NULL,
    description text,
    kind character varying(16) NOT NULL,
    created_by_member_source character varying(16),
    created_by_member_id bigint,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.rbac_policies_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.rbac_policies_id_seq OWNED BY public.rbac_policies.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.rbac_policy_cells (
    policy_id bigint NOT NULL,
    item_id character varying(32) NOT NULL,
    value character varying(8) NOT NULL
);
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
CREATE TABLE public.tenant_dispatch_numbering (
    tenant_id integer NOT NULL,
    trip_number_prefix character varying(16) DEFAULT ''::character varying NOT NULL,
    prefix_locked_at timestamp with time zone,
    next_numeric bigint DEFAULT '10001'::bigint NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.tenant_dispatch_numbering_tenant_id_seq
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
ALTER SEQUENCE public.tenant_dispatch_numbering_tenant_id_seq OWNED BY public.tenant_dispatch_numbering.tenant_id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.tenant_email_accounts (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    provider character varying(30) NOT NULL,
    email_address character varying(255),
    status character varying(30) DEFAULT 'CONNECTED'::character varying NOT NULL,
    access_token_encrypted bytea NOT NULL,
    refresh_token_encrypted bytea NOT NULL,
    token_expiry_at timestamp with time zone,
    scope character varying(512),
    provider_account_id character varying(255),
    is_primary boolean DEFAULT true NOT NULL,
    last_sync_at timestamp with time zone,
    last_error text,
    connected_by_user_id character varying(36),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    gmail_history_id character varying(64),
    gmail_watch_expiration_at timestamp with time zone,
    last_gmail_webhook_at timestamp with time zone,
    ms_graph_subscription_id character varying(128),
    ms_graph_subscription_status character varying(32),
    ms_graph_subscription_expiration_at timestamp with time zone,
    ms_graph_delta_link text,
    ms_graph_last_notification_at timestamp with time zone,
    ms_graph_last_delta_sync_at timestamp with time zone,
    ms_graph_last_sync_status character varying(32),
    ms_graph_last_sync_error text
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.tenant_email_accounts_id_seq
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
ALTER SEQUENCE public.tenant_email_accounts_id_seq OWNED BY public.tenant_email_accounts.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.tenant_email_mailboxes (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    credential_ref character varying(64),
    mailbox_type character varying(30) DEFAULT 'imap'::character varying NOT NULL,
    email_address character varying(255) NOT NULL,
    display_name character varying(255),
    is_primary boolean DEFAULT true NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    inbound_enabled boolean DEFAULT true NOT NULL,
    outbound_enabled boolean DEFAULT true NOT NULL,
    connection_mode character varying(20) DEFAULT 'manual'::character varying NOT NULL,
    provider_name character varying(50),
    imap_host character varying(255),
    imap_port integer,
    imap_username character varying(255),
    smtp_host character varying(255),
    smtp_port integer,
    smtp_username character varying(255),
    use_ssl boolean,
    use_tls boolean,
    oauth_provider character varying(50),
    oauth_account_email character varying(255),
    sync_cursor character varying(255),
    last_sync_at timestamp with time zone,
    last_tested_at timestamp with time zone,
    last_test_status character varying(50),
    last_error_code character varying(50),
    last_error_message text,
    status character varying(30) DEFAULT 'NOT_CONFIGURED'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    created_by character varying(36),
    updated_by character varying(36),
    reply_to character varying(255),
    imap_security character varying(16),
    smtp_security character varying(16),
    connection_status character varying(32),
    last_inbound_test_at timestamp with time zone,
    last_outbound_test_at timestamp with time zone,
    last_sync_status character varying(32),
    last_sync_error text,
    imap_uidvalidity bigint,
    imap_last_seen_uid bigint
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.tenant_email_mailboxes_id_seq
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
ALTER SEQUENCE public.tenant_email_mailboxes_id_seq OWNED BY public.tenant_email_mailboxes.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.tenant_load_number_periods (
    tenant_id integer NOT NULL,
    period character varying(7) NOT NULL,
    next_numeric bigint DEFAULT '1'::bigint NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_tenant_load_number_periods_period CHECK (((period)::text ~ '^[0-9]{4}-[0-9]{2}$'::text))
);
"""
    )
    op.execute(
        r"""
CREATE TABLE public.tenant_user_invites (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    token_hash character varying(64) NOT NULL,
    tenant_user_id bigint NOT NULL,
    inviter_tenant_user_id bigint,
    expires_at timestamp with time zone NOT NULL,
    consumed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.tenant_user_invites_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.tenant_user_invites_id_seq OWNED BY public.tenant_user_invites.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.tenant_users (
    id bigint NOT NULL,
    tenant_id integer NOT NULL,
    email_norm character varying(255) NOT NULL,
    password_hash character varying(255),
    password_reset_token_hash character varying(255),
    password_reset_expires_at timestamp with time zone,
    session_version integer DEFAULT 1 NOT NULL,
    status character varying(20) DEFAULT 'ACTIVE'::character varying NOT NULL,
    person_id bigint NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    theme character varying(20) DEFAULT 'dark'::character varying NOT NULL,
    workspace_status character varying(20) DEFAULT 'invited'::character varying NOT NULL,
    workspace_role character varying(50) DEFAULT 'TENANT_MEMBER'::character varying NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.tenant_users_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
"""
    )
    op.execute(
        r"""
ALTER SEQUENCE public.tenant_users_id_seq OWNED BY public.tenant_users.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.terminals (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    name character varying(128) NOT NULL,
    street character varying(255),
    city character varying(100),
    state_or_province character varying(50),
    postal_code character varying(20),
    country character varying(50),
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.terminals_id_seq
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
ALTER SEQUENCE public.terminals_id_seq OWNED BY public.terminals.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.toll_file_source_rows (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    batch_id integer NOT NULL,
    source_row_order integer NOT NULL,
    source_row_id character varying(128),
    cells jsonb NOT NULL,
    "values" jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    source_line_number integer,
    CONSTRAINT ck_toll_file_source_rows_cells_object CHECK ((jsonb_typeof(cells) = 'object'::text)),
    CONSTRAINT ck_toll_file_source_rows_values_array CHECK ((jsonb_typeof("values") = 'array'::text))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.toll_file_source_rows_id_seq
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
ALTER SEQUENCE public.toll_file_source_rows_id_seq OWNED BY public.toll_file_source_rows.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.toll_manual_entry_stages (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    source_type character varying(40) NOT NULL,
    file_format character varying(16),
    status character varying(40) NOT NULL,
    post_date date,
    event_date date,
    event_time character varying(16),
    agency_raw character varying(64),
    entry_location character varying(255),
    entry_lane character varying(32),
    exit_location character varying(255),
    exit_lane character varying(32),
    transponder_number character varying(64),
    plate_number character varying(32),
    plate_state character varying(16),
    trip_charge numeric(14,4),
    currency character varying(3),
    notes text,
    unresolved_vehicle_identity boolean NOT NULL,
    vehicle_identity_status character varying(32),
    source_evidence_json jsonb,
    created_by character varying(36),
    updated_by character varying(36),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_toll_manual_entry_stages_file_format_null CHECK ((file_format IS NULL)),
    CONSTRAINT ck_toll_manual_entry_stages_source_evidence_object CHECK (((source_evidence_json IS NULL) OR (jsonb_typeof(source_evidence_json) = 'object'::text))),
    CONSTRAINT ck_toll_manual_entry_stages_source_type CHECK (((source_type)::text = 'MANUAL'::text)),
    CONSTRAINT ck_toll_manual_entry_stages_status CHECK (((status)::text = ANY ((ARRAY['DRAFT'::character varying, 'NEEDS_REVIEW'::character varying, 'PROCESSED'::character varying, 'DISCARDED'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.toll_manual_entry_stages_id_seq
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
ALTER SEQUENCE public.toll_manual_entry_stages_id_seq OWNED BY public.toll_manual_entry_stages.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.toll_pdf_review_field_corrections (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    review_row_id integer NOT NULL,
    field_name character varying(64) NOT NULL,
    original_value text,
    corrected_value text,
    reason text,
    changed_by character varying(36),
    changed_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_toll_pdf_review_field_corrections_field_name CHECK (((field_name)::text = ANY ((ARRAY['post_date'::character varying, 'entry_date'::character varying, 'entry_time'::character varying, 'exit_date'::character varying, 'exit_time'::character varying, 'agency_raw'::character varying, 'entry_location'::character varying, 'entry_lane'::character varying, 'exit_location'::character varying, 'exit_lane'::character varying, 'transponder_number'::character varying, 'plate_number'::character varying, 'trip_charge'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.toll_pdf_review_field_corrections_id_seq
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
ALTER SEQUENCE public.toll_pdf_review_field_corrections_id_seq OWNED BY public.toll_pdf_review_field_corrections.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.toll_pdf_review_rows (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    batch_id integer NOT NULL,
    source_row_order integer NOT NULL,
    source_page_number integer,
    post_date date,
    entry_date date,
    entry_time character varying(16),
    exit_date date,
    exit_time character varying(16),
    agency_raw character varying(64),
    entry_location character varying(255),
    entry_lane character varying(32),
    exit_location character varying(255),
    exit_lane character varying(32),
    transponder_number character varying(64),
    plate_number character varying(32),
    trip_charge numeric(14,4) NOT NULL,
    trip_charge_raw character varying(32),
    source_group_transponder character varying(64),
    source_group_plate character varying(32),
    provider_raw jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_toll_pdf_review_rows_provider_raw_object CHECK ((jsonb_typeof(provider_raw) = 'object'::text))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.toll_pdf_review_rows_id_seq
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
ALTER SEQUENCE public.toll_pdf_review_rows_id_seq OWNED BY public.toll_pdf_review_rows.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.toll_pdf_statement_review (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    batch_id integer NOT NULL,
    profile_code character varying(64) NOT NULL,
    parser_name character varying(64) NOT NULL,
    parser_version character varying(16) NOT NULL,
    statement_date date,
    account_number character varying(64),
    period_start date,
    period_end date,
    start_balance numeric(14,4),
    end_balance numeric(14,4),
    total_payment_amount numeric(14,4),
    total_payment_count integer,
    source_total_trip_count integer,
    source_total_trip_charge numeric(14,4),
    parsed_trip_count integer NOT NULL,
    parsed_total_trip_charge numeric(14,4) NOT NULL,
    trip_count_matches boolean NOT NULL,
    trip_total_matches boolean NOT NULL,
    reconciliation_ok boolean NOT NULL,
    review_status character varying(40) NOT NULL,
    source_page_count integer,
    source_metadata jsonb,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_toll_pdf_statement_review_profile_code CHECK (((profile_code)::text = 'EZPASS_WVPA_MONTHLY_STATEMENT_PDF'::text)),
    CONSTRAINT ck_toll_pdf_statement_review_source_metadata_object CHECK (((source_metadata IS NULL) OR (jsonb_typeof(source_metadata) = 'object'::text))),
    CONSTRAINT ck_toll_pdf_statement_review_status CHECK (((review_status)::text = ANY ((ARRAY['NEEDS_REVIEW'::character varying, 'RECONCILIATION_FAILED'::character varying, 'PROCESSED'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.toll_pdf_statement_review_id_seq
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
ALTER SEQUENCE public.toll_pdf_statement_review_id_seq OWNED BY public.toll_pdf_statement_review.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.toll_source_batches (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    source_type character varying(40) NOT NULL,
    file_format character varying(16),
    provider_code character varying(40),
    provider_connection_id integer,
    account_reference character varying(128),
    source_storage_ref character varying(512),
    source_hash character varying(64),
    source_filename character varying(512),
    source_import_ref character varying(128),
    statement_start date,
    statement_end date,
    invoice_number character varying(128),
    invoice_date date,
    status character varying(40) DEFAULT 'RECEIVED'::character varying NOT NULL,
    imported_at timestamp with time zone DEFAULT now() NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    created_by character varying(36),
    updated_by character varying(36),
    csv_raw_header_names jsonb,
    csv_column_keys jsonb,
    csv_parsed_row_count integer,
    csv_skipped_blank_row_count integer,
    csv_parser_name character varying(64),
    csv_parser_version character varying(16),
    csv_encoding character varying(32),
    csv_delimiter character varying(8),
    CONSTRAINT ck_toll_source_batches_csv_column_keys_array CHECK (((csv_column_keys IS NULL) OR (jsonb_typeof(csv_column_keys) = 'array'::text))),
    CONSTRAINT ck_toll_source_batches_csv_raw_header_names_array CHECK (((csv_raw_header_names IS NULL) OR (jsonb_typeof(csv_raw_header_names) = 'array'::text))),
    CONSTRAINT ck_toll_source_batches_file_format CHECK (((file_format IS NULL) OR ((file_format)::text = ANY ((ARRAY['PDF'::character varying, 'CSV'::character varying])::text[])))),
    CONSTRAINT ck_toll_source_batches_file_format_file_only CHECK ((((source_type)::text = 'FILE'::text) OR (file_format IS NULL))),
    CONSTRAINT ck_toll_source_batches_file_requires_format CHECK ((((source_type)::text <> 'FILE'::text) OR (file_format IS NOT NULL))),
    CONSTRAINT ck_toll_source_batches_source_type CHECK (((source_type)::text = ANY ((ARRAY['API'::character varying, 'FILE'::character varying, 'MANUAL'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.toll_source_batches_id_seq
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
ALTER SEQUENCE public.toll_source_batches_id_seq OWNED BY public.toll_source_batches.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.toll_transactions (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    batch_id integer NOT NULL,
    provider_transaction_id character varying(128),
    source_row_order integer NOT NULL,
    source_row_id character varying(128),
    transaction_datetime_source text NOT NULL,
    transaction_date date,
    transaction_datetime timestamp with time zone,
    truck_id integer,
    unit_number_snapshot character varying(64),
    toll_agency_code character varying(32),
    toll_agency_name character varying(255),
    amount numeric(14,4) NOT NULL,
    currency character varying(3),
    transaction_type character varying(20) NOT NULL,
    read_type character varying(16),
    device_number character varying(64),
    plate_number character varying(32),
    plate_state character varying(16),
    dispute_status character varying(64),
    provider_raw jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    pdf_review_row_id integer,
    manual_stage_id integer,
    accepted_effective_json jsonb,
    post_date date,
    CONSTRAINT ck_toll_transactions_accepted_effective_object CHECK (((accepted_effective_json IS NULL) OR (jsonb_typeof(accepted_effective_json) = 'object'::text))),
    CONSTRAINT ck_toll_transactions_provider_raw_object CHECK ((jsonb_typeof(provider_raw) = 'object'::text)),
    CONSTRAINT ck_toll_transactions_read_type CHECK (((read_type IS NULL) OR ((read_type)::text = ANY ((ARRAY['DEVICE'::character varying, 'PLATE'::character varying])::text[])))),
    CONSTRAINT ck_toll_transactions_transaction_type CHECK (((transaction_type)::text = ANY ((ARRAY['NORMAL'::character varying, 'VIOLATION'::character varying])::text[])))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.toll_transactions_id_seq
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
ALTER SEQUENCE public.toll_transactions_id_seq OWNED BY public.toll_transactions.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.trailer_unit_number_history (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    trailer_id integer NOT NULL,
    unit_number character varying(50) NOT NULL,
    effective_from timestamp with time zone NOT NULL,
    effective_to timestamp with time zone,
    reason character varying(255),
    changed_by character varying(36),
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.trailer_unit_number_history_id_seq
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
ALTER SEQUENCE public.trailer_unit_number_history_id_seq OWNED BY public.trailer_unit_number_history.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.trailers (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    unit_number character varying(50) NOT NULL,
    vin character varying(50),
    year integer,
    make character varying(100),
    model character varying(100),
    plate_number character varying(50),
    plate_region character varying(20),
    trailer_type character varying(30) DEFAULT 'dry_van'::character varying NOT NULL,
    length_ft integer,
    num_axles integer,
    gvwr_lbs integer,
    door_type character varying(30),
    reefer_make character varying(100),
    reefer_model character varying(100),
    reefer_serial character varying(100),
    ownership_type character varying(30) DEFAULT 'company'::character varying NOT NULL,
    owner_person_id bigint,
    purchase_date date,
    purchase_price numeric(14,2),
    insurance_carrier character varying(255),
    insurance_policy_number character varying(100),
    insurance_expiry date,
    status character varying(30) DEFAULT 'active'::character varying NOT NULL,
    notes text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    placement_confidence character varying(32) DEFAULT 'unknown'::character varying NOT NULL,
    placement_terminal_id integer,
    placement_confirmed_at timestamp with time zone,
    placement_version integer DEFAULT 0 NOT NULL,
    registered_owner_name character varying(255),
    plate_owner_name character varying(255),
    lessor_name character varying(255),
    lessor_address character varying(500),
    lessor_phone character varying(50),
    lessor_email character varying(255),
    lessor_fax character varying(50),
    CONSTRAINT ck_trailers_placement_confidence CHECK (((placement_confidence)::text = ANY ((ARRAY['unknown'::character varying, 'confirmed_at_terminal'::character varying])::text[]))),
    CONSTRAINT ck_trailers_placement_snapshot_consistency CHECK (((((placement_confidence)::text = 'unknown'::text) AND (placement_terminal_id IS NULL) AND (placement_confirmed_at IS NULL)) OR (((placement_confidence)::text = 'confirmed_at_terminal'::text) AND (placement_terminal_id IS NOT NULL) AND (placement_confirmed_at IS NOT NULL))))
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.trailers_id_seq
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
ALTER SEQUENCE public.trailers_id_seq OWNED BY public.trailers.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.trip_loads (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    trip_id integer NOT NULL,
    load_id integer NOT NULL,
    status_within_trip character varying(32) DEFAULT 'active'::character varying NOT NULL,
    sequence_hint integer,
    added_at timestamp with time zone DEFAULT now() NOT NULL,
    removed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    completed_at timestamp with time zone
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.trip_loads_id_seq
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
ALTER SEQUENCE public.trip_loads_id_seq OWNED BY public.trip_loads.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.trips (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    trip_number character varying(32) NOT NULL,
    status character varying(32) NOT NULL,
    job_type character varying(32) NOT NULL,
    trailer_move_id integer,
    legacy_dispatch_trip_id integer,
    truck_id integer,
    trailer_id integer,
    assigned_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    cancelled_at timestamp with time zone,
    planned_start_at timestamp with time zone,
    expected_completion_at timestamp with time zone,
    completed_at timestamp with time zone,
    movement_origin character varying(256),
    movement_destination character varying(256),
    person_id bigint
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.trips_id_seq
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
ALTER SEQUENCE public.trips_id_seq OWNED BY public.trips.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.truck_ownership_history (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    truck_id integer NOT NULL,
    ownership_type character varying(30) NOT NULL,
    owner_operator_payee_id integer,
    effective_from timestamp with time zone NOT NULL,
    effective_to timestamp with time zone,
    reason character varying(255),
    changed_by character varying(36),
    notes text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.truck_ownership_history_id_seq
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
ALTER SEQUENCE public.truck_ownership_history_id_seq OWNED BY public.truck_ownership_history.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.truck_unit_number_history (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    truck_id integer NOT NULL,
    unit_number character varying(50) NOT NULL,
    effective_from timestamp with time zone NOT NULL,
    effective_to timestamp with time zone,
    reason character varying(255),
    changed_by character varying(36),
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.truck_unit_number_history_id_seq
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
ALTER SEQUENCE public.truck_unit_number_history_id_seq OWNED BY public.truck_unit_number_history.id;
"""
    )
    op.execute(
        r"""
CREATE TABLE public.trucks (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    unit_number character varying(50) NOT NULL,
    vin character varying(50) NOT NULL,
    year integer,
    make character varying(100),
    model character varying(100),
    color character varying(50),
    plate_number character varying(50),
    plate_region character varying(20),
    ownership_type character varying(30) DEFAULT 'company'::character varying NOT NULL,
    owner_person_id bigint,
    purchase_date date,
    purchase_price numeric(14,2),
    engine_make character varying(100),
    engine_model character varying(100),
    engine_serial character varying(100),
    horsepower integer,
    fuel_type character varying(30),
    transmission character varying(30),
    num_axles integer,
    gvwr_lbs integer,
    odometer_at_purchase integer,
    current_odometer integer,
    odometer_last_updated timestamp with time zone,
    insurance_carrier character varying(255),
    insurance_policy_number character varying(100),
    insurance_expiry date,
    status character varying(30) DEFAULT 'active'::character varying NOT NULL,
    notes text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    registered_owner_name character varying(255),
    plate_owner_name character varying(255),
    asset_type character varying(100),
    lessor_name character varying(255),
    lessor_address character varying(500),
    lessor_phone character varying(50),
    lessor_email character varying(255),
    lessor_fax character varying(50)
);
"""
    )
    op.execute(
        r"""
CREATE SEQUENCE public.trucks_id_seq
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
ALTER SEQUENCE public.trucks_id_seq OWNED BY public.trucks.id;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.application_access_tokens ALTER COLUMN id SET DEFAULT nextval('public.application_access_tokens_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.audit_events ALTER COLUMN id SET DEFAULT nextval('public.audit_events_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.audit_log ALTER COLUMN id SET DEFAULT nextval('public.audit_log_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.broker_aliases ALTER COLUMN id SET DEFAULT nextval('public.broker_aliases_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.broker_contacts ALTER COLUMN id SET DEFAULT nextval('public.broker_contacts_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.broker_domains ALTER COLUMN id SET DEFAULT nextval('public.broker_domains_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.broker_known_senders ALTER COLUMN id SET DEFAULT nextval('public.broker_known_senders_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.brokers ALTER COLUMN id SET DEFAULT nextval('public.brokers_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.company_profile ALTER COLUMN id SET DEFAULT nextval('public.company_profile_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.compensation_profiles ALTER COLUMN id SET DEFAULT nextval('public.compensation_profiles_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.customs_broker_contacts ALTER COLUMN id SET DEFAULT nextval('public.customs_broker_contacts_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.customs_brokers ALTER COLUMN id SET DEFAULT nextval('public.customs_brokers_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.dispatch_trips ALTER COLUMN id SET DEFAULT nextval('public.dispatch_trips_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.domain_event_outbox ALTER COLUMN id SET DEFAULT nextval('public.domain_event_outbox_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_qr_extractions ALTER COLUMN id SET DEFAULT nextval('public.email_intake_qr_extractions_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_review_events ALTER COLUMN id SET DEFAULT nextval('public.email_intake_review_events_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_reviews ALTER COLUMN id SET DEFAULT nextval('public.email_intake_reviews_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_message_attachments ALTER COLUMN id SET DEFAULT nextval('public.email_message_attachments_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_messages ALTER COLUMN id SET DEFAULT nextval('public.email_messages_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_threads ALTER COLUMN id SET DEFAULT nextval('public.email_threads_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.extraction_field_learning_events ALTER COLUMN id SET DEFAULT nextval('public.extraction_field_learning_events_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fleet_documents ALTER COLUMN id SET DEFAULT nextval('public.fleet_documents_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_card_account_assignments ALTER COLUMN id SET DEFAULT nextval('public.fuel_card_account_assignments_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_charge_category ALTER COLUMN id SET DEFAULT nextval('public.fuel_charge_category_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_extraction_corrections ALTER COLUMN id SET DEFAULT nextval('public.fuel_extraction_corrections_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_nationwide ALTER COLUMN id SET DEFAULT nextval('public.fuel_nationwide_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_nationwide_field_correction ALTER COLUMN id SET DEFAULT nextval('public.fuel_nationwide_field_correction_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_nationwide_stage_field_correction ALTER COLUMN id SET DEFAULT nextval('public.fuel_nationwide_stage_field_correction_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_nationwide_stage_row ALTER COLUMN id SET DEFAULT nextval('public.fuel_nationwide_stage_row_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_oo_pricing_rules ALTER COLUMN id SET DEFAULT nextval('public.fuel_oo_pricing_rules_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_provider_category_mapping ALTER COLUMN id SET DEFAULT nextval('public.fuel_provider_category_mapping_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_provider_connections ALTER COLUMN id SET DEFAULT nextval('public.fuel_provider_connections_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_source_batches ALTER COLUMN id SET DEFAULT nextval('public.fuel_source_batches_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_source_controls ALTER COLUMN id SET DEFAULT nextval('public.fuel_source_controls_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transaction_classification_event ALTER COLUMN id SET DEFAULT nextval('public.fuel_transaction_classification_event_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transaction_financial_event ALTER COLUMN id SET DEFAULT nextval('public.fuel_transaction_financial_event_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transactions ALTER COLUMN id SET DEFAULT nextval('public.fuel_transactions_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plan_loads ALTER COLUMN id SET DEFAULT nextval('public.future_movement_plan_loads_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plans ALTER COLUMN id SET DEFAULT nextval('public.future_movement_plans_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_commercial_evidence ALTER COLUMN id SET DEFAULT nextval('public.load_commercial_evidence_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_custody_events ALTER COLUMN id SET DEFAULT nextval('public.load_custody_events_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_dispatch_instructions ALTER COLUMN id SET DEFAULT nextval('public.load_dispatch_instructions_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_notes ALTER COLUMN id SET DEFAULT nextval('public.load_notes_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_pod_evidence ALTER COLUMN id SET DEFAULT nextval('public.load_pod_evidence_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_stop_actions ALTER COLUMN id SET DEFAULT nextval('public.load_stop_actions_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_stops ALTER COLUMN id SET DEFAULT nextval('public.load_stops_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads ALTER COLUMN id SET DEFAULT nextval('public.loads_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.pay_entries ALTER COLUMN id SET DEFAULT nextval('public.pay_entries_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.pay_periods ALTER COLUMN id SET DEFAULT nextval('public.pay_periods_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.pay_profiles ALTER COLUMN id SET DEFAULT nextval('public.pay_profiles_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.payees ALTER COLUMN id SET DEFAULT nextval('public.payees_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people ALTER COLUMN id SET DEFAULT nextval('public.people_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_document_files ALTER COLUMN id SET DEFAULT nextval('public.driver_document_files_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_document_upload_tokens ALTER COLUMN id SET DEFAULT nextval('public.people_document_upload_tokens_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_documents ALTER COLUMN id SET DEFAULT nextval('public.driver_documents_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_hire_packets ALTER COLUMN id SET DEFAULT nextval('public.people_hire_packets_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_applications ALTER COLUMN id SET DEFAULT nextval('public.person_applications_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_credentials ALTER COLUMN id SET DEFAULT nextval('public.person_credentials_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_phones ALTER COLUMN id SET DEFAULT nextval('public.person_phones_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_roles ALTER COLUMN id SET DEFAULT nextval('public.person_roles_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_work_details ALTER COLUMN id SET DEFAULT nextval('public.person_work_details_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.rbac_member_policies ALTER COLUMN id SET DEFAULT nextval('public.rbac_member_policies_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.rbac_policies ALTER COLUMN id SET DEFAULT nextval('public.rbac_policies_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_audit_logs ALTER COLUMN id SET DEFAULT nextval('public.tenant_audit_logs_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_dispatch_numbering ALTER COLUMN tenant_id SET DEFAULT nextval('public.tenant_dispatch_numbering_tenant_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_email_accounts ALTER COLUMN id SET DEFAULT nextval('public.tenant_email_accounts_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_email_mailboxes ALTER COLUMN id SET DEFAULT nextval('public.tenant_email_mailboxes_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_user_invites ALTER COLUMN id SET DEFAULT nextval('public.tenant_user_invites_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_users ALTER COLUMN id SET DEFAULT nextval('public.tenant_users_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.terminals ALTER COLUMN id SET DEFAULT nextval('public.terminals_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_file_source_rows ALTER COLUMN id SET DEFAULT nextval('public.toll_file_source_rows_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_manual_entry_stages ALTER COLUMN id SET DEFAULT nextval('public.toll_manual_entry_stages_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_review_field_corrections ALTER COLUMN id SET DEFAULT nextval('public.toll_pdf_review_field_corrections_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_review_rows ALTER COLUMN id SET DEFAULT nextval('public.toll_pdf_review_rows_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_statement_review ALTER COLUMN id SET DEFAULT nextval('public.toll_pdf_statement_review_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_source_batches ALTER COLUMN id SET DEFAULT nextval('public.toll_source_batches_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_transactions ALTER COLUMN id SET DEFAULT nextval('public.toll_transactions_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trailer_unit_number_history ALTER COLUMN id SET DEFAULT nextval('public.trailer_unit_number_history_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trailers ALTER COLUMN id SET DEFAULT nextval('public.trailers_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trip_loads ALTER COLUMN id SET DEFAULT nextval('public.trip_loads_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trips ALTER COLUMN id SET DEFAULT nextval('public.trips_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.truck_ownership_history ALTER COLUMN id SET DEFAULT nextval('public.truck_ownership_history_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.truck_unit_number_history ALTER COLUMN id SET DEFAULT nextval('public.truck_unit_number_history_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trucks ALTER COLUMN id SET DEFAULT nextval('public.trucks_id_seq'::regclass);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.application_access_tokens
    ADD CONSTRAINT application_access_tokens_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.audit_events
    ADD CONSTRAINT audit_events_pkey PRIMARY KEY (id);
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
ALTER TABLE ONLY public.broker_aliases
    ADD CONSTRAINT broker_aliases_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.broker_contacts
    ADD CONSTRAINT broker_contacts_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.broker_domains
    ADD CONSTRAINT broker_domains_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.broker_known_senders
    ADD CONSTRAINT broker_known_senders_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.brokers
    ADD CONSTRAINT brokers_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.company_profile
    ADD CONSTRAINT company_profile_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.compensation_profiles
    ADD CONSTRAINT compensation_profiles_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.customs_broker_contacts
    ADD CONSTRAINT customs_broker_contacts_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.customs_brokers
    ADD CONSTRAINT customs_brokers_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.dispatch_trips
    ADD CONSTRAINT dispatch_trips_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.domain_event_outbox
    ADD CONSTRAINT domain_event_outbox_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_document_files
    ADD CONSTRAINT driver_document_files_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_documents
    ADD CONSTRAINT driver_documents_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_qr_extractions
    ADD CONSTRAINT email_intake_qr_extractions_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_review_events
    ADD CONSTRAINT email_intake_review_events_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_reviews
    ADD CONSTRAINT email_intake_reviews_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_message_attachments
    ADD CONSTRAINT email_message_attachments_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_messages
    ADD CONSTRAINT email_messages_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_threads
    ADD CONSTRAINT email_threads_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.extraction_field_learning_events
    ADD CONSTRAINT extraction_field_learning_events_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fleet_documents
    ADD CONSTRAINT fleet_documents_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_bvd_field_correction
    ADD CONSTRAINT fuel_bvd_field_correction_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_bvd_import_stage
    ADD CONSTRAINT fuel_bvd_import_stage_pkey PRIMARY KEY (stage_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_bvd
    ADD CONSTRAINT fuel_bvd_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_bvd_stage_field_correction
    ADD CONSTRAINT fuel_bvd_stage_field_correction_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_bvd_stage_row
    ADD CONSTRAINT fuel_bvd_stage_row_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_card_account_assignments
    ADD CONSTRAINT fuel_card_account_assignments_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_charge_category
    ADD CONSTRAINT fuel_charge_category_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_extraction_corrections
    ADD CONSTRAINT fuel_extraction_corrections_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_manual_entry_stage
    ADD CONSTRAINT fuel_manual_entry_stage_pkey PRIMARY KEY (stage_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_nationwide_field_correction
    ADD CONSTRAINT fuel_nationwide_field_correction_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_nationwide_import_stage
    ADD CONSTRAINT fuel_nationwide_import_stage_pkey PRIMARY KEY (stage_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_nationwide
    ADD CONSTRAINT fuel_nationwide_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_nationwide_stage_field_correction
    ADD CONSTRAINT fuel_nationwide_stage_field_correction_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_nationwide_stage_row
    ADD CONSTRAINT fuel_nationwide_stage_row_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_oo_pricing_rules
    ADD CONSTRAINT fuel_oo_pricing_rules_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_provider_category_mapping
    ADD CONSTRAINT fuel_provider_category_mapping_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_provider_connections
    ADD CONSTRAINT fuel_provider_connections_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_source_batches
    ADD CONSTRAINT fuel_source_batches_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_source_controls
    ADD CONSTRAINT fuel_source_controls_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transaction_classification_event
    ADD CONSTRAINT fuel_transaction_classification_event_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transaction_financial_event
    ADD CONSTRAINT fuel_transaction_financial_event_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transactions
    ADD CONSTRAINT fuel_transactions_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plan_loads
    ADD CONSTRAINT future_movement_plan_loads_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plans
    ADD CONSTRAINT future_movement_plans_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_commercial_evidence
    ADD CONSTRAINT load_commercial_evidence_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_custody_events
    ADD CONSTRAINT load_custody_events_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_dispatch_instructions
    ADD CONSTRAINT load_dispatch_instructions_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_notes
    ADD CONSTRAINT load_notes_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_pod_evidence
    ADD CONSTRAINT load_pod_evidence_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_stop_actions
    ADD CONSTRAINT load_stop_actions_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_stops
    ADD CONSTRAINT load_stops_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_workspace_drafts
    ADD CONSTRAINT load_workspace_drafts_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT loads_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.pay_entries
    ADD CONSTRAINT pay_entries_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.pay_periods
    ADD CONSTRAINT pay_periods_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.pay_profiles
    ADD CONSTRAINT pay_profiles_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.payees
    ADD CONSTRAINT payees_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_document_upload_tokens
    ADD CONSTRAINT people_document_upload_tokens_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_hire_packets
    ADD CONSTRAINT people_hire_packets_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people
    ADD CONSTRAINT people_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_applications
    ADD CONSTRAINT person_applications_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_credentials
    ADD CONSTRAINT person_credentials_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_phones
    ADD CONSTRAINT person_phones_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_roles
    ADD CONSTRAINT person_roles_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_work_details
    ADD CONSTRAINT person_work_details_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.driver_equipment_defaults
    ADD CONSTRAINT pk_driver_equipment_defaults PRIMARY KEY (tenant_id, person_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.equipment_current_attachments
    ADD CONSTRAINT pk_equipment_current_attachments PRIMARY KEY (tenant_id, truck_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_customs_snapshots
    ADD CONSTRAINT pk_load_customs_snapshots PRIMARY KEY (load_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_load_number_periods
    ADD CONSTRAINT pk_tenant_load_number_periods PRIMARY KEY (tenant_id, period);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.rbac_member_limits
    ADD CONSTRAINT rbac_member_limits_pkey PRIMARY KEY (member_source, member_id, item_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.rbac_member_policies
    ADD CONSTRAINT rbac_member_policies_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.rbac_policies
    ADD CONSTRAINT rbac_policies_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.rbac_policy_cells
    ADD CONSTRAINT rbac_policy_cells_pkey PRIMARY KEY (policy_id, item_id);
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
ALTER TABLE ONLY public.tenant_dispatch_numbering
    ADD CONSTRAINT tenant_dispatch_numbering_pkey PRIMARY KEY (tenant_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_email_accounts
    ADD CONSTRAINT tenant_email_accounts_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_email_mailboxes
    ADD CONSTRAINT tenant_email_mailboxes_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_user_invites
    ADD CONSTRAINT tenant_user_invites_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_users
    ADD CONSTRAINT tenant_users_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.terminals
    ADD CONSTRAINT terminals_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_file_source_rows
    ADD CONSTRAINT toll_file_source_rows_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_manual_entry_stages
    ADD CONSTRAINT toll_manual_entry_stages_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_review_field_corrections
    ADD CONSTRAINT toll_pdf_review_field_corrections_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_review_rows
    ADD CONSTRAINT toll_pdf_review_rows_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_statement_review
    ADD CONSTRAINT toll_pdf_statement_review_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_source_batches
    ADD CONSTRAINT toll_source_batches_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_transactions
    ADD CONSTRAINT toll_transactions_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trailer_unit_number_history
    ADD CONSTRAINT trailer_unit_number_history_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trailers
    ADD CONSTRAINT trailers_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trip_loads
    ADD CONSTRAINT trip_loads_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trips
    ADD CONSTRAINT trips_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.truck_ownership_history
    ADD CONSTRAINT truck_ownership_history_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.truck_unit_number_history
    ADD CONSTRAINT truck_unit_number_history_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trucks
    ADD CONSTRAINT trucks_pkey PRIMARY KEY (id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.application_access_tokens
    ADD CONSTRAINT uq_application_access_tokens_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.company_profile
    ADD CONSTRAINT uq_company_profile_tenant_id UNIQUE (tenant_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.compensation_profiles
    ADD CONSTRAINT uq_compensation_profiles_payee_effective_from UNIQUE (tenant_id, payee_id, effective_from);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.customs_brokers
    ADD CONSTRAINT uq_customs_brokers_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.domain_event_outbox
    ADD CONSTRAINT uq_domain_event_outbox_event_id UNIQUE (event_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_reviews
    ADD CONSTRAINT uq_email_intake_reviews_tenant_thread UNIQUE (tenant_id, email_thread_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_message_attachments
    ADD CONSTRAINT uq_email_message_attachments_tenant_provider_message_attachment UNIQUE (tenant_id, provider, message_id, external_attachment_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_messages
    ADD CONSTRAINT uq_email_messages_tenant_provider_external_message_id UNIQUE (tenant_id, provider, external_message_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_threads
    ADD CONSTRAINT uq_email_threads_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_threads
    ADD CONSTRAINT uq_email_threads_tenant_provider_external_thread_id UNIQUE (tenant_id, provider, external_thread_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plans
    ADD CONSTRAINT uq_fmp_tenant_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_bvd_field_correction
    ADD CONSTRAINT uq_fuel_bvd_field_correction_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_bvd
    ADD CONSTRAINT uq_fuel_bvd_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_card_account_assignments
    ADD CONSTRAINT uq_fuel_card_account_assignments_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_charge_category
    ADD CONSTRAINT uq_fuel_charge_category_code UNIQUE (code);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_extraction_corrections
    ADD CONSTRAINT uq_fuel_extraction_corrections_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_nationwide_field_correction
    ADD CONSTRAINT uq_fuel_nationwide_field_correction_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_nationwide
    ADD CONSTRAINT uq_fuel_nationwide_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_oo_pricing_rules
    ADD CONSTRAINT uq_fuel_oo_pricing_rules_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_provider_category_mapping
    ADD CONSTRAINT uq_fuel_provider_category_mapping_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_provider_connections
    ADD CONSTRAINT uq_fuel_provider_connections_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_source_batches
    ADD CONSTRAINT uq_fuel_source_batches_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_source_controls
    ADD CONSTRAINT uq_fuel_source_controls_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transactions
    ADD CONSTRAINT uq_fuel_transactions_tenant_batch_source_row_order UNIQUE (tenant_id, batch_id, source_row_order);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transactions
    ADD CONSTRAINT uq_fuel_transactions_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_commercial_evidence
    ADD CONSTRAINT uq_load_commercial_evidence_tenant_draft UNIQUE (tenant_id, workspace_draft_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_commercial_evidence
    ADD CONSTRAINT uq_load_commercial_evidence_tenant_load_kind UNIQUE (tenant_id, load_id, evidence_kind);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_workspace_drafts
    ADD CONSTRAINT uq_load_workspace_drafts_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT uq_loads_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT uq_loads_tenant_load_number UNIQUE (tenant_id, load_number);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.payees
    ADD CONSTRAINT uq_payees_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_document_upload_tokens
    ADD CONSTRAINT uq_people_document_upload_tokens_token_hash UNIQUE (token_hash);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_hire_packets
    ADD CONSTRAINT uq_people_hire_packets_tenant_source_application UNIQUE (tenant_id, source_application_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people
    ADD CONSTRAINT uq_people_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_applications
    ADD CONSTRAINT uq_person_applications_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_work_details
    ADD CONSTRAINT uq_person_work_details_tenant_person UNIQUE (tenant_id, person_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.rbac_member_policies
    ADD CONSTRAINT uq_rbac_member_policies_member_policy UNIQUE (tenant_id, member_source, member_id, policy_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.rbac_policies
    ADD CONSTRAINT uq_rbac_policies_tenant_name UNIQUE (tenant_id, name);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_email_accounts
    ADD CONSTRAINT uq_tenant_email_accounts_tenant_provider_primary UNIQUE (tenant_id, provider);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_user_invites
    ADD CONSTRAINT uq_tenant_user_invites_token_hash UNIQUE (token_hash);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_users
    ADD CONSTRAINT uq_tenant_users_person_id UNIQUE (person_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_users
    ADD CONSTRAINT uq_tenant_users_tenant_email_norm UNIQUE (tenant_id, email_norm);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_file_source_rows
    ADD CONSTRAINT uq_toll_file_source_rows_tenant_batch_source_row_order UNIQUE (tenant_id, batch_id, source_row_order);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_file_source_rows
    ADD CONSTRAINT uq_toll_file_source_rows_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_manual_entry_stages
    ADD CONSTRAINT uq_toll_manual_entry_stages_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_review_field_corrections
    ADD CONSTRAINT uq_toll_pdf_review_field_corrections_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_review_rows
    ADD CONSTRAINT uq_toll_pdf_review_rows_tenant_batch_source_row_order UNIQUE (tenant_id, batch_id, source_row_order);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_review_rows
    ADD CONSTRAINT uq_toll_pdf_review_rows_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_statement_review
    ADD CONSTRAINT uq_toll_pdf_statement_review_tenant_batch UNIQUE (tenant_id, batch_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_statement_review
    ADD CONSTRAINT uq_toll_pdf_statement_review_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_source_batches
    ADD CONSTRAINT uq_toll_source_batches_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_transactions
    ADD CONSTRAINT uq_toll_transactions_tenant_batch_source_row_order UNIQUE (tenant_id, batch_id, source_row_order);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_transactions
    ADD CONSTRAINT uq_toll_transactions_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_transactions
    ADD CONSTRAINT uq_toll_transactions_tenant_manual_stage UNIQUE (tenant_id, manual_stage_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_transactions
    ADD CONSTRAINT uq_toll_transactions_tenant_pdf_review_row UNIQUE (tenant_id, pdf_review_row_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trailer_unit_number_history
    ADD CONSTRAINT uq_trailer_unit_number_history_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trailers
    ADD CONSTRAINT uq_trailers_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trailers
    ADD CONSTRAINT uq_trailers_tenant_unit_number UNIQUE (tenant_id, unit_number);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.truck_ownership_history
    ADD CONSTRAINT uq_truck_ownership_history_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.truck_unit_number_history
    ADD CONSTRAINT uq_truck_unit_number_history_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trucks
    ADD CONSTRAINT uq_trucks_tenant_id_id UNIQUE (tenant_id, id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trucks
    ADD CONSTRAINT uq_trucks_tenant_unit_number UNIQUE (tenant_id, unit_number);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trucks
    ADD CONSTRAINT uq_trucks_tenant_vin UNIQUE (tenant_id, vin);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_application_access_tokens_tenant_application_id ON public.application_access_tokens USING btree (tenant_id, application_id);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX ix_application_access_tokens_token ON public.application_access_tokens USING btree (token);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX ix_application_access_tokens_token_hash ON public.application_access_tokens USING btree (token_hash);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_audit_events_tenant_actor_time ON public.audit_events USING btree (tenant_id, actor_user_id, event_at DESC, id DESC) WHERE (actor_user_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_audit_events_tenant_correlation_time ON public.audit_events USING btree (tenant_id, correlation_id, event_at DESC, id DESC) WHERE (correlation_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_audit_events_tenant_entity_time ON public.audit_events USING btree (tenant_id, entity_type, entity_id, event_at DESC, id DESC);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_audit_events_tenant_module_time ON public.audit_events USING btree (tenant_id, module, event_at DESC, id DESC);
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
CREATE INDEX ix_broker_aliases_broker_id ON public.broker_aliases USING btree (broker_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_broker_aliases_tenant_broker ON public.broker_aliases USING btree (tenant_id, broker_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_broker_aliases_tenant_id ON public.broker_aliases USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_broker_contacts_broker_id ON public.broker_contacts USING btree (broker_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_broker_contacts_tenant_broker_active ON public.broker_contacts USING btree (tenant_id, broker_id, is_active);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_broker_contacts_tenant_id ON public.broker_contacts USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_broker_domains_broker_id ON public.broker_domains USING btree (broker_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_broker_domains_tenant_broker ON public.broker_domains USING btree (tenant_id, broker_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_broker_domains_tenant_id ON public.broker_domains USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_broker_known_senders_broker_id ON public.broker_known_senders USING btree (broker_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_broker_known_senders_tenant_broker ON public.broker_known_senders USING btree (tenant_id, broker_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_broker_known_senders_tenant_id ON public.broker_known_senders USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_brokers_platform_global_broker_id ON public.brokers USING btree (platform_global_broker_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_brokers_tenant_active_name ON public.brokers USING btree (tenant_id, is_active, name);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_brokers_tenant_id ON public.brokers USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_compensation_profiles_payee_id ON public.compensation_profiles USING btree (payee_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_compensation_profiles_tenant_id ON public.compensation_profiles USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_customs_broker_contacts_tenant_broker ON public.customs_broker_contacts USING btree (tenant_id, customs_broker_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_customs_broker_contacts_tenant_id ON public.customs_broker_contacts USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_customs_brokers_tenant_id ON public.customs_brokers USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_customs_brokers_tenant_legal_name ON public.customs_brokers USING btree (tenant_id, legal_name);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_dispatch_trips_tenant_id ON public.dispatch_trips USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_dispatch_trips_tenant_status ON public.dispatch_trips USING btree (tenant_id, status);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX ix_dispatch_trips_tenant_trip_number ON public.dispatch_trips USING btree (tenant_id, trip_number);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_domain_event_outbox_pending ON public.domain_event_outbox USING btree (published_at, id) WHERE (published_at IS NULL);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_domain_event_outbox_tenant_aggregate_id ON public.domain_event_outbox USING btree (tenant_id, aggregate_type, aggregate_id, id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_driver_document_files_driver_document_id ON public.people_document_files USING btree (people_document_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_driver_document_files_is_active ON public.people_document_files USING btree (is_active);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_driver_document_files_tenant_id ON public.people_document_files USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_driver_documents_doc_type ON public.people_documents USING btree (doc_type);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_driver_documents_expiry_date ON public.people_documents USING btree (expiry_date);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_driver_documents_is_active ON public.people_documents USING btree (is_active);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_driver_documents_is_current ON public.people_documents USING btree (is_current);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_driver_documents_tenant_id ON public.people_documents USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_driver_equipment_defaults_tenant_truck ON public.driver_equipment_defaults USING btree (tenant_id, default_truck_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_efl_created ON public.extraction_field_learning_events USING btree (created_at);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_efl_event_kind ON public.extraction_field_learning_events USING btree (event_kind);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_efl_field_path ON public.extraction_field_learning_events USING btree (field_path);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_efl_origin ON public.extraction_field_learning_events USING btree (origin_type, origin_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_efl_tenant ON public.extraction_field_learning_events USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_intake_qr_extractions_message_id ON public.email_intake_qr_extractions USING btree (message_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_intake_qr_extractions_tenant_attachment ON public.email_intake_qr_extractions USING btree (tenant_id, attachment_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_intake_qr_extractions_tenant_id ON public.email_intake_qr_extractions USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_intake_qr_extractions_tenant_normalized_value ON public.email_intake_qr_extractions USING btree (tenant_id, normalized_value) WHERE (normalized_value IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_intake_qr_extractions_tenant_raw_value ON public.email_intake_qr_extractions USING btree (tenant_id, raw_value);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_intake_qr_extractions_thread_id ON public.email_intake_qr_extractions USING btree (thread_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_intake_review_events_review_id ON public.email_intake_review_events USING btree (email_intake_review_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_intake_review_events_tenant_created ON public.email_intake_review_events USING btree (tenant_id, created_at);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_intake_reviews_tenant_status ON public.email_intake_reviews USING btree (tenant_id, status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_intake_reviews_thread ON public.email_intake_reviews USING btree (tenant_id, email_thread_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_message_attachments_message_id ON public.email_message_attachments USING btree (message_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_message_attachments_tenant_content_sha256 ON public.email_message_attachments USING btree (tenant_id, content_sha256);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_message_attachments_tenant_id ON public.email_message_attachments USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_messages_tenant_id ON public.email_messages USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_messages_thread_id ON public.email_messages USING btree (thread_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_threads_intake_bucket ON public.email_threads USING btree (intake_bucket);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_threads_tenant_id ON public.email_threads USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_email_threads_tenant_workspace_draft ON public.email_threads USING btree (tenant_id, workspace_draft_id) WHERE (workspace_draft_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fleet_documents_entity ON public.fleet_documents USING btree (entity_type, entity_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fleet_documents_tenant_id ON public.fleet_documents USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fmp_person_id ON public.future_movement_plans USING btree (person_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fmp_tenant_status ON public.future_movement_plans USING btree (tenant_id, status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fmpl_tenant_load ON public.future_movement_plan_loads USING btree (tenant_id, load_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fmpl_tenant_plan ON public.future_movement_plan_loads USING btree (tenant_id, plan_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_bvd_field_correction_tenant ON public.fuel_bvd_field_correction USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_bvd_field_correction_tenant_import ON public.fuel_bvd_field_correction USING btree (tenant_id, import_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_bvd_field_correction_tenant_row_field ON public.fuel_bvd_field_correction USING btree (tenant_id, fuel_bvd_id, field_name, id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_bvd_import_stage_tenant ON public.fuel_bvd_import_stage USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_bvd_import_stage_tenant_invoice ON public.fuel_bvd_import_stage USING btree (tenant_id, invoice_number);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_bvd_import_stage_tenant_sha ON public.fuel_bvd_import_stage USING btree (tenant_id, source_file_sha256);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_bvd_import_stage_tenant_status ON public.fuel_bvd_import_stage USING btree (tenant_id, status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_bvd_stage_field_correction_tenant_stage ON public.fuel_bvd_stage_field_correction USING btree (tenant_id, stage_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_bvd_stage_row_tenant ON public.fuel_bvd_stage_row USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_bvd_stage_row_tenant_stage ON public.fuel_bvd_stage_row USING btree (tenant_id, stage_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_bvd_tenant_id ON public.fuel_bvd USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_bvd_tenant_import ON public.fuel_bvd USING btree (tenant_id, import_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_bvd_tenant_import_row ON public.fuel_bvd USING btree (tenant_id, import_id, source_row_number);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_card_account_assignments_tenant_account ON public.fuel_card_account_assignments USING btree (tenant_id, provider_code, account_reference);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_card_account_assignments_tenant_card ON public.fuel_card_account_assignments USING btree (tenant_id, provider_code, card_or_account_id, effective_from);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_card_account_assignments_tenant_id ON public.fuel_card_account_assignments USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_extraction_corrections_tenant_batch ON public.fuel_extraction_corrections USING btree (tenant_id, batch_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_extraction_corrections_tenant_entity ON public.fuel_extraction_corrections USING btree (tenant_id, entity_type, entity_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_extraction_corrections_tenant_id ON public.fuel_extraction_corrections USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_manual_entry_stage_tenant ON public.fuel_manual_entry_stage USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_manual_entry_stage_tenant_status ON public.fuel_manual_entry_stage USING btree (tenant_id, status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_nationwide_field_correction_tenant ON public.fuel_nationwide_field_correction USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_nationwide_field_correction_tenant_import ON public.fuel_nationwide_field_correction USING btree (tenant_id, import_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_nationwide_import_stage_tenant ON public.fuel_nationwide_import_stage USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_nationwide_import_stage_tenant_sha ON public.fuel_nationwide_import_stage USING btree (tenant_id, source_file_sha256);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_nationwide_import_stage_tenant_status ON public.fuel_nationwide_import_stage USING btree (tenant_id, status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_nationwide_stage_field_correction_tenant_stage ON public.fuel_nationwide_stage_field_correction USING btree (tenant_id, stage_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_nationwide_stage_row_tenant ON public.fuel_nationwide_stage_row USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_nationwide_stage_row_tenant_stage ON public.fuel_nationwide_stage_row USING btree (tenant_id, stage_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_nationwide_tenant_id ON public.fuel_nationwide USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_nationwide_tenant_import ON public.fuel_nationwide USING btree (tenant_id, import_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_nationwide_tenant_import_row ON public.fuel_nationwide USING btree (tenant_id, import_id, source_row_number);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_oo_pricing_rules_tenant_id ON public.fuel_oo_pricing_rules USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_oo_pricing_rules_tenant_payee_from ON public.fuel_oo_pricing_rules USING btree (tenant_id, owner_operator_payee_id, effective_from);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_provider_category_mapping_tenant ON public.fuel_provider_category_mapping USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX ix_fuel_provider_connections_tenant_credential_ref ON public.fuel_provider_connections USING btree (tenant_id, credential_ref) WHERE (credential_ref IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_provider_connections_tenant_id ON public.fuel_provider_connections USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_provider_connections_tenant_provider ON public.fuel_provider_connections USING btree (tenant_id, provider_code);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_source_batches_tenant_id ON public.fuel_source_batches USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_source_batches_tenant_provider ON public.fuel_source_batches USING btree (tenant_id, provider_code);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX ix_fuel_source_batches_tenant_source_hash ON public.fuel_source_batches USING btree (tenant_id, source_hash) WHERE (source_hash IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_source_batches_tenant_status ON public.fuel_source_batches USING btree (tenant_id, status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_source_controls_tenant_batch ON public.fuel_source_controls USING btree (tenant_id, batch_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_source_controls_tenant_currency ON public.fuel_source_controls USING btree (tenant_id, currency);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_source_controls_tenant_id ON public.fuel_source_controls USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_source_controls_tenant_type ON public.fuel_source_controls USING btree (tenant_id, control_type);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_transactions_tenant_batch ON public.fuel_transactions USING btree (tenant_id, batch_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_transactions_tenant_date ON public.fuel_transactions USING btree (tenant_id, transaction_date);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_transactions_tenant_id ON public.fuel_transactions USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_transactions_tenant_provider_txn ON public.fuel_transactions USING btree (tenant_id, source_vendor, account_reference, provider_transaction_identity);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_txn_classification_event_tenant_txn ON public.fuel_transaction_classification_event USING btree (tenant_id, fuel_transaction_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_fuel_txn_financial_event_tenant_txn ON public.fuel_transaction_financial_event USING btree (tenant_id, fuel_transaction_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_future_movement_plans_converted_trip_id ON public.future_movement_plans USING btree (converted_trip_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_future_movement_plans_tenant_id ON public.future_movement_plans USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_ldi_tenant_inbound_trip ON public.load_dispatch_instructions USING btree (tenant_id, inbound_trip_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_ldi_tenant_load ON public.load_dispatch_instructions USING btree (tenant_id, load_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_commercial_evidence_tenant_id ON public.load_commercial_evidence USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_custody_events_tenant_id ON public.load_custody_events USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_custody_events_tenant_load_corrects ON public.load_custody_events USING btree (tenant_id, load_id, corrects_event_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_custody_events_tenant_load_occurred ON public.load_custody_events USING btree (tenant_id, load_id, occurred_at);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_custody_events_tenant_trip_occurred ON public.load_custody_events USING btree (tenant_id, trip_id, occurred_at);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_customs_snapshots_tenant_id ON public.load_customs_snapshots USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_notes_created_at ON public.load_notes USING btree (load_id, created_at);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_notes_load_id ON public.load_notes USING btree (load_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_notes_tenant_id ON public.load_notes USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_pod_evidence_tenant_id ON public.load_pod_evidence USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_pod_evidence_tenant_load ON public.load_pod_evidence USING btree (tenant_id, load_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_stop_actions_load_stop_id ON public.load_stop_actions USING btree (load_stop_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_stops_load_id ON public.load_stops USING btree (load_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_stops_tenant_id ON public.load_stops USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_workspace_drafts_tenant_creator_updated ON public.load_workspace_drafts USING btree (tenant_id, created_by_platform_user_id, updated_at DESC);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_workspace_drafts_tenant_email_thread ON public.load_workspace_drafts USING btree (tenant_id, email_thread_id) WHERE (email_thread_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_workspace_drafts_tenant_id ON public.load_workspace_drafts USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_load_workspace_drafts_tenant_status_expires ON public.load_workspace_drafts USING btree (tenant_id, status, expires_at);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_loads_active_dispatch_trip_id ON public.loads USING btree (active_dispatch_trip_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_loads_active_trip_id ON public.loads USING btree (active_trip_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_loads_broker_contact_id ON public.loads USING btree (broker_contact_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_loads_broker_id ON public.loads USING btree (broker_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_loads_customs_broker_id ON public.loads USING btree (customs_broker_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_loads_person_id ON public.loads USING btree (person_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_loads_status ON public.loads USING btree (status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_loads_tenant_custody_owner ON public.loads USING btree (tenant_id, custody_owner);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_loads_tenant_id ON public.loads USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_loads_tenant_id_active_trip_id ON public.loads USING btree (tenant_id, active_trip_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_loads_trailer_id ON public.loads USING btree (trailer_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_loads_trip_number ON public.loads USING btree (trip_number);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_loads_truck_id ON public.loads USING btree (truck_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_pay_entries_active ON public.pay_entries USING btree (tenant_id, is_active);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_pay_entries_tenant_entry_type ON public.pay_entries USING btree (tenant_id, entry_type);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_pay_entries_tenant_period ON public.pay_entries USING btree (tenant_id, pay_period_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_pay_entries_tenant_person ON public.pay_entries USING btree (tenant_id, person_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_pay_periods_dates ON public.pay_periods USING btree (tenant_id, start_date, end_date);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_pay_periods_status ON public.pay_periods USING btree (status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_pay_periods_tenant_id ON public.pay_periods USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_pay_profiles_active ON public.pay_profiles USING btree (tenant_id, is_active);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_pay_profiles_tenant_person ON public.pay_profiles USING btree (tenant_id, person_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_payees_tenant_id ON public.payees USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_people_document_upload_tokens_tenant_person ON public.people_document_upload_tokens USING btree (tenant_id, person_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_people_documents_tenant_id_person_id ON public.people_documents USING btree (tenant_id, person_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_people_hire_packets_tenant_person ON public.people_hire_packets USING btree (tenant_id, person_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_people_platform_user_id ON public.people USING btree (platform_user_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_people_tenant_id ON public.people USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_people_tenant_status ON public.people USING btree (tenant_id, status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_person_applications_tenant_application_type ON public.person_applications USING btree (tenant_id, application_type);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_person_applications_tenant_id ON public.person_applications USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_person_applications_tenant_person_id ON public.person_applications USING btree (tenant_id, person_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_person_applications_tenant_status ON public.person_applications USING btree (tenant_id, status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_person_credentials_tenant_person ON public.person_credentials USING btree (tenant_id, person_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_person_phones_person_id ON public.person_phones USING btree (person_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_person_phones_tenant_id ON public.person_phones USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_person_roles_person_id ON public.person_roles USING btree (person_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_person_roles_tenant_id ON public.person_roles USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_person_work_details_person_id ON public.person_work_details USING btree (person_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_person_work_details_tenant_id ON public.person_work_details USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_rbac_member_limits_member ON public.rbac_member_limits USING btree (tenant_id, member_source, member_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_rbac_member_limits_tenant_id ON public.rbac_member_limits USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_rbac_member_policies_member ON public.rbac_member_policies USING btree (tenant_id, member_source, member_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_rbac_member_policies_tenant_id ON public.rbac_member_policies USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_rbac_policies_tenant_id ON public.rbac_policies USING btree (tenant_id);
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
CREATE INDEX ix_tenant_email_accounts_tenant_id ON public.tenant_email_accounts USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_tenant_email_accounts_tenant_provider_primary ON public.tenant_email_accounts USING btree (tenant_id, provider, is_primary);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_tenant_email_mailboxes_tenant_id ON public.tenant_email_mailboxes USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_tenant_email_mailboxes_tenant_primary ON public.tenant_email_mailboxes USING btree (tenant_id, is_primary);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_tenant_user_invites_tenant_id ON public.tenant_user_invites USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_tenant_user_invites_tu ON public.tenant_user_invites USING btree (tenant_id, tenant_user_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_tenant_users_tenant_id ON public.tenant_users USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_tenant_users_tenant_id_email ON public.tenant_users USING btree (tenant_id, email_norm);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_tenant_users_tenant_workspace_status ON public.tenant_users USING btree (tenant_id, workspace_status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_terminals_tenant_id ON public.terminals USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_terminals_tenant_id_is_active ON public.terminals USING btree (tenant_id, is_active);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_file_source_rows_tenant_batch ON public.toll_file_source_rows USING btree (tenant_id, batch_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_file_source_rows_tenant_id ON public.toll_file_source_rows USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_manual_entry_stages_tenant_id ON public.toll_manual_entry_stages USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_manual_entry_stages_tenant_status ON public.toll_manual_entry_stages USING btree (tenant_id, status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_pdf_review_field_corrections_tenant_id ON public.toll_pdf_review_field_corrections USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_pdf_review_field_corrections_tenant_row_field ON public.toll_pdf_review_field_corrections USING btree (tenant_id, review_row_id, field_name, id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_pdf_review_rows_tenant_batch ON public.toll_pdf_review_rows USING btree (tenant_id, batch_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_pdf_review_rows_tenant_id ON public.toll_pdf_review_rows USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_pdf_statement_review_tenant_batch ON public.toll_pdf_statement_review USING btree (tenant_id, batch_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_pdf_statement_review_tenant_id ON public.toll_pdf_statement_review USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_pdf_statement_review_tenant_status ON public.toll_pdf_statement_review USING btree (tenant_id, review_status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_source_batches_tenant_id ON public.toll_source_batches USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_source_batches_tenant_provider ON public.toll_source_batches USING btree (tenant_id, provider_code);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_source_batches_tenant_source_hash ON public.toll_source_batches USING btree (tenant_id, source_hash);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_source_batches_tenant_source_import_ref ON public.toll_source_batches USING btree (tenant_id, source_import_ref);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_source_batches_tenant_status ON public.toll_source_batches USING btree (tenant_id, status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_transactions_tenant_batch ON public.toll_transactions USING btree (tenant_id, batch_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_transactions_tenant_date ON public.toll_transactions USING btree (tenant_id, transaction_date);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_transactions_tenant_id ON public.toll_transactions USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_transactions_tenant_provider_txn ON public.toll_transactions USING btree (tenant_id, provider_transaction_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_transactions_tenant_truck_datetime ON public.toll_transactions USING btree (tenant_id, truck_id, transaction_datetime);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_toll_transactions_tenant_unit_datetime ON public.toll_transactions USING btree (tenant_id, unit_number_snapshot, transaction_datetime);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trailer_unit_number_history_tenant_id ON public.trailer_unit_number_history USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trailer_unit_number_history_tenant_trailer ON public.trailer_unit_number_history USING btree (tenant_id, trailer_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trailer_unit_number_history_tenant_unit_from ON public.trailer_unit_number_history USING btree (tenant_id, unit_number, effective_from);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trailers_ownership_type ON public.trailers USING btree (ownership_type);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trailers_plate_number ON public.trailers USING btree (plate_number);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trailers_status ON public.trailers USING btree (status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trailers_tenant_id ON public.trailers USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trailers_tenant_placement_terminal ON public.trailers USING btree (tenant_id, placement_terminal_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trailers_unit_number ON public.trailers USING btree (tenant_id, unit_number);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trip_loads_tenant_load_id ON public.trip_loads USING btree (tenant_id, load_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trip_loads_tenant_status_within ON public.trip_loads USING btree (tenant_id, status_within_trip);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trip_loads_tenant_trip_id ON public.trip_loads USING btree (tenant_id, trip_id);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX ix_trips_legacy_dispatch_trip_id ON public.trips USING btree (legacy_dispatch_trip_id) WHERE (legacy_dispatch_trip_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trips_tenant_id ON public.trips USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trips_tenant_id_job_type ON public.trips USING btree (tenant_id, job_type);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trips_tenant_id_person_id ON public.trips USING btree (tenant_id, person_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trips_tenant_id_status ON public.trips USING btree (tenant_id, status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trips_tenant_id_trailer_id ON public.trips USING btree (tenant_id, trailer_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trips_tenant_id_truck_id ON public.trips USING btree (tenant_id, truck_id);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX ix_trips_tenant_trip_number ON public.trips USING btree (tenant_id, trip_number);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_truck_ownership_history_tenant_id ON public.truck_ownership_history USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_truck_ownership_history_tenant_truck ON public.truck_ownership_history USING btree (tenant_id, truck_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_truck_ownership_history_tenant_truck_from ON public.truck_ownership_history USING btree (tenant_id, truck_id, effective_from);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_truck_unit_number_history_tenant_id ON public.truck_unit_number_history USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_truck_unit_number_history_tenant_truck ON public.truck_unit_number_history USING btree (tenant_id, truck_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_truck_unit_number_history_tenant_unit_from ON public.truck_unit_number_history USING btree (tenant_id, unit_number, effective_from);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trucks_ownership_type ON public.trucks USING btree (ownership_type);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trucks_plate_number ON public.trucks USING btree (plate_number);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trucks_status ON public.trucks USING btree (status);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trucks_tenant_id ON public.trucks USING btree (tenant_id);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trucks_unit_number ON public.trucks USING btree (tenant_id, unit_number);
"""
    )
    op.execute(
        r"""
CREATE INDEX ix_trucks_vin ON public.trucks USING btree (tenant_id, vin);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_broker_aliases_tenant_alias_active ON public.broker_aliases USING btree (tenant_id, alias) WHERE (is_active IS TRUE);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_broker_domains_one_primary_active ON public.broker_domains USING btree (tenant_id, broker_id) WHERE ((is_active IS TRUE) AND (is_primary IS TRUE));
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_broker_domains_tenant_domain_active ON public.broker_domains USING btree (tenant_id, domain) WHERE (is_active IS TRUE);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_broker_known_senders_tenant_email_active ON public.broker_known_senders USING btree (tenant_id, email_normalized) WHERE (is_active IS TRUE);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_brokers_tenant_platform_global_broker ON public.brokers USING btree (tenant_id, platform_global_broker_id) WHERE (platform_global_broker_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_compensation_profiles_one_open_version ON public.compensation_profiles USING btree (tenant_id, payee_id) WHERE (effective_to IS NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_dispatch_trips_tenant_load_active ON public.dispatch_trips USING btree (tenant_id, load_id) WHERE (((status)::text = 'active'::text) AND (load_id IS NOT NULL));
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_dispatch_trips_tenant_trailer_move_active ON public.dispatch_trips USING btree (tenant_id, trailer_move_id) WHERE (((status)::text = 'active'::text) AND (trailer_move_id IS NOT NULL));
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_email_intake_qr_tenant_attachment_raw ON public.email_intake_qr_extractions USING btree (tenant_id, attachment_id, raw_value) WHERE (attachment_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_email_intake_qr_tenant_message_raw ON public.email_intake_qr_extractions USING btree (tenant_id, message_id, raw_value) WHERE (attachment_id IS NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_equipment_current_tenant_person ON public.equipment_current_attachments USING btree (tenant_id, person_id) WHERE (person_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_equipment_current_tenant_trailer ON public.equipment_current_attachments USING btree (tenant_id, trailer_id) WHERE (trailer_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_fmp_tenant_conversion_idem ON public.future_movement_plans USING btree (tenant_id, conversion_idempotency_key) WHERE (conversion_idempotency_key IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_fmpl_one_open_reservation_per_load ON public.future_movement_plan_loads USING btree (tenant_id, load_id) WHERE ((released_at IS NULL) AND (converted_at IS NULL));
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_fuel_provider_category_mapping_tenant_scope_key ON public.fuel_provider_category_mapping USING btree (tenant_id, provider_code, provider_section, normalized_reason_key) WHERE ((active IS TRUE) AND (tenant_id IS NOT NULL));
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_fuel_source_batches_tenant_provider_import_ref ON public.fuel_source_batches USING btree (tenant_id, provider_code, source_import_ref) WHERE (source_import_ref IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_fuel_source_controls_tenant_batch_source_row_order ON public.fuel_source_controls USING btree (tenant_id, batch_id, source_row_order) WHERE (source_row_order IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_load_custody_events_idempotency ON public.load_custody_events USING btree (tenant_id, load_id, idempotency_key) WHERE (idempotency_key IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_load_workspace_drafts_tenant_promoted_load_id ON public.load_workspace_drafts USING btree (tenant_id, promoted_load_id) WHERE (promoted_load_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_load_workspace_drafts_tenant_promotion_idempotency_key ON public.load_workspace_drafts USING btree (tenant_id, promotion_idempotency_key) WHERE (promotion_idempotency_key IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_loads_tenant_promotion_origin_draft ON public.loads USING btree (tenant_id, promotion_origin_workspace_draft_id) WHERE (promotion_origin_workspace_draft_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_pay_entries_unique ON public.pay_entries USING btree (tenant_id, person_id, entry_type, work_date, reference_code);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_payees_tenant_person_id ON public.payees USING btree (tenant_id, person_id) WHERE (person_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_people_tenant_email_norm ON public.people USING btree (tenant_id, lower(btrim((email)::text))) WHERE (COALESCE(btrim((email)::text), ''::text) <> ''::text);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_people_tenant_employee_number ON public.people USING btree (tenant_id, employee_number) WHERE (employee_number IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_people_tenant_platform_user_id ON public.people USING btree (tenant_id, platform_user_id) WHERE (platform_user_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_people_tenant_user_id ON public.people USING btree (tenant_id, user_id);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_person_credentials_no_dup_current ON public.person_credentials USING btree (tenant_id, credential_type, upper(btrim((number)::text)), upper(btrim((COALESCE(region, ''::character varying))::text)), upper(btrim((COALESCE(country, ''::character varying))::text))) WHERE (is_current AND (number IS NOT NULL));
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_person_credentials_one_current_cdl ON public.person_credentials USING btree (tenant_id, person_id) WHERE (((credential_type)::text = 'CDL'::text) AND is_current);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_terminals_tenant_id_name ON public.terminals USING btree (tenant_id, name);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_trailers_tenant_vin ON public.trailers USING btree (tenant_id, vin) WHERE (vin IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_trip_loads_one_open_active_per_load ON public.trip_loads USING btree (tenant_id, load_id) WHERE (((status_within_trip)::text = 'active'::text) AND (completed_at IS NULL) AND (removed_at IS NULL));
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_trip_loads_one_open_planned_per_load ON public.trip_loads USING btree (tenant_id, load_id) WHERE (((status_within_trip)::text = 'planned'::text) AND (completed_at IS NULL) AND (removed_at IS NULL));
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX uq_trip_loads_open_membership ON public.trip_loads USING btree (tenant_id, trip_id, load_id) WHERE (((status_within_trip)::text = ANY ((ARRAY['planned'::character varying, 'active'::character varying])::text[])) AND (completed_at IS NULL) AND (removed_at IS NULL));
"""
    )
    op.execute(
        r"""
CREATE UNIQUE INDEX ux_audit_events_legacy_tenant_audit_log_id ON public.audit_events USING btree (legacy_tenant_audit_log_id) WHERE (legacy_tenant_audit_log_id IS NOT NULL);
"""
    )
    op.execute(
        r"""
CREATE TRIGGER trg_people_user_id_immutable BEFORE UPDATE ON public.people FOR EACH ROW EXECUTE FUNCTION public.people_user_id_immutable();
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.broker_aliases
    ADD CONSTRAINT broker_aliases_broker_id_fkey FOREIGN KEY (broker_id) REFERENCES public.brokers(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.broker_contacts
    ADD CONSTRAINT broker_contacts_broker_id_fkey FOREIGN KEY (broker_id) REFERENCES public.brokers(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.broker_domains
    ADD CONSTRAINT broker_domains_broker_id_fkey FOREIGN KEY (broker_id) REFERENCES public.brokers(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.broker_known_senders
    ADD CONSTRAINT broker_known_senders_broker_id_fkey FOREIGN KEY (broker_id) REFERENCES public.brokers(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_qr_extractions
    ADD CONSTRAINT email_intake_qr_extractions_attachment_id_fkey FOREIGN KEY (attachment_id) REFERENCES public.email_message_attachments(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_qr_extractions
    ADD CONSTRAINT email_intake_qr_extractions_linked_broker_id_fkey FOREIGN KEY (linked_broker_id) REFERENCES public.brokers(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_qr_extractions
    ADD CONSTRAINT email_intake_qr_extractions_linked_load_id_fkey FOREIGN KEY (linked_load_id) REFERENCES public.loads(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_qr_extractions
    ADD CONSTRAINT email_intake_qr_extractions_message_id_fkey FOREIGN KEY (message_id) REFERENCES public.email_messages(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_qr_extractions
    ADD CONSTRAINT email_intake_qr_extractions_thread_id_fkey FOREIGN KEY (thread_id) REFERENCES public.email_threads(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_review_events
    ADD CONSTRAINT email_intake_review_events_actor_tenant_user_id_fkey FOREIGN KEY (actor_tenant_user_id) REFERENCES public.tenant_users(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_review_events
    ADD CONSTRAINT email_intake_review_events_email_intake_review_id_fkey FOREIGN KEY (email_intake_review_id) REFERENCES public.email_intake_reviews(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_reviews
    ADD CONSTRAINT email_intake_reviews_claimed_by_tenant_user_id_fkey FOREIGN KEY (claimed_by_tenant_user_id) REFERENCES public.tenant_users(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_reviews
    ADD CONSTRAINT email_intake_reviews_email_thread_id_fkey FOREIGN KEY (email_thread_id) REFERENCES public.email_threads(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_message_attachments
    ADD CONSTRAINT email_message_attachments_message_id_fkey FOREIGN KEY (message_id) REFERENCES public.email_messages(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_messages
    ADD CONSTRAINT email_messages_thread_id_fkey FOREIGN KEY (thread_id) REFERENCES public.email_threads(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_threads
    ADD CONSTRAINT email_threads_linked_load_id_fkey FOREIGN KEY (linked_load_id) REFERENCES public.loads(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.application_access_tokens
    ADD CONSTRAINT fk_application_access_tokens_tenant_app_to_applications FOREIGN KEY (tenant_id, application_id) REFERENCES public.person_applications(tenant_id, id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.compensation_profiles
    ADD CONSTRAINT fk_compensation_profiles_tenant_payee FOREIGN KEY (tenant_id, payee_id) REFERENCES public.payees(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.customs_broker_contacts
    ADD CONSTRAINT fk_customs_broker_contacts_broker_tenant FOREIGN KEY (tenant_id, customs_broker_id) REFERENCES public.customs_brokers(tenant_id, id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.dispatch_trips
    ADD CONSTRAINT fk_dispatch_trips_load_tenant FOREIGN KEY (tenant_id, load_id) REFERENCES public.loads(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_intake_qr_extractions
    ADD CONSTRAINT fk_email_intake_qr_extractions_workspace_draft_tenant FOREIGN KEY (tenant_id, workspace_draft_id) REFERENCES public.load_workspace_drafts(tenant_id, id) ON DELETE SET NULL (workspace_draft_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.email_threads
    ADD CONSTRAINT fk_email_threads_workspace_draft_tenant FOREIGN KEY (tenant_id, workspace_draft_id) REFERENCES public.load_workspace_drafts(tenant_id, id) ON DELETE SET NULL (workspace_draft_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.equipment_current_attachments
    ADD CONSTRAINT fk_equipment_attachments_person_tenant FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.equipment_current_attachments
    ADD CONSTRAINT fk_equipment_attachments_trailer_tenant FOREIGN KEY (tenant_id, trailer_id) REFERENCES public.trailers(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.equipment_current_attachments
    ADD CONSTRAINT fk_equipment_attachments_truck_tenant FOREIGN KEY (tenant_id, truck_id) REFERENCES public.trucks(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.driver_equipment_defaults
    ADD CONSTRAINT fk_equipment_defaults_person_tenant FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.driver_equipment_defaults
    ADD CONSTRAINT fk_equipment_defaults_truck_tenant FOREIGN KEY (tenant_id, default_truck_id) REFERENCES public.trucks(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plans
    ADD CONSTRAINT fk_fmp_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plan_loads
    ADD CONSTRAINT fk_fmpl_load_tenant FOREIGN KEY (tenant_id, load_id) REFERENCES public.loads(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plan_loads
    ADD CONSTRAINT fk_fmpl_plan_tenant FOREIGN KEY (tenant_id, plan_id) REFERENCES public.future_movement_plans(tenant_id, id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_card_account_assignments
    ADD CONSTRAINT fk_fuel_card_assignments_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_extraction_corrections
    ADD CONSTRAINT fk_fuel_extraction_corrections_batch_tenant FOREIGN KEY (tenant_id, batch_id) REFERENCES public.fuel_source_batches(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_provider_category_mapping
    ADD CONSTRAINT fk_fuel_provider_category_mapping_category FOREIGN KEY (canonical_category_code) REFERENCES public.fuel_charge_category(code) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_source_batches
    ADD CONSTRAINT fk_fuel_source_batches_provider_connection_tenant FOREIGN KEY (tenant_id, provider_connection_id) REFERENCES public.fuel_provider_connections(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_source_controls
    ADD CONSTRAINT fk_fuel_source_controls_batch_tenant FOREIGN KEY (tenant_id, batch_id) REFERENCES public.fuel_source_batches(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transactions
    ADD CONSTRAINT fk_fuel_transactions_batch_tenant FOREIGN KEY (tenant_id, batch_id) REFERENCES public.fuel_source_batches(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transactions
    ADD CONSTRAINT fk_fuel_transactions_classification_mapping FOREIGN KEY (classification_mapping_id) REFERENCES public.fuel_provider_category_mapping(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transactions
    ADD CONSTRAINT fk_fuel_transactions_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transaction_classification_event
    ADD CONSTRAINT fk_fuel_txn_classification_event_mapping FOREIGN KEY (mapping_id) REFERENCES public.fuel_provider_category_mapping(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transaction_classification_event
    ADD CONSTRAINT fk_fuel_txn_classification_event_txn FOREIGN KEY (tenant_id, fuel_transaction_id) REFERENCES public.fuel_transactions(tenant_id, id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.fuel_transaction_financial_event
    ADD CONSTRAINT fk_fuel_txn_financial_event_txn FOREIGN KEY (tenant_id, fuel_transaction_id) REFERENCES public.fuel_transactions(tenant_id, id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_dispatch_instructions
    ADD CONSTRAINT fk_ldi_load_tenant FOREIGN KEY (tenant_id, load_id) REFERENCES public.loads(tenant_id, id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_commercial_evidence
    ADD CONSTRAINT fk_load_commercial_evidence_load_tenant FOREIGN KEY (tenant_id, load_id) REFERENCES public.loads(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_commercial_evidence
    ADD CONSTRAINT fk_load_commercial_evidence_workspace_draft_tenant FOREIGN KEY (tenant_id, workspace_draft_id) REFERENCES public.load_workspace_drafts(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_custody_events
    ADD CONSTRAINT fk_load_custody_events_corrects_event FOREIGN KEY (corrects_event_id) REFERENCES public.load_custody_events(id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_custody_events
    ADD CONSTRAINT fk_load_custody_events_load_tenant FOREIGN KEY (tenant_id, load_id) REFERENCES public.loads(tenant_id, id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_custody_events
    ADD CONSTRAINT fk_load_custody_events_terminal_id FOREIGN KEY (terminal_id) REFERENCES public.terminals(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_custody_events
    ADD CONSTRAINT fk_load_custody_events_trailer_id FOREIGN KEY (trailer_id) REFERENCES public.trailers(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_custody_events
    ADD CONSTRAINT fk_load_custody_events_trip_id FOREIGN KEY (trip_id) REFERENCES public.trips(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_customs_snapshots
    ADD CONSTRAINT fk_load_customs_snapshots_load_tenant FOREIGN KEY (tenant_id, load_id) REFERENCES public.loads(tenant_id, id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_pod_evidence
    ADD CONSTRAINT fk_load_pod_evidence_load_tenant FOREIGN KEY (tenant_id, load_id) REFERENCES public.loads(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_workspace_drafts
    ADD CONSTRAINT fk_load_workspace_drafts_email_thread_tenant FOREIGN KEY (tenant_id, email_thread_id) REFERENCES public.email_threads(tenant_id, id) ON DELETE SET NULL (email_thread_id);
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_workspace_drafts
    ADD CONSTRAINT fk_load_workspace_drafts_promoted_load_tenant FOREIGN KEY (tenant_id, promoted_load_id) REFERENCES public.loads(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT fk_loads_active_dispatch_trip FOREIGN KEY (active_dispatch_trip_id) REFERENCES public.dispatch_trips(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT fk_loads_active_trip FOREIGN KEY (active_trip_id) REFERENCES public.trips(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT fk_loads_broker_contact_id_broker_contacts FOREIGN KEY (broker_contact_id) REFERENCES public.broker_contacts(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT fk_loads_custody_terminal_id FOREIGN KEY (custody_terminal_id) REFERENCES public.terminals(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT fk_loads_custody_trailer_id FOREIGN KEY (custody_trailer_id) REFERENCES public.trailers(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT fk_loads_custody_trip_id FOREIGN KEY (custody_trip_id) REFERENCES public.trips(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT fk_loads_customs_broker_tenant FOREIGN KEY (tenant_id, customs_broker_id) REFERENCES public.customs_brokers(tenant_id, id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT fk_loads_is_duplicate_of_load_id FOREIGN KEY (is_duplicate_of_load_id) REFERENCES public.loads(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT fk_loads_last_custody_event_id FOREIGN KEY (last_custody_event_id) REFERENCES public.load_custody_events(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT fk_loads_promotion_origin_workspace_draft_tenant FOREIGN KEY (tenant_id, promotion_origin_workspace_draft_id) REFERENCES public.load_workspace_drafts(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT fk_loads_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT fk_loads_trailer_id_trailers FOREIGN KEY (trailer_id) REFERENCES public.trailers(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT fk_loads_truck_id_trucks FOREIGN KEY (truck_id) REFERENCES public.trucks(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.pay_entries
    ADD CONSTRAINT fk_pay_entries_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.pay_profiles
    ADD CONSTRAINT fk_pay_profiles_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.payees
    ADD CONSTRAINT fk_payees_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_document_files
    ADD CONSTRAINT fk_people_document_files_people_document_id FOREIGN KEY (people_document_id) REFERENCES public.people_documents(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_document_upload_tokens
    ADD CONSTRAINT fk_people_document_upload_tokens_person FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_documents
    ADD CONSTRAINT fk_people_documents_source_application FOREIGN KEY (source_application_id) REFERENCES public.person_applications(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_documents
    ADD CONSTRAINT fk_people_documents_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.people_hire_packets
    ADD CONSTRAINT fk_people_hire_packets_person FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_applications
    ADD CONSTRAINT fk_person_applications_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_credentials
    ADD CONSTRAINT fk_person_credentials_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_phones
    ADD CONSTRAINT fk_person_phones_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_roles
    ADD CONSTRAINT fk_person_roles_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.person_work_details
    ADD CONSTRAINT fk_person_work_details_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_users
    ADD CONSTRAINT fk_tenant_users_person_id FOREIGN KEY (person_id) REFERENCES public.people(id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_file_source_rows
    ADD CONSTRAINT fk_toll_file_source_rows_batch_tenant FOREIGN KEY (tenant_id, batch_id) REFERENCES public.toll_source_batches(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_review_field_corrections
    ADD CONSTRAINT fk_toll_pdf_review_field_corrections_row_tenant FOREIGN KEY (tenant_id, review_row_id) REFERENCES public.toll_pdf_review_rows(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_review_rows
    ADD CONSTRAINT fk_toll_pdf_review_rows_batch_tenant FOREIGN KEY (tenant_id, batch_id) REFERENCES public.toll_source_batches(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_pdf_statement_review
    ADD CONSTRAINT fk_toll_pdf_statement_review_batch_tenant FOREIGN KEY (tenant_id, batch_id) REFERENCES public.toll_source_batches(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_transactions
    ADD CONSTRAINT fk_toll_transactions_batch_tenant FOREIGN KEY (tenant_id, batch_id) REFERENCES public.toll_source_batches(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_transactions
    ADD CONSTRAINT fk_toll_transactions_manual_stage_tenant FOREIGN KEY (tenant_id, manual_stage_id) REFERENCES public.toll_manual_entry_stages(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_transactions
    ADD CONSTRAINT fk_toll_transactions_pdf_review_row_tenant FOREIGN KEY (tenant_id, pdf_review_row_id) REFERENCES public.toll_pdf_review_rows(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.toll_transactions
    ADD CONSTRAINT fk_toll_transactions_truck_tenant FOREIGN KEY (tenant_id, truck_id) REFERENCES public.trucks(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trailer_unit_number_history
    ADD CONSTRAINT fk_trailer_unit_number_history_trailer_tenant FOREIGN KEY (tenant_id, trailer_id) REFERENCES public.trailers(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trailers
    ADD CONSTRAINT fk_trailers_owner_person_to_people FOREIGN KEY (tenant_id, owner_person_id) REFERENCES public.people(tenant_id, id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trailers
    ADD CONSTRAINT fk_trailers_placement_terminal_id FOREIGN KEY (placement_terminal_id) REFERENCES public.terminals(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trip_loads
    ADD CONSTRAINT fk_trip_loads_load_tenant FOREIGN KEY (tenant_id, load_id) REFERENCES public.loads(tenant_id, id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trip_loads
    ADD CONSTRAINT fk_trip_loads_trip_id FOREIGN KEY (trip_id) REFERENCES public.trips(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trips
    ADD CONSTRAINT fk_trips_legacy_dispatch_trip FOREIGN KEY (legacy_dispatch_trip_id) REFERENCES public.dispatch_trips(id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trips
    ADD CONSTRAINT fk_trips_tenant_person_to_people FOREIGN KEY (tenant_id, person_id) REFERENCES public.people(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trips
    ADD CONSTRAINT fk_trips_trailer_id FOREIGN KEY (trailer_id) REFERENCES public.trailers(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trips
    ADD CONSTRAINT fk_trips_truck_id FOREIGN KEY (truck_id) REFERENCES public.trucks(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.truck_ownership_history
    ADD CONSTRAINT fk_truck_ownership_history_truck_tenant FOREIGN KEY (tenant_id, truck_id) REFERENCES public.trucks(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.truck_unit_number_history
    ADD CONSTRAINT fk_truck_unit_number_history_truck_tenant FOREIGN KEY (tenant_id, truck_id) REFERENCES public.trucks(tenant_id, id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.trucks
    ADD CONSTRAINT fk_trucks_owner_person_to_people FOREIGN KEY (tenant_id, owner_person_id) REFERENCES public.people(tenant_id, id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plan_loads
    ADD CONSTRAINT future_movement_plan_loads_inbound_trip_id_fkey FOREIGN KEY (inbound_trip_id) REFERENCES public.trips(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plan_loads
    ADD CONSTRAINT future_movement_plan_loads_plan_id_fkey FOREIGN KEY (plan_id) REFERENCES public.future_movement_plans(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plans
    ADD CONSTRAINT future_movement_plans_converted_trip_id_fkey FOREIGN KEY (converted_trip_id) REFERENCES public.trips(id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plans
    ADD CONSTRAINT future_movement_plans_pickup_terminal_id_fkey FOREIGN KEY (pickup_terminal_id) REFERENCES public.terminals(id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plans
    ADD CONSTRAINT future_movement_plans_trailer_id_fkey FOREIGN KEY (trailer_id) REFERENCES public.trailers(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.future_movement_plans
    ADD CONSTRAINT future_movement_plans_truck_id_fkey FOREIGN KEY (truck_id) REFERENCES public.trucks(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_dispatch_instructions
    ADD CONSTRAINT load_dispatch_instructions_inbound_trip_id_fkey FOREIGN KEY (inbound_trip_id) REFERENCES public.trips(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_dispatch_instructions
    ADD CONSTRAINT load_dispatch_instructions_terminal_id_fkey FOREIGN KEY (terminal_id) REFERENCES public.terminals(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_notes
    ADD CONSTRAINT load_notes_load_id_fkey FOREIGN KEY (load_id) REFERENCES public.loads(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_stop_actions
    ADD CONSTRAINT load_stop_actions_load_stop_id_fkey FOREIGN KEY (load_stop_id) REFERENCES public.load_stops(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.load_stops
    ADD CONSTRAINT load_stops_load_id_fkey FOREIGN KEY (load_id) REFERENCES public.loads(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.loads
    ADD CONSTRAINT loads_broker_id_fkey FOREIGN KEY (broker_id) REFERENCES public.brokers(id) ON DELETE RESTRICT;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.pay_entries
    ADD CONSTRAINT pay_entries_pay_period_id_fkey FOREIGN KEY (pay_period_id) REFERENCES public.pay_periods(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.pay_entries
    ADD CONSTRAINT pay_entries_pay_profile_id_fkey FOREIGN KEY (pay_profile_id) REFERENCES public.pay_profiles(id) ON DELETE SET NULL;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.rbac_member_policies
    ADD CONSTRAINT rbac_member_policies_policy_id_fkey FOREIGN KEY (policy_id) REFERENCES public.rbac_policies(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.rbac_policy_cells
    ADD CONSTRAINT rbac_policy_cells_policy_id_fkey FOREIGN KEY (policy_id) REFERENCES public.rbac_policies(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
ALTER TABLE ONLY public.tenant_user_invites
    ADD CONSTRAINT tenant_user_invites_tenant_user_id_fkey FOREIGN KEY (tenant_user_id) REFERENCES public.tenant_users(id) ON DELETE CASCADE;
"""
    )
    op.execute(
        r"""
INSERT INTO public.fuel_charge_category (id, code, display_name, description, active, created_at, updated_at) VALUES (1, 'FUEL', 'Fuel', 'Fuel purchases (e.g. diesel/gas)', true, '2026-11-21 04:48:16.39042+00', '2026-11-21 04:48:16.39042+00');
"""
    )
    op.execute(
        r"""
INSERT INTO public.fuel_charge_category (id, code, display_name, description, active, created_at, updated_at) VALUES (2, 'DEF', 'DEF', 'Diesel exhaust fluid', true, '2026-11-21 04:48:16.39042+00', '2026-11-21 04:48:16.39042+00');
"""
    )
    op.execute(
        r"""
INSERT INTO public.fuel_charge_category (id, code, display_name, description, active, created_at, updated_at) VALUES (3, 'SCALE', 'Scale', 'Scale/weigh charges', true, '2026-11-21 04:48:16.39042+00', '2026-11-21 04:48:16.39042+00');
"""
    )
    op.execute(
        r"""
INSERT INTO public.fuel_charge_category (id, code, display_name, description, active, created_at, updated_at) VALUES (4, 'LUMPER', 'Lumper', 'Lumper / unloading labor', true, '2026-11-21 04:48:16.39042+00', '2026-11-21 04:48:16.39042+00');
"""
    )
    op.execute(
        r"""
INSERT INTO public.fuel_charge_category (id, code, display_name, description, active, created_at, updated_at) VALUES (5, 'TOLL', 'Toll', 'Toll charges', true, '2026-11-21 04:48:16.39042+00', '2026-11-21 04:48:16.39042+00');
"""
    )
    op.execute(
        r"""
INSERT INTO public.fuel_charge_category (id, code, display_name, description, active, created_at, updated_at) VALUES (6, 'CASH_ADVANCE', 'Cash advance', 'Cash advance', true, '2026-11-21 04:48:16.39042+00', '2026-11-21 04:48:16.39042+00');
"""
    )
    op.execute(
        r"""
INSERT INTO public.fuel_charge_category (id, code, display_name, description, active, created_at, updated_at) VALUES (7, 'PARKING', 'Parking', 'Parking', true, '2026-11-21 04:48:16.39042+00', '2026-11-21 04:48:16.39042+00');
"""
    )
    op.execute(
        r"""
INSERT INTO public.fuel_charge_category (id, code, display_name, description, active, created_at, updated_at) VALUES (8, 'REPAIR_OR_SERVICE', 'Repair or service', 'Repair or service', true, '2026-11-21 04:48:16.39042+00', '2026-11-21 04:48:16.39042+00');
"""
    )
    op.execute(
        r"""
INSERT INTO public.fuel_charge_category (id, code, display_name, description, active, created_at, updated_at) VALUES (9, 'PRODUCT_PURCHASE', 'Product purchase', 'Other product purchase', true, '2026-11-21 04:48:16.39042+00', '2026-11-21 04:48:16.39042+00');
"""
    )
    op.execute(
        r"""
INSERT INTO public.fuel_charge_category (id, code, display_name, description, active, created_at, updated_at) VALUES (12, 'OTHER', 'Other', 'Other charge', true, '2026-11-21 04:48:16.39042+00', '2026-11-21 04:48:16.39042+00');
"""
    )
    op.execute(
        r"""
INSERT INTO public.fuel_charge_category (id, code, display_name, description, active, created_at, updated_at) VALUES (13, 'UNMAPPED', 'Unmapped', 'Not yet classified', true, '2026-11-21 04:48:16.39042+00', '2026-11-21 04:48:16.39042+00');
"""
    )
    op.execute(
        r"""
INSERT INTO public.fuel_charge_category (id, code, display_name, description, active, created_at, updated_at) VALUES (10, 'ALLOWANCE', 'Allowance', 'Allowance', false, '2026-11-21 04:48:16.39042+00', '2026-11-21 04:48:16.39042+00');
"""
    )
    op.execute(
        r"""
INSERT INTO public.fuel_charge_category (id, code, display_name, description, active, created_at, updated_at) VALUES (11, 'LOAD_PAY', 'Load pay', 'Load pay', false, '2026-11-21 04:48:16.39042+00', '2026-11-21 04:48:16.39042+00');
"""
    )
    op.execute(
        r"""
SELECT pg_catalog.setval('public.fuel_charge_category_id_seq', 13, true);
"""
    )


def downgrade() -> None:
    raise NotImplementedError("tenant_baseline is the root of the Tenant line and is not reversible; restore from a backup instead.")
