--
-- PostgreSQL database dump
--

-- Dumped from database version 15.7
-- Dumped by pg_dump version 15.7

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: calc_method; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.calc_method AS ENUM (
    'ACTUAL',
    'FLAT',
    'PERCENT_OF_GROSS',
    'PERCENT_OF_NET_AFTER_DISPATCH'
);


--
-- Name: escrow_entry_type; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.escrow_entry_type AS ENUM (
    'HOLD',
    'RELEASE',
    'ADJUSTMENT'
);


--
-- Name: escrow_rule_type; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.escrow_rule_type AS ENUM (
    'HOLD_WEEKS',
    'HOLD_FIXED_PER_PERIOD',
    'HOLD_UNTIL_TARGET'
);


--
-- Name: frequency; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.frequency AS ENUM (
    'ONE_TIME',
    'WEEKLY',
    'BIWEEKLY',
    'MONTHLY',
    'QUARTERLY',
    'YEARLY'
);


--
-- Name: gross_calc_type; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.gross_calc_type AS ENUM (
    'CPM',
    'PERCENT_REVENUE',
    'FLAT_PER_LOAD',
    'HOURLY',
    'SALARY',
    'HYBRID'
);


--
-- Name: mile_source; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.mile_source AS ENUM (
    'ADDRESS_TO_ADDRESS',
    'ZIP_TO_ZIP',
    'CITY_TO_CITY',
    'MANUAL'
);


--
-- Name: override_type; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.override_type AS ENUM (
    'CHANGE_AMOUNT',
    'ADD_ITEM',
    'REMOVE_ITEM'
);


--
-- Name: pay_document_type; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.pay_document_type AS ENUM (
    'PAYSTUB',
    'SETTLEMENT_STATEMENT',
    'CONTRACTOR_PAY_STATEMENT',
    'CARRIER_PAYOUT_STATEMENT'
);


--
-- Name: pay_mile_mode; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.pay_mile_mode AS ENUM (
    'ALL_MILES',
    'LOADED_ONLY',
    'LOADED_AND_EMPTY_DIFFERENT_RATES'
);


--
-- Name: pay_run_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.pay_run_status AS ENUM (
    'DRAFT',
    'GENERATED',
    'FINALIZED',
    'VOIDED'
);


--
-- Name: payee_type; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.payee_type AS ENUM (
    'DRIVER',
    'CARRIER'
);


--
-- Name: payout_payment_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.payout_payment_status AS ENUM (
    'PENDING',
    'SENT',
    'CONFIRMED',
    'FAILED',
    'VOIDED'
);


--
-- Name: payout_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.payout_status AS ENUM (
    'UNPAID',
    'PARTIAL',
    'PAID'
);


--
-- Name: responsibility; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.responsibility AS ENUM (
    'COMPANY',
    'WORKER'
);


--
-- Name: settlement_frequency; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.settlement_frequency AS ENUM (
    'WEEKLY',
    'BIWEEKLY',
    'SEMI_MONTHLY',
    'MONTHLY'
);


--
-- Name: source_type; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.source_type AS ENUM (
    'EARNING',
    'DEDUCTION',
    'FEE',
    'ESCROW',
    'ADJUSTMENT',
    'TAX'
);


--
-- Name: worker_type; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.worker_type AS ENUM (
    'EMPLOYEE_DRIVER',
    'CONTRACTOR_COMPANY_DRIVER',
    'OWNER_OPERATOR_LEASED_ON',
    'THIRD_PARTY_CARRIER'
);


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alembic_version (
    version_num character varying(255) NOT NULL
);


--
-- Name: global_booking_broker_aliases; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.global_booking_broker_aliases (
    id integer NOT NULL,
    global_broker_id integer NOT NULL,
    alias character varying(255) NOT NULL,
    is_active boolean DEFAULT true NOT NULL
);


--
-- Name: global_booking_broker_aliases_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.global_booking_broker_aliases_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: global_booking_broker_aliases_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.global_booking_broker_aliases_id_seq OWNED BY public.global_booking_broker_aliases.id;


--
-- Name: global_booking_broker_audit_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.global_booking_broker_audit_events (
    id integer NOT NULL,
    global_broker_id integer NOT NULL,
    action character varying(64) NOT NULL,
    detail text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: global_booking_broker_audit_events_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.global_booking_broker_audit_events_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: global_booking_broker_audit_events_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.global_booking_broker_audit_events_id_seq OWNED BY public.global_booking_broker_audit_events.id;


--
-- Name: global_booking_broker_domains; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.global_booking_broker_domains (
    id integer NOT NULL,
    global_broker_id integer NOT NULL,
    domain character varying(255) NOT NULL,
    is_active boolean DEFAULT true NOT NULL
);


--
-- Name: global_booking_broker_domains_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.global_booking_broker_domains_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: global_booking_broker_domains_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.global_booking_broker_domains_id_seq OWNED BY public.global_booking_broker_domains.id;


--
-- Name: global_booking_broker_duplicate_candidates; Type: TABLE; Schema: public; Owner: -
--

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


--
-- Name: global_booking_broker_duplicate_candidates_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.global_booking_broker_duplicate_candidates_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: global_booking_broker_duplicate_candidates_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.global_booking_broker_duplicate_candidates_id_seq OWNED BY public.global_booking_broker_duplicate_candidates.id;


--
-- Name: global_booking_broker_known_senders; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.global_booking_broker_known_senders (
    id integer NOT NULL,
    global_broker_id integer NOT NULL,
    email_normalized character varying(320) NOT NULL,
    is_active boolean DEFAULT true NOT NULL
);


--
-- Name: global_booking_broker_known_senders_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.global_booking_broker_known_senders_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: global_booking_broker_known_senders_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.global_booking_broker_known_senders_id_seq OWNED BY public.global_booking_broker_known_senders.id;


--
-- Name: global_booking_broker_merge_previews; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.global_booking_broker_merge_previews (
    id integer NOT NULL,
    source_global_broker_id integer NOT NULL,
    survivor_global_broker_id integer NOT NULL,
    duplicate_candidate_id integer,
    preview_hash character varying(64) NOT NULL,
    preview_payload text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: global_booking_broker_merge_previews_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.global_booking_broker_merge_previews_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: global_booking_broker_merge_previews_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.global_booking_broker_merge_previews_id_seq OWNED BY public.global_booking_broker_merge_previews.id;


--
-- Name: global_booking_brokers; Type: TABLE; Schema: public; Owner: -
--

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


--
-- Name: global_booking_brokers_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.global_booking_brokers_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: global_booking_brokers_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.global_booking_brokers_id_seq OWNED BY public.global_booking_brokers.id;


--
-- Name: onboarding_token_lookup; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.onboarding_token_lookup (
    id integer NOT NULL,
    token character varying(64) NOT NULL,
    tenant_id bigint NOT NULL,
    application_id bigint NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: onboarding_token_lookup_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.onboarding_token_lookup_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: onboarding_token_lookup_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.onboarding_token_lookup_id_seq OWNED BY public.onboarding_token_lookup.id;


--
-- Name: plan_features; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.plan_features (
    id integer NOT NULL,
    plan_id integer NOT NULL,
    text character varying(255) NOT NULL,
    sort_order integer DEFAULT 0 NOT NULL
);


--
-- Name: plan_features_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.plan_features_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: plan_features_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.plan_features_id_seq OWNED BY public.plan_features.id;


--
-- Name: plans; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.plans (
    id integer NOT NULL,
    slug character varying(150) NOT NULL,
    name character varying(200) NOT NULL,
    tagline character varying(255),
    description text,
    monthly_price double precision,
    annual_price double precision,
    currency character varying(10),
    is_contact_sales boolean DEFAULT false NOT NULL,
    trial_enabled boolean DEFAULT false NOT NULL,
    trial_days integer,
    is_published boolean DEFAULT false NOT NULL,
    is_public boolean DEFAULT true NOT NULL,
    is_featured boolean DEFAULT false NOT NULL,
    display_order integer DEFAULT 0 NOT NULL,
    is_archived boolean DEFAULT false NOT NULL,
    max_drivers integer,
    max_trucks integer,
    max_trailers integer,
    storage_limit_gb integer,
    integrations_enabled boolean,
    audit_retention_days integer,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: plans_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.plans_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: plans_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.plans_id_seq OWNED BY public.plans.id;


--
-- Name: platform_admins; Type: TABLE; Schema: public; Owner: -
--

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


--
-- Name: platform_admins_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_admins_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_admins_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_admins_id_seq OWNED BY public.platform_admins.id;


--
-- Name: platform_audit_log; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.platform_audit_log (
    id integer NOT NULL,
    actor_user_id integer,
    tenant_id integer,
    action character varying(120) NOT NULL,
    target_type character varying(120) NOT NULL,
    target_id character varying(120),
    metadata jsonb,
    ip character varying(45),
    user_agent text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: platform_audit_log_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_audit_log_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_audit_log_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_audit_log_id_seq OWNED BY public.platform_audit_log.id;


--
-- Name: platform_company_profiles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.platform_company_profiles (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    legal_name character varying(255) NOT NULL,
    address_street character varying(255) NOT NULL,
    address_city character varying(100) NOT NULL,
    address_region character varying(100) NOT NULL,
    address_postal character varying(20) NOT NULL,
    address_country character varying(2) NOT NULL,
    usdot_number character varying(50),
    mc_number character varying(50),
    cvor_number character varying(50),
    operator_license character varying(100),
    setup_completed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    hst_number character varying(50),
    w9_storage_key character varying(255),
    w9_original_filename character varying(255),
    company_phone character varying(50),
    company_email character varying(255)
);


--
-- Name: platform_company_profiles_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_company_profiles_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_company_profiles_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_company_profiles_id_seq OWNED BY public.platform_company_profiles.id;


--
-- Name: platform_extraction_sanitized_patterns; Type: TABLE; Schema: public; Owner: -
--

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


--
-- Name: platform_extraction_sanitized_patterns_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_extraction_sanitized_patterns_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_extraction_sanitized_patterns_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_extraction_sanitized_patterns_id_seq OWNED BY public.platform_extraction_sanitized_patterns.id;


--
-- Name: platform_forbidden_tables; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.platform_forbidden_tables AS
 SELECT pg_tables.tablename
   FROM pg_tables
  WHERE ((pg_tables.schemaname = 'public'::name) AND (pg_tables.tablename !~~ 'platform_%'::text) AND (pg_tables.tablename <> ALL (ARRAY['alembic_version'::name, 'reserved_slugs'::name, 'plans'::name, 'plan_features'::name])));


--
-- Name: platform_gmail_mailbox_index; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.platform_gmail_mailbox_index (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    gmail_address_norm character varying(255) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: platform_gmail_mailbox_index_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_gmail_mailbox_index_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_gmail_mailbox_index_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_gmail_mailbox_index_id_seq OWNED BY public.platform_gmail_mailbox_index.id;


--
-- Name: platform_login_failure_events; Type: TABLE; Schema: public; Owner: -
--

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


--
-- Name: platform_login_failure_events_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_login_failure_events_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_login_failure_events_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_login_failure_events_id_seq OWNED BY public.platform_login_failure_events.id;


--
-- Name: platform_login_otp_challenges; Type: TABLE; Schema: public; Owner: -
--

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


--
-- Name: platform_login_password_fail_streaks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.platform_login_password_fail_streaks (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    email_fingerprint character varying(32) NOT NULL,
    streak_count integer DEFAULT 0 NOT NULL,
    window_started_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


--
-- Name: platform_login_password_fail_streaks_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_login_password_fail_streaks_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_login_password_fail_streaks_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_login_password_fail_streaks_id_seq OWNED BY public.platform_login_password_fail_streaks.id;


--
-- Name: platform_login_unlock_step_up_pending; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.platform_login_unlock_step_up_pending (
    id bigint NOT NULL,
    tenant_id bigint NOT NULL,
    email_fingerprint character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: platform_login_unlock_step_up_pending_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_login_unlock_step_up_pending_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_login_unlock_step_up_pending_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_login_unlock_step_up_pending_id_seq OWNED BY public.platform_login_unlock_step_up_pending.id;


--
-- Name: platform_onboarding_payloads; Type: TABLE; Schema: public; Owner: -
--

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


--
-- Name: platform_onboarding_payloads_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_onboarding_payloads_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_onboarding_payloads_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_onboarding_payloads_id_seq OWNED BY public.platform_onboarding_payloads.id;


--
-- Name: platform_otp_tokens; Type: TABLE; Schema: public; Owner: -
--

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
    failed_attempts integer DEFAULT 0 NOT NULL,
    tenant_id bigint,
    login_challenge_id character varying(36)
);


--
-- Name: platform_otp_tokens_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_otp_tokens_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_otp_tokens_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_otp_tokens_id_seq OWNED BY public.platform_otp_tokens.id;


--
-- Name: platform_owner_profiles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.platform_owner_profiles (
    id character varying(36) NOT NULL,
    first_name character varying(100) NOT NULL,
    last_name character varying(100) NOT NULL,
    email character varying(254) NOT NULL,
    email_normalized character varying(254) NOT NULL,
    phone character varying(32) NOT NULL,
    email_verified_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: platform_security_events; Type: TABLE; Schema: public; Owner: -
--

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


--
-- Name: platform_security_events_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_security_events_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_security_events_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_security_events_id_seq OWNED BY public.platform_security_events.id;


--
-- Name: platform_subscriptions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.platform_subscriptions (
    id integer NOT NULL,
    tenant_id bigint NOT NULL,
    plan character varying(50) DEFAULT 'TRIAL'::character varying NOT NULL,
    status character varying(50) DEFAULT 'TRIAL_ACTIVE'::character varying NOT NULL,
    trial_ends_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: platform_subscriptions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_subscriptions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_subscriptions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_subscriptions_id_seq OWNED BY public.platform_subscriptions.id;


--
-- Name: platform_tenant_members; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.platform_tenant_members (
    id integer NOT NULL,
    tenant_id integer NOT NULL,
    platform_user_id character varying(36) NOT NULL,
    role character varying(50) DEFAULT 'TENANT_OWNER'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: platform_tenant_members_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_tenant_members_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_tenant_members_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_tenant_members_id_seq OWNED BY public.platform_tenant_members.id;


--
-- Name: platform_tenant_user_map; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.platform_tenant_user_map (
    id integer NOT NULL,
    platform_user_id character varying(36) NOT NULL,
    tenant_id bigint NOT NULL,
    tenant_user_id bigint NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    identity_link_type character varying(32) DEFAULT 'LEGACY_COMPAT'::character varying NOT NULL
);


--
-- Name: platform_tenant_user_map_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_tenant_user_map_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_tenant_user_map_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_tenant_user_map_id_seq OWNED BY public.platform_tenant_user_map.id;


--
-- Name: platform_tenants; Type: TABLE; Schema: public; Owner: -
--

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
    signup_attempt_id character varying(36),
    provision_started_at timestamp with time zone,
    provision_error text,
    created_from_claim_id uuid,
    tenant_auth_mode character varying(20) DEFAULT 'platform'::character varying NOT NULL,
    broker_auto_create_from_global boolean DEFAULT true NOT NULL,
    person_setup_ui_mode character varying(20) DEFAULT 'combined'::character varying NOT NULL,
    doc_request_link_expiry_days integer DEFAULT 21 NOT NULL,
    owner_profile_id character varying(36),
    CONSTRAINT chk_platform_tenants_base_currency_len CHECK ((char_length(base_currency) = 3))
);


--
-- Name: platform_tenants_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platform_tenants_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platform_tenants_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platform_tenants_id_seq OWNED BY public.platform_tenants.id;


--
-- Name: platform_users; Type: TABLE; Schema: public; Owner: -
--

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


--
-- Name: platform_workspace_claims; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.platform_workspace_claims (
    id uuid NOT NULL,
    slug text NOT NULL,
    email text NOT NULL,
    state text DEFAULT 'ERROR'::text NOT NULL,
    step text DEFAULT 'LEGACY'::text NOT NULL,
    expires_at timestamp with time zone DEFAULT (now() + '1 day'::interval) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    first_name character varying(100),
    last_name character varying(100),
    company_name character varying(150),
    country_code character varying(2),
    phone character varying(50),
    plan character varying(50),
    otp_last_sent_at timestamp with time zone,
    otp_send_count integer DEFAULT 0 NOT NULL,
    last_slug_change_at timestamp with time zone,
    last_retry_provision_at timestamp with time zone,
    idempotency_key_last character varying(100),
    last_error text
);


--
-- Name: platform_workspace_intake_requests; Type: TABLE; Schema: public; Owner: -
--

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


--
-- Name: reserved_slugs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.reserved_slugs (
    id integer NOT NULL,
    slug character varying(63) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: reserved_slugs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.reserved_slugs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: reserved_slugs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.reserved_slugs_id_seq OWNED BY public.reserved_slugs.id;


--
-- Name: signup_attempts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.signup_attempts (
    id character varying(36) NOT NULL,
    email character varying(255) NOT NULL,
    first_name character varying(100),
    last_name character varying(100),
    company_name character varying(150),
    slug_requested character varying(63) NOT NULL,
    country_code character varying(2),
    phone character varying(50),
    plan character varying(50),
    state character varying(30) DEFAULT 'DRAFT'::character varying NOT NULL,
    otp_last_sent_at timestamp with time zone,
    otp_send_count integer DEFAULT 0 NOT NULL,
    idempotency_key_last character varying(100),
    expires_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    last_slug_change_at timestamp with time zone,
    last_retry_provision_at timestamp with time zone
);


--
-- Name: signup_otp_tokens; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.signup_otp_tokens (
    id integer NOT NULL,
    attempt_id character varying(36),
    email character varying(255) NOT NULL,
    code_hash character varying(128) NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    used_at timestamp with time zone,
    send_count integer DEFAULT 1 NOT NULL,
    last_sent_at timestamp with time zone,
    locked_until timestamp with time zone,
    failed_attempts integer DEFAULT 0 NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    claim_id uuid
);


--
-- Name: signup_otp_tokens_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.signup_otp_tokens_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: signup_otp_tokens_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.signup_otp_tokens_id_seq OWNED BY public.signup_otp_tokens.id;


--
-- Name: slug_reservations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.slug_reservations (
    id integer NOT NULL,
    slug character varying(63) NOT NULL,
    attempt_id character varying(36),
    email character varying(255) NOT NULL,
    status character varying(20) DEFAULT 'RESERVED'::character varying NOT NULL,
    reserved_until timestamp with time zone NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    claim_id uuid
);


--
-- Name: slug_reservations_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.slug_reservations_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: slug_reservations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.slug_reservations_id_seq OWNED BY public.slug_reservations.id;


--
-- Name: tenant_integration_secrets; Type: TABLE; Schema: public; Owner: -
--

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


--
-- Name: tenant_integration_secrets_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.tenant_integration_secrets_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: tenant_integration_secrets_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.tenant_integration_secrets_id_seq OWNED BY public.tenant_integration_secrets.id;


--
-- Name: tenant_memberships; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.tenant_memberships (
    id bigint NOT NULL,
    user_id character varying(36) NOT NULL,
    tenant_id integer NOT NULL,
    status character varying(20) DEFAULT 'active'::character varying NOT NULL,
    joined_at timestamp with time zone DEFAULT now() NOT NULL,
    is_break_glass_owner boolean DEFAULT false NOT NULL
);


--
-- Name: tenant_memberships_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.tenant_memberships_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: tenant_memberships_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.tenant_memberships_id_seq OWNED BY public.tenant_memberships.id;


--
-- Name: user_invites; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_invites (
    id integer NOT NULL,
    token_hash character varying(64) NOT NULL,
    user_id character varying(36) NOT NULL,
    tenant_id bigint NOT NULL,
    inviter_user_id character varying(36),
    expires_at timestamp with time zone NOT NULL,
    consumed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: user_invites_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.user_invites_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: user_invites_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.user_invites_id_seq OWNED BY public.user_invites.id;


--
-- Name: global_booking_broker_aliases id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_aliases ALTER COLUMN id SET DEFAULT nextval('public.global_booking_broker_aliases_id_seq'::regclass);


--
-- Name: global_booking_broker_audit_events id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_audit_events ALTER COLUMN id SET DEFAULT nextval('public.global_booking_broker_audit_events_id_seq'::regclass);


--
-- Name: global_booking_broker_domains id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_domains ALTER COLUMN id SET DEFAULT nextval('public.global_booking_broker_domains_id_seq'::regclass);


--
-- Name: global_booking_broker_duplicate_candidates id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_duplicate_candidates ALTER COLUMN id SET DEFAULT nextval('public.global_booking_broker_duplicate_candidates_id_seq'::regclass);


--
-- Name: global_booking_broker_known_senders id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_known_senders ALTER COLUMN id SET DEFAULT nextval('public.global_booking_broker_known_senders_id_seq'::regclass);


--
-- Name: global_booking_broker_merge_previews id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_merge_previews ALTER COLUMN id SET DEFAULT nextval('public.global_booking_broker_merge_previews_id_seq'::regclass);


--
-- Name: global_booking_brokers id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_brokers ALTER COLUMN id SET DEFAULT nextval('public.global_booking_brokers_id_seq'::regclass);


--
-- Name: onboarding_token_lookup id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.onboarding_token_lookup ALTER COLUMN id SET DEFAULT nextval('public.onboarding_token_lookup_id_seq'::regclass);


--
-- Name: plan_features id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.plan_features ALTER COLUMN id SET DEFAULT nextval('public.plan_features_id_seq'::regclass);


--
-- Name: plans id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.plans ALTER COLUMN id SET DEFAULT nextval('public.plans_id_seq'::regclass);


--
-- Name: platform_admins id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_admins ALTER COLUMN id SET DEFAULT nextval('public.platform_admins_id_seq'::regclass);


--
-- Name: platform_audit_log id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_audit_log ALTER COLUMN id SET DEFAULT nextval('public.platform_audit_log_id_seq'::regclass);


--
-- Name: platform_company_profiles id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_company_profiles ALTER COLUMN id SET DEFAULT nextval('public.platform_company_profiles_id_seq'::regclass);


--
-- Name: platform_extraction_sanitized_patterns id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_extraction_sanitized_patterns ALTER COLUMN id SET DEFAULT nextval('public.platform_extraction_sanitized_patterns_id_seq'::regclass);


--
-- Name: platform_gmail_mailbox_index id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_gmail_mailbox_index ALTER COLUMN id SET DEFAULT nextval('public.platform_gmail_mailbox_index_id_seq'::regclass);


--
-- Name: platform_login_failure_events id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_login_failure_events ALTER COLUMN id SET DEFAULT nextval('public.platform_login_failure_events_id_seq'::regclass);


--
-- Name: platform_login_password_fail_streaks id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_login_password_fail_streaks ALTER COLUMN id SET DEFAULT nextval('public.platform_login_password_fail_streaks_id_seq'::regclass);


--
-- Name: platform_login_unlock_step_up_pending id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_login_unlock_step_up_pending ALTER COLUMN id SET DEFAULT nextval('public.platform_login_unlock_step_up_pending_id_seq'::regclass);


--
-- Name: platform_onboarding_payloads id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_onboarding_payloads ALTER COLUMN id SET DEFAULT nextval('public.platform_onboarding_payloads_id_seq'::regclass);


--
-- Name: platform_otp_tokens id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_otp_tokens ALTER COLUMN id SET DEFAULT nextval('public.platform_otp_tokens_id_seq'::regclass);


--
-- Name: platform_security_events id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_security_events ALTER COLUMN id SET DEFAULT nextval('public.platform_security_events_id_seq'::regclass);


--
-- Name: platform_subscriptions id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_subscriptions ALTER COLUMN id SET DEFAULT nextval('public.platform_subscriptions_id_seq'::regclass);


--
-- Name: platform_tenant_members id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenant_members ALTER COLUMN id SET DEFAULT nextval('public.platform_tenant_members_id_seq'::regclass);


--
-- Name: platform_tenant_user_map id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenant_user_map ALTER COLUMN id SET DEFAULT nextval('public.platform_tenant_user_map_id_seq'::regclass);


--
-- Name: platform_tenants id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenants ALTER COLUMN id SET DEFAULT nextval('public.platform_tenants_id_seq'::regclass);


--
-- Name: reserved_slugs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reserved_slugs ALTER COLUMN id SET DEFAULT nextval('public.reserved_slugs_id_seq'::regclass);


--
-- Name: signup_otp_tokens id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.signup_otp_tokens ALTER COLUMN id SET DEFAULT nextval('public.signup_otp_tokens_id_seq'::regclass);


--
-- Name: slug_reservations id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.slug_reservations ALTER COLUMN id SET DEFAULT nextval('public.slug_reservations_id_seq'::regclass);


--
-- Name: tenant_integration_secrets id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tenant_integration_secrets ALTER COLUMN id SET DEFAULT nextval('public.tenant_integration_secrets_id_seq'::regclass);


--
-- Name: tenant_memberships id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tenant_memberships ALTER COLUMN id SET DEFAULT nextval('public.tenant_memberships_id_seq'::regclass);


--
-- Name: user_invites id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_invites ALTER COLUMN id SET DEFAULT nextval('public.user_invites_id_seq'::regclass);


--
-- Data for Name: alembic_version; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.alembic_version (version_num) FROM stdin;
0046_platform_owner_profiles
\.


--
-- Data for Name: global_booking_broker_aliases; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.global_booking_broker_aliases (id, global_broker_id, alias, is_active) FROM stdin;
1	14	src alias 0a6c60b26c29	t
2	22	a13b5d70d63b0	t
3	27	src alias 8195ef853522	t
4	34	a5a92a320c2f4	t
\.


--
-- Data for Name: global_booking_broker_audit_events; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.global_booking_broker_audit_events (id, global_broker_id, action, detail, created_at) FROM stdin;
1	1	created	{"canonical_status": "pending", "name": "Pytest Promo Verify"}	2026-04-07 23:07:13.357259+00
2	1	canonical_status_changed	{"from": "pending", "to": "approved", "promotion_reason_code": "approve_reviewed_accepted", "promotion_reason_hint": "Reviewed and accepted"}	2026-04-07 23:07:13.957242+00
3	1	canonical_status_changed	{"from": "approved", "to": "pending", "promotion_reason_code": "reopen_operator", "promotion_reason_hint": "Reopened by operator"}	2026-04-07 23:07:14.116221+00
4	13	merge_exec_survivor	{"preview_id":4,"preview_hash":"7f99cf12d1f79acdcb900884555ec90803a3aae021b5095d2343f3668472f29e","duplicate_candidate_id":null,"source_global_broker_id":12,"child_stats":{"domains_rehomed":0,"domains_deactivated":0,"senders_rehomed":0,"senders_deactivated":0,"aliases_rehomed":0,"aliases_deactivated":0}}	2026-04-08 01:23:55.850278+00
5	12	merge_exec_source	{"preview_id":4,"preview_hash":"7f99cf12d1f79acdcb900884555ec90803a3aae021b5095d2343f3668472f29e","duplicate_candidate_id":null,"survivor_global_broker_id":13,"merged_at":"2026-04-08T01:23:55.873353+00:00"}	2026-04-08 01:23:55.850278+00
6	21	merge_exec_survivor	{"preview_id":8,"preview_hash":"eb470fe1034112bde4ae2855d597f8e53b3e6140daae9e12bea0583a2b9d2884","duplicate_candidate_id":null,"source_global_broker_id":20,"child_stats":{"domains_rehomed":0,"domains_deactivated":0,"senders_rehomed":0,"senders_deactivated":0,"aliases_rehomed":0,"aliases_deactivated":0}}	2026-04-08 01:24:38.774396+00
7	20	merge_exec_source	{"preview_id":8,"preview_hash":"eb470fe1034112bde4ae2855d597f8e53b3e6140daae9e12bea0583a2b9d2884","duplicate_candidate_id":null,"survivor_global_broker_id":21,"merged_at":"2026-04-08T01:24:38.782578+00:00"}	2026-04-08 01:24:38.774396+00
8	25	merge_exec_survivor	{"preview_id":9,"preview_hash":"475f13de52fd7f189eee828488ab13f330a81305e444e60a15df47d2635474af","duplicate_candidate_id":null,"source_global_broker_id":24,"child_stats":{"domains_rehomed":0,"domains_deactivated":0,"senders_rehomed":0,"senders_deactivated":0,"aliases_rehomed":0,"aliases_deactivated":0}}	2026-04-08 01:24:38.831969+00
9	24	merge_exec_source	{"preview_id":9,"preview_hash":"475f13de52fd7f189eee828488ab13f330a81305e444e60a15df47d2635474af","duplicate_candidate_id":null,"survivor_global_broker_id":25,"merged_at":"2026-04-08T01:24:38.836870+00:00"}	2026-04-08 01:24:38.831969+00
10	27	merge_exec_survivor	{"preview_id":10,"preview_hash":"95cf4055dc23587e5f06c0345c95e3627527bf3e22ff5da5ef12086306aa1a7c","duplicate_candidate_id":null,"source_global_broker_id":26,"child_stats":{"domains_rehomed":1,"domains_deactivated":0,"senders_rehomed":1,"senders_deactivated":0,"aliases_rehomed":1,"aliases_deactivated":0}}	2026-04-08 01:25:09.729967+00
11	26	merge_exec_source	{"preview_id":10,"preview_hash":"95cf4055dc23587e5f06c0345c95e3627527bf3e22ff5da5ef12086306aa1a7c","duplicate_candidate_id":null,"survivor_global_broker_id":27,"merged_at":"2026-04-08T01:25:09.754077+00:00"}	2026-04-08 01:25:09.729967+00
12	33	merge_exec_survivor	{"preview_id":13,"preview_hash":"78a41efd474a3a3e3cfb121ec364966e5ee4d231a310d900e19e7d6ab60f5560","duplicate_candidate_id":null,"source_global_broker_id":32,"child_stats":{"domains_rehomed":0,"domains_deactivated":0,"senders_rehomed":0,"senders_deactivated":0,"aliases_rehomed":0,"aliases_deactivated":0}}	2026-04-08 01:25:09.817811+00
13	32	merge_exec_source	{"preview_id":13,"preview_hash":"78a41efd474a3a3e3cfb121ec364966e5ee4d231a310d900e19e7d6ab60f5560","duplicate_candidate_id":null,"survivor_global_broker_id":33,"merged_at":"2026-04-08T01:25:09.823237+00:00"}	2026-04-08 01:25:09.817811+00
14	37	merge_exec_survivor	{"preview_id":14,"preview_hash":"5f54183df0bcc6ca35e65bb6386ed3f58bd3fcd4c7ca58428df3ad9fc2b0c45b","duplicate_candidate_id":null,"source_global_broker_id":36,"child_stats":{"domains_rehomed":0,"domains_deactivated":0,"senders_rehomed":0,"senders_deactivated":0,"aliases_rehomed":0,"aliases_deactivated":0}}	2026-04-08 01:25:09.865309+00
15	36	merge_exec_source	{"preview_id":14,"preview_hash":"5f54183df0bcc6ca35e65bb6386ed3f58bd3fcd4c7ca58428df3ad9fc2b0c45b","duplicate_candidate_id":null,"survivor_global_broker_id":37,"merged_at":"2026-04-08T01:25:09.870511+00:00"}	2026-04-08 01:25:09.865309+00
\.


--
-- Data for Name: global_booking_broker_domains; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.global_booking_broker_domains (id, global_broker_id, domain, is_active) FROM stdin;
1	14	0a6c60b26c29.gbb-merge-test.invalid	t
2	22	13b5d70d63b0.gbb-dup-dem.invalid	t
3	27	8195ef853522.gbb-merge-test.invalid	t
4	34	5a92a320c2f4.gbb-dup-dem.invalid	t
5	38	chrobinson.com	t
6	39	tql.com	t
7	40	jbhunt.com	t
8	41	echo.com	t
9	42	arrivelogistics.com	t
10	43	landstar.com	t
11	44	wwex.com	t
12	45	rxo.com	t
13	46	uber.com	t
14	47	hubgroup.com	t
15	48	modeglobal.com	t
16	49	armstrongtransport.com	t
17	50	itslogistics.com	t
18	51	scotlynn.com	t
19	52	ryantrans.com	t
20	53	coyote.com	t
21	54	globaltranz.com	t
22	55	bnsflogistics.com	t
23	56	trinitylogistics.com	t
24	57	schneider.com	t
25	58	knight-swift.com	t
26	59	werner.com	t
27	60	nfiindustries.com	t
28	61	ruan.com	t
29	62	usxpress.com	t
30	63	allenlund.com	t
31	64	megacorplogistics.com	t
32	65	spotinc.com	t
33	66	loadsmart.com	t
34	67	mybluegrace.com	t
35	68	redwoodlogistics.com	t
36	69	sekologistics.com	t
37	70	ascentgl.com	t
38	71	transportationinsight.com	t
39	72	kencogroup.com	t
40	73	sclogistics.com	t
41	74	matson.com	t
42	75	sunbelt.com	t
\.


--
-- Data for Name: global_booking_broker_duplicate_candidates; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.global_booking_broker_duplicate_candidates (id, broker_id_low, broker_id_high, match_signals, review_status, duplicate_review_reason_code, note, created_at, updated_at) FROM stdin;
1	6	18	["shared_mc_number"]	open	\N	\N	2026-04-08 22:33:57.156504+00	2026-04-08 22:33:57.156504+00
2	6	30	["shared_mc_number"]	open	\N	\N	2026-04-08 22:33:57.156504+00	2026-04-08 22:33:57.156504+00
3	13	25	["shared_mc_number"]	open	\N	\N	2026-04-08 22:33:57.156504+00	2026-04-08 22:33:57.156504+00
5	13	37	["shared_mc_number"]	open	\N	\N	2026-04-08 22:33:57.156504+00	2026-04-08 22:33:57.156504+00
12	14	27	["shared_mc_number"]	open	\N	\N	2026-04-08 22:33:57.156504+00	2026-04-08 22:33:57.156504+00
14	18	30	["shared_mc_number"]	open	\N	\N	2026-04-08 22:33:57.156504+00	2026-04-08 22:33:57.156504+00
15	25	37	["shared_mc_number"]	open	\N	\N	2026-04-08 22:33:57.156504+00	2026-04-08 22:33:57.156504+00
\.


--
-- Data for Name: global_booking_broker_known_senders; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.global_booking_broker_known_senders (id, global_broker_id, email_normalized, is_active) FROM stdin;
1	14	src.0a6c60b26c29@gbb-merge-test.invalid	t
2	22	d.13b5d70d63b0@d.invalid	t
3	27	src.8195ef853522@gbb-merge-test.invalid	t
4	34	d.5a92a320c2f4@d.invalid	t
5	38	solutions@chrobinson.com	t
6	39	customerservice@tql.com	t
7	40	360carriersupport@jbhunt.com	t
8	41	info@echo.com	t
9	42	ops@arrivelogistics.com	t
10	43	trailercs@landstar.com	t
11	44	customerservice@wwex.com	t
12	45	rxosolutions@rxo.com	t
13	46	shipper-support@uber.com	t
14	47	hgisolutions@hubgroup.com	t
15	48	solutions@modeglobal.com	t
16	49	ops@armstrongtransport.com	t
17	50	ops@itslogistics.com	t
18	51	info@scotlynn.com	t
19	52	ops@ryantrans.com	t
20	53	carriersupport@coyote.com	t
21	54	ops@globaltranz.com	t
22	55	info@bnsflogistics.com	t
23	56	ops@trinitylogistics.com	t
24	57	logistics@schneider.com	t
25	58	ops@knight-swift.com	t
26	59	logistics@werner.com	t
27	60	ops@nfiindustries.com	t
28	61	solutions@ruan.com	t
29	62	ops@usxpress.com	t
30	63	ops@allenlund.com	t
31	64	ops@megacorplogistics.com	t
32	65	ops@spotinc.com	t
33	66	ops@loadsmart.com	t
34	67	ops@mybluegrace.com	t
35	68	ops@redwoodlogistics.com	t
36	69	ops@sekologistics.com	t
37	70	ops@ascentgl.com	t
38	71	ops@transportationinsight.com	t
39	72	ops@kencogroup.com	t
40	73	ops@sclogistics.com	t
41	74	ops@matson.com	t
42	75	ops@sunbelt.com	t
43	38	carrier.onboarding@chrobinson.com	t
44	39	carrierrelations@tql.com	t
45	40	carrier_relations@jbhunt.com	t
46	41	carrier@echo.com	t
47	42	compliance@arrivelogistics.com	t
48	43	carrieronboarding@landstar.com	t
49	44	carrier@wwex.com	t
50	45	carrieronboarding@rxo.com	t
51	46	carrier-onboarding@uber.com	t
52	47	compliance@hubgroup.com	t
53	48	compliance@modeglobal.com	t
54	49	carrier@armstrongtransport.com	t
55	50	carriercompliance@itslogistics.com	t
56	51	compliance@scotlynn.com	t
57	52	compliance@ryantrans.com	t
58	53	compliance@coyote.com	t
59	54	carrier@globaltranz.com	t
60	55	compliance@bnsflogistics.com	t
61	56	compliance@trinitylogistics.com	t
62	57	compliance@schneider.com	t
63	58	carrier@knight-swift.com	t
64	59	compliance@werner.com	t
65	60	compliance@nfiindustries.com	t
66	61	compliance@ruan.com	t
67	62	compliance@usxpress.com	t
68	63	compliance@allenlund.com	t
69	64	compliance@megacorplogistics.com	t
70	65	compliance@spotinc.com	t
71	66	compliance@loadsmart.com	t
72	67	compliance@mybluegrace.com	t
73	68	compliance@redwoodlogistics.com	t
74	69	compliance@sekologistics.com	t
75	70	compliance@ascentgl.com	t
76	71	compliance@transportationinsight.com	t
77	72	compliance@kencogroup.com	t
78	73	compliance@sclogistics.com	t
79	74	compliance@matson.com	t
80	75	compliance@sunbelt.com	t
81	38	chrobinson@pay.com	t
82	39	quickpay@tql.com	t
83	40	icsss@jbhunt.com	t
84	41	accountspayable@echo.com	t
85	42	ap@arrivelogistics.com	t
86	43	compliance@landstar.com	t
87	44	ap@wwex.com	t
88	45	homedeliveryhelp@rxo.com	t
89	46	ar-freight@uber.com	t
90	47	carrierrelations@hubgroup.com	t
91	48	carrierrelations@modeglobal.com	t
92	49	ap@armstrongtransport.com	t
93	50	accounting@itslogistics.com	t
94	51	ap@scotlynn.com	t
95	52	ap@ryantrans.com	t
96	53	accounting@coyote.com	t
97	54	ap@globaltranz.com	t
98	55	accounting@bnsflogistics.com	t
99	56	ap@trinitylogistics.com	t
100	57	ap@schneider.com	t
101	58	ap@knight-swift.com	t
102	59	ap@werner.com	t
103	60	accounting@nfiindustries.com	t
104	61	ap@ruan.com	t
105	62	ap@usxpress.com	t
106	63	ap@allenlund.com	t
107	64	ap@megacorplogistics.com	t
108	65	ap@spotinc.com	t
109	66	ap@loadsmart.com	t
110	67	ap@mybluegrace.com	t
111	68	ap@redwoodlogistics.com	t
112	69	ap@sekologistics.com	t
113	70	ap@ascentgl.com	t
114	71	ap@transportationinsight.com	t
115	72	ap@kencogroup.com	t
116	73	ap@sclogistics.com	t
117	74	ap@matson.com	t
118	75	ap@sunbelt.com	t
\.


--
-- Data for Name: global_booking_broker_merge_previews; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.global_booking_broker_merge_previews (id, source_global_broker_id, survivor_global_broker_id, duplicate_candidate_id, preview_hash, preview_payload, created_at) FROM stdin;
1	4	5	\N	29164e83db8aef314553381518b4943398ea034ae8ef40fcb846b7590dff292e	{"schema_version":1,"source_global_broker_id":4,"survivor_global_broker_id":5,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":4,"name":"S d70fe3a2776a","legal_name":null,"display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":5,"name":"Z d70fe3a2776a","legal_name":null,"display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"mc_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"name","kind":"parent_name","classification":"operator_choice_required","source_normalized":"s d70fe3a2776a","survivor_normalized":"z d70fe3a2776a"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":["name"],"safe_default_fields":[],"persist_eligible":true}}	2026-04-08 01:23:55.726523+00
2	6	7	\N	d22bd7406039069ef7f9a87b52bd66cd7bc107107dd4e52d710a0e8b567aba57	{"schema_version":1,"source_global_broker_id":6,"survivor_global_broker_id":7,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":6,"name":"S 2c32db8ece52","legal_name":null,"display_name":null,"mc_number_normalized":"200001","dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":7,"name":"Z 2c32db8ece52","legal_name":null,"display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"mc_number","kind":"regulatory","classification":"safe_default","source_normalized":"200001","survivor_normalized":null},{"field":"name","kind":"parent_name","classification":"operator_choice_required","source_normalized":"s 2c32db8ece52","survivor_normalized":"z 2c32db8ece52"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":["name"],"safe_default_fields":["mc_number"],"persist_eligible":true}}	2026-04-08 01:23:55.756987+00
3	8	9	\N	423fab6cdea23497df61c23f71969b04d6e22d8720c199bf5cd782c83e342cd7	{"schema_version":1,"source_global_broker_id":8,"survivor_global_broker_id":9,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":8,"name":"S 5e0b05417e60","legal_name":null,"display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":9,"name":"Z 5e0b05417e60","legal_name":null,"display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"mc_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"name","kind":"parent_name","classification":"operator_choice_required","source_normalized":"s 5e0b05417e60","survivor_normalized":"z 5e0b05417e60"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":["name"],"safe_default_fields":[],"persist_eligible":true}}	2026-04-08 01:23:55.788632+00
4	12	13	\N	7f99cf12d1f79acdcb900884555ec90803a3aae021b5095d2343f3668472f29e	{"schema_version":1,"source_global_broker_id":12,"survivor_global_broker_id":13,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":12,"name":"Name A fda988238f5e","legal_name":null,"display_name":null,"mc_number_normalized":"300001","dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":13,"name":"Name B fda988238f5e","legal_name":null,"display_name":null,"mc_number_normalized":"300001","dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"mc_number","kind":"regulatory","classification":"aligned","source_normalized":"300001","survivor_normalized":"300001"},{"field":"name","kind":"parent_name","classification":"operator_choice_required","source_normalized":"name a fda988238f5e","survivor_normalized":"name b fda988238f5e"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":["name"],"safe_default_fields":[],"persist_eligible":true}}	2026-04-08 01:23:55.840377+00
5	14	15	\N	61f647853a9e060446b753362b6be3c172ed530cc6593f677b4b82713de68631	{"schema_version":1,"source_global_broker_id":14,"survivor_global_broker_id":15,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":14,"name":"Src 0a6c60b26c29","legal_name":"Src Legal 0a6c60b26c29","display_name":null,"mc_number_normalized":"100001","dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":15,"name":"Surv 0a6c60b26c29","legal_name":"Surv Legal 0a6c60b26c29","display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"operator_choice_required","source_normalized":"src legal 0a6c60b26c29","survivor_normalized":"surv legal 0a6c60b26c29"},{"field":"mc_number","kind":"regulatory","classification":"safe_default","source_normalized":"100001","survivor_normalized":null},{"field":"name","kind":"parent_name","classification":"operator_choice_required","source_normalized":"src 0a6c60b26c29","survivor_normalized":"surv 0a6c60b26c29"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":["legal_name","name"],"safe_default_fields":["mc_number"],"persist_eligible":true}}	2026-04-08 01:24:38.66067+00
6	16	17	\N	59c63952904e14ef3cbf6c79ff8ab01a60e29bc00cd1150ae9d436bcd99407ac	{"schema_version":1,"source_global_broker_id":16,"survivor_global_broker_id":17,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":16,"name":"S a2d69ad0cb53","legal_name":null,"display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":17,"name":"Z a2d69ad0cb53","legal_name":null,"display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"mc_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"name","kind":"parent_name","classification":"operator_choice_required","source_normalized":"s a2d69ad0cb53","survivor_normalized":"z a2d69ad0cb53"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":["name"],"safe_default_fields":[],"persist_eligible":true}}	2026-04-08 01:24:38.744759+00
7	18	19	\N	b1edc8bf55921e38361184e994db7fd9b04811a843ee66745476a0873a567466	{"schema_version":1,"source_global_broker_id":18,"survivor_global_broker_id":19,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":18,"name":"Stable a8bd4822ab7d","legal_name":null,"display_name":null,"mc_number_normalized":"200001","dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":19,"name":"Stable a8bd4822ab7d","legal_name":null,"display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"mc_number","kind":"regulatory","classification":"safe_default","source_normalized":"200001","survivor_normalized":null},{"field":"name","kind":"parent_name","classification":"aligned","source_normalized":"stable a8bd4822ab7d","survivor_normalized":"stable a8bd4822ab7d"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":[],"safe_default_fields":["mc_number"],"persist_eligible":true}}	2026-04-08 01:24:38.754273+00
8	20	21	\N	eb470fe1034112bde4ae2855d597f8e53b3e6140daae9e12bea0583a2b9d2884	{"schema_version":1,"source_global_broker_id":20,"survivor_global_broker_id":21,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":20,"name":"Same 00c17460b0e9","legal_name":"Legal 00c17460b0e9","display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":21,"name":"Same 00c17460b0e9","legal_name":"Legal 00c17460b0e9","display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"aligned","source_normalized":"legal 00c17460b0e9","survivor_normalized":"legal 00c17460b0e9"},{"field":"mc_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"name","kind":"parent_name","classification":"aligned","source_normalized":"same 00c17460b0e9","survivor_normalized":"same 00c17460b0e9"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":[],"safe_default_fields":[],"persist_eligible":true}}	2026-04-08 01:24:38.770098+00
9	24	25	\N	475f13de52fd7f189eee828488ab13f330a81305e444e60a15df47d2635474af	{"schema_version":1,"source_global_broker_id":24,"survivor_global_broker_id":25,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":24,"name":"Name A d0fc0f6f6fe9","legal_name":null,"display_name":null,"mc_number_normalized":"300001","dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":25,"name":"Name B d0fc0f6f6fe9","legal_name":null,"display_name":null,"mc_number_normalized":"300001","dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"mc_number","kind":"regulatory","classification":"aligned","source_normalized":"300001","survivor_normalized":"300001"},{"field":"name","kind":"parent_name","classification":"operator_choice_required","source_normalized":"name a d0fc0f6f6fe9","survivor_normalized":"name b d0fc0f6f6fe9"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":["name"],"safe_default_fields":[],"persist_eligible":true}}	2026-04-08 01:24:38.823235+00
10	26	27	\N	95cf4055dc23587e5f06c0345c95e3627527bf3e22ff5da5ef12086306aa1a7c	{"schema_version":1,"source_global_broker_id":26,"survivor_global_broker_id":27,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":26,"name":"Co 8195ef853522","legal_name":"Co Legal 8195ef853522","display_name":null,"mc_number_normalized":"100001","dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":27,"name":"Co 8195ef853522","legal_name":"Co Legal 8195ef853522","display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"aligned","source_normalized":"co legal 8195ef853522","survivor_normalized":"co legal 8195ef853522"},{"field":"mc_number","kind":"regulatory","classification":"safe_default","source_normalized":"100001","survivor_normalized":null},{"field":"name","kind":"parent_name","classification":"aligned","source_normalized":"co 8195ef853522","survivor_normalized":"co 8195ef853522"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":[],"safe_default_fields":["mc_number"],"persist_eligible":true}}	2026-04-08 01:25:09.709028+00
11	28	29	\N	8864937fa6727ba3be259ca3261f9e5c61e8b1b53c8bff3c15eed0843ec88ccf	{"schema_version":1,"source_global_broker_id":28,"survivor_global_broker_id":29,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":28,"name":"S f9e63090680d","legal_name":null,"display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":29,"name":"Z f9e63090680d","legal_name":null,"display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"mc_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"name","kind":"parent_name","classification":"operator_choice_required","source_normalized":"s f9e63090680d","survivor_normalized":"z f9e63090680d"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":["name"],"safe_default_fields":[],"persist_eligible":true}}	2026-04-08 01:25:09.773255+00
12	30	31	\N	32016f68904d6b25fa9cc7f3c2717493cb5b39e37f3d1710c059be69c562fa86	{"schema_version":1,"source_global_broker_id":30,"survivor_global_broker_id":31,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":30,"name":"Stable c682adfff879","legal_name":null,"display_name":null,"mc_number_normalized":"200001","dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":31,"name":"Stable c682adfff879","legal_name":null,"display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"mc_number","kind":"regulatory","classification":"safe_default","source_normalized":"200001","survivor_normalized":null},{"field":"name","kind":"parent_name","classification":"aligned","source_normalized":"stable c682adfff879","survivor_normalized":"stable c682adfff879"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":[],"safe_default_fields":["mc_number"],"persist_eligible":true}}	2026-04-08 01:25:09.784623+00
13	32	33	\N	78a41efd474a3a3e3cfb121ec364966e5ee4d231a310d900e19e7d6ab60f5560	{"schema_version":1,"source_global_broker_id":32,"survivor_global_broker_id":33,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":32,"name":"Same 98aab81dbe47","legal_name":"Legal 98aab81dbe47","display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":33,"name":"Same 98aab81dbe47","legal_name":"Legal 98aab81dbe47","display_name":null,"mc_number_normalized":null,"dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"aligned","source_normalized":"legal 98aab81dbe47","survivor_normalized":"legal 98aab81dbe47"},{"field":"mc_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"name","kind":"parent_name","classification":"aligned","source_normalized":"same 98aab81dbe47","survivor_normalized":"same 98aab81dbe47"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":[],"safe_default_fields":[],"persist_eligible":true}}	2026-04-08 01:25:09.812453+00
14	36	37	\N	5f54183df0bcc6ca35e65bb6386ed3f58bd3fcd4c7ca58428df3ad9fc2b0c45b	{"schema_version":1,"source_global_broker_id":36,"survivor_global_broker_id":37,"duplicate_candidate_id":null,"source_snapshot":{"global_broker_id":36,"name":"Name A 9a1b59a3956b","legal_name":null,"display_name":null,"mc_number_normalized":"300001","dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"survivor_snapshot":{"global_broker_id":37,"name":"Name B 9a1b59a3956b","legal_name":null,"display_name":null,"mc_number_normalized":"300001","dot_number_normalized":null,"cvor_number_normalized":null,"merged_into_global_broker_id":null,"merged_at":null},"blockers":[],"field_comparisons":[{"field":"cvor_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"display_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"dot_number","kind":"regulatory","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"legal_name","kind":"parent_name","classification":"aligned","source_normalized":null,"survivor_normalized":null},{"field":"mc_number","kind":"regulatory","classification":"aligned","source_normalized":"300001","survivor_normalized":"300001"},{"field":"name","kind":"parent_name","classification":"operator_choice_required","source_normalized":"name a 9a1b59a3956b","survivor_normalized":"name b 9a1b59a3956b"}],"summary":{"has_blockers":false,"has_blocking_conflict":false,"blocking_conflict_fields":[],"operator_choice_required_fields":["name"],"safe_default_fields":[],"persist_eligible":true}}	2026-04-08 01:25:09.856885+00
\.


--
-- Data for Name: global_booking_brokers; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.global_booking_brokers (id, name, legal_name, display_name, mc_number, dot_number, canonical_status, notes, created_at, updated_at, cvor_number, merged_into_global_broker_id, merged_at) FROM stdin;
1	Pytest Promo Verify	\N	\N	\N	\N	pending	\N	2026-04-07 23:07:13.357259+00	2026-04-07 23:07:14.116221+00	\N	\N	\N
4	S d70fe3a2776a	\N	\N	\N	\N	approved	\N	2026-04-08 01:23:55.726523+00	2026-04-08 01:23:55.726523+00	\N	\N	\N
5	Z d70fe3a2776a	\N	\N	\N	\N	approved	\N	2026-04-08 01:23:55.726523+00	2026-04-08 01:23:55.726523+00	\N	\N	\N
6	S 2c32db8ece52	\N	\N	200001	\N	approved	\N	2026-04-08 01:23:55.756987+00	2026-04-08 01:23:55.756987+00	\N	\N	\N
7	Z 2c32db8ece52	\N	\N	999999	\N	approved	\N	2026-04-08 01:23:55.756987+00	2026-04-08 01:23:55.761898+00	\N	\N	\N
8	S 5e0b05417e60	\N	\N	\N	\N	approved	\N	2026-04-08 01:23:55.788632+00	2026-04-08 01:23:55.788632+00	\N	\N	\N
9	Z 5e0b05417e60	\N	\N	\N	\N	approved	\N	2026-04-08 01:23:55.788632+00	2026-04-08 01:23:55.788632+00	\N	\N	\N
13	Name A fda988238f5e	\N	\N	300001	\N	approved	\N	2026-04-08 01:23:55.840377+00	2026-04-08 01:23:55.850278+00	\N	\N	\N
12	Name A fda988238f5e	\N	\N	300001	\N	rejected	\N	2026-04-08 01:23:55.840377+00	2026-04-08 01:23:55.850278+00	\N	13	2026-04-08 01:23:55.873353+00
14	Src 0a6c60b26c29	Src Legal 0a6c60b26c29	\N	100001	\N	approved	\N	2026-04-08 01:24:38.66067+00	2026-04-08 01:24:38.66067+00	\N	\N	\N
15	Surv 0a6c60b26c29	Surv Legal 0a6c60b26c29	\N	\N	\N	approved	\N	2026-04-08 01:24:38.66067+00	2026-04-08 01:24:38.66067+00	\N	\N	\N
16	S a2d69ad0cb53	\N	\N	\N	\N	approved	\N	2026-04-08 01:24:38.744759+00	2026-04-08 01:24:38.744759+00	\N	\N	\N
17	Z a2d69ad0cb53	\N	\N	\N	\N	approved	\N	2026-04-08 01:24:38.744759+00	2026-04-08 01:24:38.744759+00	\N	\N	\N
18	Stable a8bd4822ab7d	\N	\N	200001	\N	approved	\N	2026-04-08 01:24:38.754273+00	2026-04-08 01:24:38.754273+00	\N	\N	\N
19	Stable a8bd4822ab7d-stale-mutated	\N	\N	\N	\N	approved	\N	2026-04-08 01:24:38.754273+00	2026-04-08 01:24:38.759157+00	\N	\N	\N
21	Same 00c17460b0e9	Legal 00c17460b0e9	\N	\N	\N	approved	\N	2026-04-08 01:24:38.770098+00	2026-04-08 01:24:38.770098+00	\N	\N	\N
20	Same 00c17460b0e9	Legal 00c17460b0e9	\N	\N	\N	rejected	\N	2026-04-08 01:24:38.770098+00	2026-04-08 01:24:38.774396+00	\N	21	2026-04-08 01:24:38.782578+00
22	Sd 13b5d70d63b0	\N	\N	\N	\N	approved	\N	2026-04-08 01:24:38.798186+00	2026-04-08 01:24:38.798186+00	\N	\N	\N
23	Zd 13b5d70d63b0	\N	\N	\N	\N	approved	\N	2026-04-08 01:24:38.798186+00	2026-04-08 01:24:38.798186+00	\N	\N	\N
25	Name A d0fc0f6f6fe9	\N	\N	300001	\N	approved	\N	2026-04-08 01:24:38.823235+00	2026-04-08 01:24:38.831969+00	\N	\N	\N
24	Name A d0fc0f6f6fe9	\N	\N	300001	\N	rejected	\N	2026-04-08 01:24:38.823235+00	2026-04-08 01:24:38.831969+00	\N	25	2026-04-08 01:24:38.83687+00
27	Co 8195ef853522	Co Legal 8195ef853522	\N	100001	\N	approved	\N	2026-04-08 01:25:09.709028+00	2026-04-08 01:25:09.729967+00	\N	\N	\N
26	Co 8195ef853522	Co Legal 8195ef853522	\N	100001	\N	rejected	\N	2026-04-08 01:25:09.709028+00	2026-04-08 01:25:09.729967+00	\N	27	2026-04-08 01:25:09.754077+00
28	S f9e63090680d	\N	\N	\N	\N	approved	\N	2026-04-08 01:25:09.773255+00	2026-04-08 01:25:09.773255+00	\N	\N	\N
29	Z f9e63090680d	\N	\N	\N	\N	approved	\N	2026-04-08 01:25:09.773255+00	2026-04-08 01:25:09.773255+00	\N	\N	\N
30	Stable c682adfff879	\N	\N	200001	\N	approved	\N	2026-04-08 01:25:09.784623+00	2026-04-08 01:25:09.784623+00	\N	\N	\N
31	Stable c682adfff879-stale-mutated	\N	\N	\N	\N	approved	\N	2026-04-08 01:25:09.784623+00	2026-04-08 01:25:09.791907+00	\N	\N	\N
33	Same 98aab81dbe47	Legal 98aab81dbe47	\N	\N	\N	approved	\N	2026-04-08 01:25:09.812453+00	2026-04-08 01:25:09.812453+00	\N	\N	\N
32	Same 98aab81dbe47	Legal 98aab81dbe47	\N	\N	\N	rejected	\N	2026-04-08 01:25:09.812453+00	2026-04-08 01:25:09.817811+00	\N	33	2026-04-08 01:25:09.823237+00
34	Sd 5a92a320c2f4	\N	\N	\N	\N	approved	\N	2026-04-08 01:25:09.838737+00	2026-04-08 01:25:09.838737+00	\N	\N	\N
35	Zd 5a92a320c2f4	\N	\N	\N	\N	approved	\N	2026-04-08 01:25:09.838737+00	2026-04-08 01:25:09.838737+00	\N	\N	\N
37	Name A 9a1b59a3956b	\N	\N	300001	\N	approved	\N	2026-04-08 01:25:09.856885+00	2026-04-08 01:25:09.865309+00	\N	\N	\N
36	Name A 9a1b59a3956b	\N	\N	300001	\N	rejected	\N	2026-04-08 01:25:09.856885+00	2026-04-08 01:25:09.865309+00	\N	37	2026-04-08 01:25:09.870511+00
38	C.H. Robinson	C.H. Robinson	C.H. Robinson	140515	223879	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
39	Total Quality Logistics (TQL)	Total Quality Logistics (TQL)	Total Quality Logistics (TQL)	322198	713630	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
40	J.B. Hunt (ICS)	J.B. Hunt (ICS)	J.B. Hunt (ICS)	191398	228518	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
41	Echo Global Logistics	Echo Global Logistics	Echo Global Logistics	551221	1453986	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
42	Arrive Logistics	Arrive Logistics	Arrive Logistics	787104	2516401	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
43	Landstar System	Landstar System	Landstar System	161989	229158	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
44	Worldwide Express (WWEX)	Worldwide Express (WWEX)	Worldwide Express (WWEX)	347518	781898	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
45	RXO (formerly XPO)	RXO (formerly XPO)	RXO (formerly XPO)	421374	1059437	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
46	Uber Freight	Uber Freight	Uber Freight	987790	2927233	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
47	Hub Group	Hub Group	Hub Group	260172	496359	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
48	MODE Global	MODE Global	MODE Global	198031	312218	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
49	Armstrong Transport Group	Armstrong Transport Group	Armstrong Transport Group	571219	2237077	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
50	ITS Logistics	ITS Logistics	ITS Logistics	447424	1064434	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
51	Scotlynn	Scotlynn	Scotlynn	676451	2242138	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
52	Ryan Transportation	Ryan Transportation	Ryan Transportation	333246	2241697	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
53	Coyote Logistics	Coyote Logistics	Coyote Logistics	561135	2235439	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
54	GlobalTranz	GlobalTranz	GlobalTranz	461535	1138431	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
55	BNSF Logistics	BNSF Logistics	BNSF Logistics	441315	1055539	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
56	Trinity Logistics	Trinity Logistics	Trinity Logistics	241311	443315	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
57	Schneider Logistics	Schneider Logistics	Schneider Logistics	246115	264158	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
58	Knight-Swift Logistics	Knight-Swift Logistics	Knight-Swift Logistics	345339	1033431	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
59	Werner Logistics	Werner Logistics	Werner Logistics	441315	1055539	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
60	NFI Industries	NFI Industries	NFI Industries	161989	229158	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
61	Ruan Logistics	Ruan Logistics	Ruan Logistics	241311	228518	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
62	U.S. Xpress Logistics	U.S. Xpress Logistics	U.S. Xpress Logistics	345339	228518	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
63	Allen Lund Company	Allen Lund Company	Allen Lund Company	131315	228518	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
64	MegaCorp Logistics	MegaCorp Logistics	MegaCorp Logistics	661315	2138431	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
65	Spot Logistics	Spot Logistics	Spot Logistics	641315	2241697	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
66	Loadsmart	Loadsmart	Loadsmart	841315	2516401	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
67	BlueGrace Logistics	BlueGrace Logistics	BlueGrace Logistics	441315	2516401	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
68	Redwood Logistics	Redwood Logistics	Redwood Logistics	141315	2516401	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
69	Seko Logistics	Seko Logistics	Seko Logistics	621315	2516401	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
70	Ascent Global Logistics	Ascent Global Logistics	Ascent Global Logistics	421315	2516401	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
71	Transportation Insight	Transportation Insight	Transportation Insight	321315	2516401	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
72	Kenco Group	Kenco Group	Kenco Group	121315	2516401	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
73	Saddle Creek Logistics	Saddle Creek Logistics	Saddle Creek Logistics	021315	2516401	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
74	Matson Logistics	Matson Logistics	Matson Logistics	341315	2516401	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
75	Sunbelt Logistics	Sunbelt Logistics	Sunbelt Logistics	241311	2516401	approved	\N	2026-04-24 05:44:26.479627+00	2026-04-24 05:44:26.479627+00	\N	\N	\N
\.


--
-- Data for Name: onboarding_token_lookup; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.onboarding_token_lookup (id, token, tenant_id, application_id, expires_at, created_at) FROM stdin;
1	TkAVmH2fzEpPZZWwcnaUGmgjOWgvxV4C7WIbAXTgFLA	52	8	2026-04-28 03:22:24.427679+00	2026-02-27 03:22:24.477036+00
2	u9MPBdFBnD2Rml7rmTRjv10lFJ3omDNLAqqepjvo2ds	52	9	2026-04-30 03:47:07.192222+00	2026-03-01 03:47:07.323041+00
3	bcR7CD7kS2ZWB2PIRXdYEGotDwFrHtND1MxpjY7k4GY	52	10	2026-04-30 09:12:19.323162+00	2026-03-01 09:12:19.333125+00
4	gLL6OwYZyz4PvTjOi9P6OoTAZLxMgs1VNwkKJEGA_5w	52	11	2026-04-30 15:28:24.408179+00	2026-03-01 15:28:24.63239+00
5	v_qd3RF5zadlpQQUkKh52obq-Y8jq7d6Tw_aE8t3R2U	52	12	2026-05-01 02:14:45.506181+00	2026-03-02 02:14:45.630302+00
6	2Zcyq6fym8CvOpb-N05ZH3mxnm17X-4YexdZ-haP4zE	52	13	2026-05-01 04:08:32.093932+00	2026-03-02 04:08:32.104062+00
7	XTpuuECjTd7HN8fYNGz93y0TWlbUD9v2wq2Pl7E3ys0	52	15	2026-05-02 05:59:56.265314+00	2026-03-03 05:59:56.308541+00
8	ndqFp_dJcXRicOOlsc0ZDeadzb6XAtpcDZVYVG7DUqQ	52	16	2026-05-04 04:16:02.586104+00	2026-03-05 04:16:02.679966+00
9	6u83vtJOCsRjDoVF3WW8CNeE2ZaGAX0B-_z-nv2VD-4	53	1	2026-05-06 06:00:36.791913+00	2026-03-07 06:00:36.815077+00
10	KfV8EBqEjQYQEX16BJzBsExta4TZWcVPtBr1gPzY-Mk	53	2	2026-05-06 06:23:26.731316+00	2026-03-07 06:23:26.753117+00
11	3-5Qf0DOC8zqAMWed3y6ahXgKuKFhTB6ZJFPSIS3G6w	53	3	2026-05-06 06:46:57.946619+00	2026-03-07 06:46:57.963508+00
12	YQxSaudi7HEmy9P1Srt-8jmMSP8vWc10BCNrUjc31iY	53	6	2026-05-08 18:52:43.366963+00	2026-03-09 18:52:43.39633+00
13	gspt2qK_M2iqf2EGAIZYC5s9Q-_CV6it6GiJQfF2DzI	53	7	2026-05-11 22:07:15.122523+00	2026-03-12 22:07:15.138729+00
14	WhFiM8vjoevwaB5dWJAl9TXH9U0ic3mM0tkaxF7FFZw	53	8	2026-05-11 22:19:04.950812+00	2026-03-12 22:19:04.955032+00
15	tz_vIhsWS7unPmjY7ZTiTR1axkA-sZb788QBaHEi-QE	53	9	2026-05-14 05:03:09.402687+00	2026-03-15 05:03:09.421021+00
16	x4Xd0TQy9jSUByIoMlY-cBEvocSdKNY7S9Vlxa4-ihY	53	10	2026-05-14 05:37:19.096883+00	2026-03-15 05:37:19.135804+00
17	lyYVGnt6P4KMzQ1JpR78yNtz4XRxNB_77SDQoeoX0qc	53	11	2026-05-14 05:37:33.020859+00	2026-03-15 05:37:33.025403+00
18	wjJ5KyHqqS8slZHYWVG0TzaydD8InENzVKkeDu-fOgs	53	12	2026-05-14 05:37:33.22405+00	2026-03-15 05:37:33.228335+00
19	Ax9iy2B5meXwjoTPtHA8lzC-6YUuP3OenG-PMvCmDcw	53	13	2026-05-14 05:41:06.549141+00	2026-03-15 05:41:06.554039+00
20	5OZYS6kei7spOa2lRNa6Xh8qfgmwEVx37YOWnYA3ieI	53	14	2026-05-14 05:41:06.770819+00	2026-03-15 05:41:06.774734+00
21	Ay99VTuRQZb_X8UnOVFdYVNCadL0Ycouz-3Z7YywKss	53	15	2026-06-01 05:05:21.253375+00	2026-04-02 05:05:21.347092+00
22	_0Ga3w1-3Zn-tj0MY2BNjubEO1A6Ef4ejkpTQy2x0Vw	53	49	2026-06-10 18:51:16.635005+00	2026-04-11 18:51:16.656387+00
23	D3NGwiGav0VEmmrDQw7TpCTw5eg4MUTyZRqJ0lZrj1c	53	50	2026-06-10 18:52:11.894735+00	2026-04-11 18:52:11.899206+00
24	Vfw_d8blgqAoQyCn5-7L4wcv1nPP3HV_N_8ir6iufJI	53	51	2026-06-10 19:07:30.98565+00	2026-04-11 19:07:31.001018+00
25	GKhXUv_Wd-Zhzw71CHXNK4H8gKvk_dGGIpTxz0AEw3Q	53	52	2026-06-10 19:24:39.309709+00	2026-04-11 19:24:39.335561+00
26	hP2uy7tyFVtbKQARROXbbOcun975JarYMtSor6_n3Mw	53	53	2026-06-10 20:00:02.511024+00	2026-04-11 20:00:02.548923+00
27	Bf4LluROsLB0eG-zgPOxadHORUz_xf59UBvS4fOf8LY	53	54	2026-06-11 03:31:12.676102+00	2026-04-12 03:31:12.856251+00
28	QhWUq3b19vdGzybhbloWFA9mtn1ETQ9cUr1lCenremg	53	55	2026-06-11 03:34:05.954756+00	2026-04-12 03:34:05.961772+00
29	iCNRS09wRgJ2LS93VNfHyzm_JKOwEDVkCq09xkjjqkw	53	56	2026-06-15 06:45:45.970289+00	2026-04-16 06:45:46.01968+00
30	Rt48yliZGr41fNjjCt9i1Vdv4VlPf2Kti_wmrnwSdjo	53	57	2026-06-18 04:21:53.15089+00	2026-04-19 04:21:53.363514+00
31	A8V5pkizK0lvQCKzk7GtfRo0AqbDsGFIhbKXWWTv994	53	58	2026-07-02 01:16:30.754788+00	2026-05-03 01:16:30.777515+00
32	ResjURSEjo3DBa2kBYRhV4uxKzgME7RHMAuJ_Km2F0c	53	59	2026-07-02 02:37:55.904037+00	2026-05-03 02:37:55.97789+00
33	FjwuusIkkgM7R208bE3m_P1p7kM4eVPteLL_-QUMeBk	53	60	2026-10-27 23:52:23.748274+00	2026-08-28 23:52:23.78253+00
34	ppFTiXa8LRGMMOVNYTw00djGSl9zD7-O6qSHcl77Fjg	53	155	2026-10-29 06:00:30.987609+00	2026-08-30 06:00:31.055218+00
35	YpaBZ0LKxRIAcAsw1sREhueBFr1AxGYvJ06vfvFDXM8	53	182	2026-10-30 22:14:36.607849+00	2026-08-31 22:14:36.641785+00
36	Iij8sN52eiWNUcoVKfVNT8G04s5lQYGpBGvuhPelVFc	53	183	2026-11-04 03:21:46.768837+00	2026-09-05 03:21:47.005297+00
37	_yaPlOmqI3wNfpg6YrK8p3orvrtRlx9058lRJA8kbTw	53	184	2026-11-06 00:36:29.664392+00	2026-09-07 00:36:29.703596+00
38	vZovC4peqP-_cC-tWV_8lBk61vKiPf1B1Pjuw3ajB_k	53	186	2026-11-06 04:02:59.633349+00	2026-09-07 04:02:59.659037+00
39	dwllRj8XV1D_6zfEZkbKOT9w2nYoli8sOP_i2pjTgGg	53	187	2026-11-06 05:28:04.230955+00	2026-09-07 05:28:04.24078+00
40	GU6eCwQrvcvyfEBpCtGB1_V9ORRHn72Y4DTpwl_L0EA	53	188	2026-11-11 01:06:08.63432+00	2026-09-12 01:06:08.693309+00
41	-aoxnvvQnuMGrCBri3yMY6uahcly3SMjJbnyuuSvG54	53	189	2026-11-12 07:03:29.735116+00	2026-09-13 07:03:29.755845+00
42	sWg_hDAAUjfvKb4w5KjYcqMS16bkTWgK_IWGnRSE6qE	53	190	2026-11-12 20:57:53.339109+00	2026-09-13 20:57:53.393835+00
43	B4p59rWW_esUNKnGdyne44Wdc9ZoftuRfH38c9_0Pvw	53	191	2026-11-12 22:10:36.543063+00	2026-09-13 22:10:36.571212+00
51	f5b549e0f5ff709c710032d0999ff0703aa28b32117ddf367675639cd1a4b012	53	241	2026-12-29 21:22:29.026475+00	2026-10-30 21:22:29.0876+00
59	cea34cac753c6668fa7c8ab7d491745818d78414f42512bb2e582bf8d1be3272	53	244	2026-12-31 04:39:34.221577+00	2026-11-01 04:39:34.260009+00
60	99720c5ef3614596e35c1cec0b0d18b95950a15f15ced9b9d25c88b0c3633ae1	53	245	2026-12-31 23:53:04.574124+00	2026-11-01 23:53:04.61396+00
61	eeee87b0031373a42e354ba5a6413213eda66a82a9ac4d0a55aa13398585a757	53	246	2027-01-08 22:04:19.704416+00	2026-11-09 22:04:19.715084+00
62	8d316c1df804e05e01504863e1d0ac155f1a6a9a2fe23ca47d12367c621871d7	53	247	2027-01-08 22:05:30.438687+00	2026-11-09 22:05:30.446052+00
63	f94989c285bc712b2dfe0afbde968382fc5920ca58488d2bc5570c4d091d135b	53	248	2027-01-08 22:05:43.953908+00	2026-11-09 22:05:43.959466+00
64	10d6ea8b072a45f482118963b970b9670c6244b08a6f29b861c26e42d65900eb	53	249	2027-01-08 22:09:57.24565+00	2026-11-09 22:09:57.2505+00
65	fce2f00bbfa0cd1584b473d937360266974c6b2f78ef8b60755dc86f5fc462de	53	250	2027-01-08 22:15:07.984613+00	2026-11-09 22:15:07.990668+00
66	e2687e49dd62a09bdd4e62a703ccd148a2ef64fe0d2a4304f976b71e0adb2f2f	53	251	2027-01-08 22:16:24.380836+00	2026-11-09 22:16:24.386636+00
\.


--
-- Data for Name: plan_features; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.plan_features (id, plan_id, text, sort_order) FROM stdin;
\.


--
-- Data for Name: plans; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.plans (id, slug, name, tagline, description, monthly_price, annual_price, currency, is_contact_sales, trial_enabled, trial_days, is_published, is_public, is_featured, display_order, is_archived, max_drivers, max_trucks, max_trailers, storage_limit_gb, integrations_enabled, audit_retention_days, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: platform_admins; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_admins (id, platform_user_id, email, password_hash, is_active, is_super_admin, must_change_password, last_login_at, created_at, updated_at, created_by_admin_id) FROM stdin;
\.


--
-- Data for Name: platform_audit_log; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_audit_log (id, actor_user_id, tenant_id, action, target_type, target_id, metadata, ip, user_agent, created_at) FROM stdin;
\.


--
-- Data for Name: platform_company_profiles; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_company_profiles (id, tenant_id, legal_name, address_street, address_city, address_region, address_postal, address_country, usdot_number, mc_number, cvor_number, operator_license, setup_completed_at, created_at, updated_at, hst_number, w9_storage_key, w9_original_filename, company_phone, company_email) FROM stdin;
\.


--
-- Data for Name: platform_extraction_sanitized_patterns; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_extraction_sanitized_patterns (id, created_at, updated_at, is_active, broker_family_key, field_path, source_label_pattern, source_section_pattern, value_shape_class, section_role, positive_count, negative_count, confidence, maturity, notes) FROM stdin;
\.


--
-- Data for Name: platform_gmail_mailbox_index; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_gmail_mailbox_index (id, tenant_id, gmail_address_norm, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: platform_login_failure_events; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_login_failure_events (id, created_at, tenant_id, tenant_slug, tenant_auth_mode, reason_code, email_fingerprint, request_id, request_host) FROM stdin;
\.


--
-- Data for Name: platform_login_otp_challenges; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_login_otp_challenges (id, tenant_id, email_norm, created_at, expires_at, password_verified_at, otp_verified_at, session_issued_at) FROM stdin;
\.


--
-- Data for Name: platform_login_password_fail_streaks; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_login_password_fail_streaks (id, tenant_id, email_fingerprint, streak_count, window_started_at, updated_at) FROM stdin;
\.


--
-- Data for Name: platform_login_unlock_step_up_pending; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_login_unlock_step_up_pending (id, tenant_id, email_fingerprint, created_at) FROM stdin;
\.


--
-- Data for Name: platform_onboarding_payloads; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_onboarding_payloads (id, tenant_id, payload_json, expires_at, consumed_at, created_at, status, updated_at, public_id, normalized_email, normalized_slug) FROM stdin;
\.


--
-- Data for Name: platform_otp_tokens; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_otp_tokens (id, purpose, email, user_id, otp_hash, expires_at, consumed_at, request_ip, user_agent, created_at, onboarding_payload_id, superseded_at, failed_attempts, tenant_id, login_challenge_id) FROM stdin;
\.


--
-- Data for Name: platform_owner_profiles; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_owner_profiles (id, first_name, last_name, email, email_normalized, phone, email_verified_at, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: platform_security_events; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_security_events (id, event_type, email, user_id, tenant_id, ip, user_agent, metadata, created_at) FROM stdin;
54	signup_attempt	mkaamir@gmail.com	\N	\N	172.29.0.4	Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36	{"slug": "demo"}	2026-02-17 04:30:06.097822+00
56	signup_attempt	mkaamir@gmail.com	\N	\N	172.29.0.4	Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36	{"slug": "demo"}	2026-02-18 04:38:49.873005+00
57	signup_attempt	mkaamir@gmail.com	\N	\N	172.29.0.3	Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36	{"slug": "demo"}	2026-02-20 12:53:28.480993+00
58	signup_attempt	mkaamir@gmail.com	\N	\N	172.29.0.3	Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36	{"slug": "demo"}	2026-02-20 13:10:58.956342+00
59	signup_attempt	mkaamir@gmail.com	\N	\N	172.29.0.3	Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36	{"slug": "demo"}	2026-02-20 13:37:44.891064+00
60	signup_attempt	mkaamir@gmail.com	\N	\N	172.29.0.3	Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36	{"slug": "demo"}	2026-02-20 13:54:21.370928+00
61	signup_attempt	mkaamir@gmail.com	\N	\N	172.29.0.3	Mozilla/5.0 (iPhone; CPU iPhone OS 26_1_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/144.0.7559.95 Mobile/15E148 Safari/604.1	{"slug": "demo"}	2026-02-20 22:14:25.793971+00
62	signup_attempt	mkaamir@gmail.com	\N	\N	172.29.0.3	Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36	{"slug": "demo"}	2026-02-22 04:45:10.110798+00
63	signup_attempt	mkaamir@gmail.com	\N	\N	172.29.0.3	Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36	{"slug": "demo"}	2026-02-22 18:27:39.780526+00
64	signup_attempt	mkaamir@gmail.com	\N	\N	172.29.0.4	Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36	{"slug": "demo"}	2026-03-05 06:53:33.101565+00
65	signup_attempt	existing@example.com	\N	\N	172.29.0.1	curl/8.14.1	{"slug": "race-test"}	2026-03-06 06:04:15.29435+00
66	signup_attempt	mkaamir@gmail.com	\N	\N	172.29.0.1	curl/8.14.1	{"slug": "race-test-a"}	2026-03-06 06:12:17.39438+00
67	signup_attempt	existing-user@example.com	\N	\N	172.29.0.1	curl/8.14.1	{"slug": "shadow-slug"}	2026-03-06 06:24:00.243038+00
71	signup_attempt	beartest_298fff39@example.com	\N	\N	testclient	testclient	{"slug": "beartest-298fff39"}	2026-03-23 23:27:01.133617+00
72	signup_attempt	info@iklogistic.com	\N	\N	172.29.0.4	Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36	{"slug": "ikl"}	2026-03-24 14:20:32.202391+00
73	signup_attempt	e2e.66283f003f98@example.com	\N	\N	172.29.0.1	curl/8.14.1	{"slug": "e2eotp360c31d7"}	2026-03-24 14:52:50.961191+00
74	signup_attempt	e2e.955d18885e04@example.com	\N	\N	172.29.0.1	curl/8.14.1	{"slug": "e2eotp2d0c62ac"}	2026-03-24 14:58:32.096305+00
79	signup_attempt	pauth_75679b8e@example.com	\N	\N	testclient	testclient	{"slug": "pauth-75679b8e"}	2026-03-25 21:21:38.645797+00
80	signup_attempt	preset_b13922f3@example.com	\N	\N	testclient	testclient	{"slug": "preset-b13922f3"}	2026-03-25 21:21:39.459629+00
81	signup_attempt	pauth_23987cb6@example.com	\N	\N	testclient	testclient	{"slug": "pauth-23987cb6"}	2026-03-25 21:21:48.785599+00
82	signup_attempt	preset_fb11ff74@example.com	\N	\N	testclient	testclient	{"slug": "preset-fb11ff74"}	2026-03-25 21:21:49.719239+00
83	signup_attempt	pauth_4fc8a8b5@example.com	\N	\N	testclient	testclient	{"slug": "pauth-4fc8a8b5"}	2026-03-26 20:28:55.721308+00
84	signup_attempt	preset_ff38c31c@example.com	\N	\N	testclient	testclient	{"slug": "preset-ff38c31c"}	2026-03-26 20:28:56.930873+00
85	signup_attempt	flowtest_027668f8@example.com	\N	\N	testclient	testclient	{"slug": "flowtest-027668f8"}	2026-03-26 20:29:37.98539+00
86	signup_attempt	pauth_83e00813@example.com	\N	\N	testclient	testclient	{"slug": "pauth-83e00813"}	2026-03-26 20:36:21.338285+00
87	signup_attempt	preset_2bcd54f5@example.com	\N	\N	testclient	testclient	{"slug": "preset-2bcd54f5"}	2026-03-26 20:36:22.343373+00
88	signup_attempt	flowtest_e3505d5e@example.com	\N	\N	testclient	testclient	{"slug": "flowtest-e3505d5e"}	2026-03-26 20:36:23.500437+00
89	signup_attempt	beartest_197e36c4@example.com	\N	\N	testclient	testclient	{"slug": "beartest-197e36c4"}	2026-03-26 20:36:23.840793+00
90	signup_attempt	pauth_764e3d98@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "pauth-764e3d98"}	2026-03-26 20:38:06.152191+00
91	signup_attempt	beartest_1ab69da9@example.com	\N	\N	testclient	testclient	{"slug": "beartest-1ab69da9"}	2026-03-26 20:38:18.196996+00
92	signup_attempt	pauth_132db95e@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "pauth-132db95e"}	2026-03-26 20:41:09.021577+00
93	signup_attempt	beartest_ddf9ffb5@example.com	\N	\N	testclient	testclient	{"slug": "beartest-ddf9ffb5"}	2026-03-26 20:41:20.151268+00
94	signup_attempt	pauth_57d25ae5@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "pauth-57d25ae5"}	2026-03-26 20:42:35.949716+00
95	signup_attempt	beartest_45dc4602@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "beartest-45dc4602"}	2026-03-26 20:42:46.284575+00
96	signup_attempt	flowtest_3cb8dd02@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "flowtest-3cb8dd02"}	2026-03-26 20:43:05.324278+00
97	signup_attempt	pauth_6431e997@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "pauth-6431e997"}	2026-03-26 20:43:55.066077+00
51	signup_attempt	mkaamir@gmail.com	\N	\N	172.29.0.4	Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36	{"slug": "demo"}	2026-02-17 00:07:53.275894+00
98	signup_attempt	preset_06d4c0ae@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "preset-06d4c0ae"}	2026-03-26 20:44:00.996888+00
99	signup_attempt	flowtest_96a22746@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "flowtest-96a22746"}	2026-03-26 20:44:07.314138+00
100	signup_attempt	beartest_de5a1b30@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "beartest-de5a1b30"}	2026-03-26 20:44:11.640889+00
101	signup_attempt	pauth_a43fe37b@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "pauth-a43fe37b"}	2026-03-26 20:45:02.771939+00
102	signup_attempt	preset_0a7dc6d6@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "preset-0a7dc6d6"}	2026-03-26 20:45:10.278856+00
103	signup_attempt	flowtest_f56cae71@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "flowtest-f56cae71"}	2026-03-26 20:45:16.397314+00
104	signup_attempt	beartest_085a72a4@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "beartest-085a72a4"}	2026-03-26 20:45:20.850972+00
105	signup_attempt	lfaudit_640a0b1f@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lfaudit-640a0b1f"}	2026-03-26 21:39:41.804852+00
106	signup_attempt	lfaudit_eb047fa2@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lfaudit-eb047fa2"}	2026-03-26 21:40:02.35673+00
107	signup_attempt	lfaudit_f4f3b531@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lfaudit-f4f3b531"}	2026-03-26 21:40:38.562509+00
108	signup_attempt	pauth_e0310659@example.com	\N	\N	testclient	testclient	{"slug": "pauth-e0310659"}	2026-03-26 22:02:46.857967+00
109	signup_attempt	smokef454267d@example.com	\N	\N	172.29.0.1	curl/8.14.1	{"slug": "smokef454267d"}	2026-03-26 22:03:10.340702+00
110	signup_attempt	lfaud_f8b0dc62@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lfaud-f8b0dc62"}	2026-03-30 05:06:12.208876+00
111	signup_attempt	lfghost_940904f1@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lfghost-940904f1"}	2026-03-30 05:06:18.01132+00
112	signup_attempt	lpab_01ecc294@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lpab-01ecc294"}	2026-03-30 05:13:40.773899+00
113	signup_attempt	lpab2_30c0ce3a@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lpab2-30c0ce3a"}	2026-03-30 05:13:47.123666+00
114	signup_attempt	lpab3_7153d8f1@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lpab3-7153d8f1"}	2026-03-30 05:13:52.368713+00
115	signup_attempt	lfaud_6ad5c184@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lfaud-6ad5c184"}	2026-03-30 05:13:57.210862+00
116	signup_attempt	lfghost_ce6047f0@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lfghost-ce6047f0"}	2026-03-30 05:14:02.408302+00
117	signup_attempt	lsu_d03dfdac@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lsu-d03dfdac"}	2026-03-30 05:40:57.767606+00
118	signup_attempt	lsu2_ddaefb6f@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lsu2-ddaefb6f"}	2026-03-30 05:41:05.809709+00
119	signup_attempt	lsu_2ab4714f@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lsu-2ab4714f"}	2026-03-30 05:42:50.355276+00
120	signup_attempt	lsu2_b0e8ddf8@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lsu2-b0e8ddf8"}	2026-03-30 05:42:56.002513+00
124	signup_attempt	lc_692f8b1e@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc-692f8b1e"}	2026-03-30 05:52:44.577212+00
125	signup_attempt	lc2_c40a4a2c@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc2-c40a4a2c"}	2026-03-30 05:52:51.405919+00
126	signup_attempt	lc3_2121ca4e@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc3-2121ca4e"}	2026-03-30 05:52:57.338579+00
127	signup_attempt	smoke_adm_1449a0d6@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-adm-1449a0d6"}	2026-03-31 04:47:01.634657+00
128	signup_attempt	smoke_pu_d469fe9c@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-pu-d469fe9c"}	2026-03-31 04:47:08.385429+00
129	signup_attempt	smoke_pub_e5aefa36@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-pub-e5aefa36"}	2026-03-31 04:47:14.052663+00
130	signup_attempt	smoke_ok_9d8dbcd8@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-ok-9d8dbcd8"}	2026-03-31 04:47:18.28147+00
131	signup_attempt	smoke_wp_9d0153a0@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-wp-9d0153a0"}	2026-03-31 04:47:22.782969+00
132	signup_attempt	smoke_ts_0e456acf@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-ts-0e456acf"}	2026-03-31 04:47:27.374248+00
133	signup_attempt	smoke_cfg_95755783@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-cfg-95755783"}	2026-03-31 04:47:32.504904+00
134	signup_attempt	smoke_rl_6322eee7@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-rl-6322eee7"}	2026-03-31 04:47:37.374494+00
135	signup_attempt	smoke_clr_b582e0a9@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-clr-b582e0a9"}	2026-03-31 04:47:42.511349+00
136	signup_attempt	smoke_tr_8c74ccce@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-tr-8c74ccce"}	2026-03-31 04:47:46.84323+00
137	signup_attempt	smoke_adm_6e499711@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-adm-6e499711"}	2026-03-31 04:48:08.985918+00
138	signup_attempt	smoke_pu_dfc09f6a@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-pu-dfc09f6a"}	2026-03-31 04:48:14.519783+00
139	signup_attempt	smoke_pub_5801abe9@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-pub-5801abe9"}	2026-03-31 04:48:21.100421+00
140	signup_attempt	smoke_ok_d2b4d216@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-ok-d2b4d216"}	2026-03-31 04:48:25.573221+00
141	signup_attempt	smoke_wp_2d73a6d5@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-wp-2d73a6d5"}	2026-03-31 04:48:30.007526+00
142	signup_attempt	smoke_ts_a2d9ce5b@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-ts-a2d9ce5b"}	2026-03-31 04:48:34.857757+00
143	signup_attempt	smoke_cfg_38a4c50d@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-cfg-38a4c50d"}	2026-03-31 04:48:40.113732+00
144	signup_attempt	smoke_rl_c42a04bf@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-rl-c42a04bf"}	2026-03-31 04:48:45.293578+00
145	signup_attempt	smoke_clr_cc09c90f@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-clr-cc09c90f"}	2026-03-31 04:48:50.854397+00
146	signup_attempt	smoke_tr_c709cbc5@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-tr-c709cbc5"}	2026-03-31 04:48:55.144704+00
147	signup_attempt	smoke_pub_78bc8921@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-pub-78bc8921"}	2026-04-01 16:40:06.570117+00
148	signup_attempt	smoke_ok_084b8580@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-ok-084b8580"}	2026-04-01 16:40:11.815777+00
149	signup_attempt	smoke_wp_d7983130@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-wp-d7983130"}	2026-04-01 16:40:16.232002+00
150	signup_attempt	smoke_ts_f0889231@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-ts-f0889231"}	2026-04-01 16:40:20.919473+00
151	signup_attempt	smoke_cfg_c9c4b8fb@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-cfg-c9c4b8fb"}	2026-04-01 16:40:25.957804+00
152	signup_attempt	smoke_rl_6b8019a6@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-rl-6b8019a6"}	2026-04-01 16:40:31.051821+00
153	signup_attempt	smoke_clr_52018b78@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-clr-52018b78"}	2026-04-01 16:40:36.231886+00
154	signup_attempt	smoke_tr_c264bb9a@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-tr-c264bb9a"}	2026-04-01 16:40:40.282609+00
155	signup_attempt	smoke_adm_d5eacd41@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-adm-d5eacd41"}	2026-04-01 16:40:45.682533+00
156	signup_attempt	smoke_pu_4e323682@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-pu-4e323682"}	2026-04-01 16:40:50.579351+00
157	signup_attempt	e2e1775884511@e2etest.example	\N	\N	172.29.0.3	curl/8.14.1	{"slug": "e2e1775884511"}	2026-04-11 05:15:13.908153+00
158	signup_attempt	idar_owner_d8e6cd72@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-adm-d8e6cd72"}	2026-08-30 04:01:57.885771+00
159	signup_attempt	idar_sub_f55be8f4@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-sub-f55be8f4"}	2026-08-30 04:01:59.879668+00
160	signup_attempt	idar_multi_cae75274@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-mta-cae75274"}	2026-08-30 04:02:03.935765+00
161	signup_attempt	idar_mixown_d5918443@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-mix-d5918443"}	2026-08-30 04:02:05.331996+00
162	signup_attempt	idar_plrst_3c35139b@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-plrst-3c35139b"}	2026-08-30 04:02:08.251296+00
163	signup_attempt	idar_aug_edb10f2d@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-aug-edb10f2d"}	2026-08-30 04:02:11.860985+00
164	signup_attempt	idar_sub_1f6e4fe4@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-sub-1f6e4fe4"}	2026-08-30 04:02:21.794345+00
165	signup_attempt	idar_owner_dc976068@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-adm-dc976068"}	2026-08-30 04:02:44.687344+00
166	signup_attempt	idar_sub_453d3ac4@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-sub-453d3ac4"}	2026-08-30 04:02:51.326387+00
167	signup_attempt	idar_multi_7c24127c@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-mta-7c24127c"}	2026-08-30 04:02:57.97844+00
168	signup_attempt	idar_mixown_10933da9@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-mix-10933da9"}	2026-08-30 04:03:05.971031+00
169	signup_attempt	idar_plrst_383b5433@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-plrst-383b5433"}	2026-08-30 04:03:12.384469+00
170	signup_attempt	idar_aug_057343b1@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-aug-057343b1"}	2026-08-30 04:03:18.593325+00
171	signup_attempt	idar_sub_aa2bc8c0@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-sub-aa2bc8c0"}	2026-08-30 04:03:41.126397+00
172	signup_attempt	idar_sub_61209474@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-sub-61209474"}	2026-08-30 04:04:02.928438+00
173	signup_attempt	idar_sub_d2a08e5d@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-sub-d2a08e5d"}	2026-08-30 04:04:25.337787+00
174	signup_attempt	idar_owner_266d7359@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-adm-266d7359"}	2026-08-30 04:05:15.180867+00
177	signup_attempt	idar_sub_8079b85a@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-sub-8079b85a"}	2026-08-30 04:05:23.976359+00
179	login_success	\N	\N	158	\N	\N	{"request_id": null, "request_host": "idar-nomap-982baca9.truckerp.me", "identity_type": "tenant", "legacy_detail": null, "safe_user_ref": "056dac9fed427f67", "auth_authority": "tenant", "session_version": 1, "identity_link_type": null}	2026-08-30 04:05:38.878023+00
180	signup_attempt	idar_multi_cb1684bd@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-mta-cb1684bd"}	2026-08-30 04:05:39.317911+00
182	login_success	\N	3580a61e-bba1-468c-9f16-a62d3cc57393	160	\N	\N	{"request_id": null, "request_host": "idar-mtb-cb1684bd.truckerp.me", "identity_type": "platform", "legacy_detail": null, "safe_user_ref": "bfdbc90dc1d77e10", "auth_authority": "platform", "session_version": 1, "identity_link_type": "PLATFORM_MEMBER"}	2026-08-30 04:05:52.796937+00
183	signup_attempt	idar_mixown_ee8d8a20@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-mix-ee8d8a20"}	2026-08-30 04:05:52.895142+00
217	signup_attempt	smoke_rl_1013bd5e@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-rl-1013bd5e"}	2026-09-17 05:47:37.641166+00
188	signup_attempt	idar_plrst_b1c732fb@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-plrst-b1c732fb"}	2026-08-30 04:06:11.411589+00
189	login_success	\N	8b99beab-219e-4108-9222-709544ac42b9	164	\N	\N	{"request_id": null, "request_host": "idar-leg-6bdd1df8.truckerp.me", "identity_type": "platform", "legacy_detail": "legacy_platform_mode_platform_password", "safe_user_ref": "39b16530b747ba8a", "auth_authority": "platform", "session_version": 1, "identity_link_type": "LEGACY_COMPAT"}	2026-08-30 04:06:24.240414+00
190	login_success	\N	\N	165	\N	\N	{"request_id": null, "request_host": "idar-iso-a-8d598dd7.truckerp.me", "identity_type": "tenant", "legacy_detail": null, "safe_user_ref": "056dac9fed427f67", "auth_authority": "tenant", "session_version": 1, "identity_link_type": null}	2026-08-30 04:06:36.175202+00
191	signup_attempt	idar_aug_101cf75c@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-aug-101cf75c"}	2026-08-30 04:06:36.276962+00
193	signup_attempt	idar_plrst_3bb85a8e@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-plrst-3bb85a8e"}	2026-08-30 04:07:18.746746+00
194	signup_attempt	idar_owner_e1eba598@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-adm-e1eba598"}	2026-08-30 04:07:44.466718+00
197	signup_attempt	idar_sub_dbac0f80@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-sub-dbac0f80"}	2026-08-30 04:07:52.919043+00
199	login_success	\N	\N	172	\N	\N	{"request_id": null, "request_host": "idar-nomap-fa337afc.truckerp.me", "identity_type": "tenant", "legacy_detail": null, "safe_user_ref": "056dac9fed427f67", "auth_authority": "tenant", "session_version": 1, "identity_link_type": null}	2026-08-30 04:08:07.960902+00
200	signup_attempt	idar_multi_94f66d46@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-mta-94f66d46"}	2026-08-30 04:08:08.338105+00
202	login_success	\N	df03d436-2515-4aad-b5fb-b8bac7cbd4f9	174	\N	\N	{"request_id": null, "request_host": "idar-mtb-94f66d46.truckerp.me", "identity_type": "platform", "legacy_detail": null, "safe_user_ref": "55beeefcf3212d98", "auth_authority": "platform", "session_version": 1, "identity_link_type": "PLATFORM_MEMBER"}	2026-08-30 04:08:27.13814+00
203	signup_attempt	idar_mixown_f0210a60@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-mix-f0210a60"}	2026-08-30 04:08:27.70809+00
208	signup_attempt	idar_plrst_810b1822@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-plrst-810b1822"}	2026-08-30 04:08:53.722816+00
209	password_credential_change	\N	07df463b-f4ab-4f79-86d2-8e339fd8970f	\N	\N	\N	{"operation": "reset_password", "request_id": null, "request_host": "idar-plrst-810b1822.truckerp.me", "identity_type": "platform", "legacy_detail": null, "safe_user_ref": "f148a2294c79564d", "auth_authority": "platform", "identity_link_type": null}	2026-08-30 04:09:00.538765+00
210	login_success	\N	c3701e14-b38c-4e4a-8235-9cda6c66b363	178	\N	\N	{"request_id": null, "request_host": "idar-leg-ec6cd332.truckerp.me", "identity_type": "platform", "legacy_detail": "legacy_platform_mode_platform_password", "safe_user_ref": "cd19e23654264b20", "auth_authority": "platform", "session_version": 1, "identity_link_type": "LEGACY_COMPAT"}	2026-08-30 04:09:08.761295+00
211	signup_attempt	idar_aug_28d52cd8@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "idar-aug-28d52cd8"}	2026-08-30 04:09:22.103901+00
212	signup_attempt	smoke_pub_c7ac62f0@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-pub-c7ac62f0"}	2026-09-17 05:46:59.59947+00
213	signup_attempt	smoke_ok_524f50e5@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-ok-524f50e5"}	2026-09-17 05:47:08.333116+00
214	signup_attempt	smoke_wp_00ddbcd9@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-wp-00ddbcd9"}	2026-09-17 05:47:15.794507+00
215	signup_attempt	smoke_ts_0b8a0d82@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-ts-0b8a0d82"}	2026-09-17 05:47:22.889539+00
216	signup_attempt	smoke_cfg_5710c4a4@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-cfg-5710c4a4"}	2026-09-17 05:47:30.797614+00
218	signup_attempt	smoke_clr_48ec0fb6@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-clr-48ec0fb6"}	2026-09-17 05:47:45.252314+00
219	signup_attempt	smoke_tr_e0b82b54@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-tr-e0b82b54"}	2026-09-17 05:47:51.586213+00
220	signup_attempt	lc_3cdaf386@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc-3cdaf386"}	2026-09-17 05:47:59.004668+00
221	signup_attempt	lc2_5ff32679@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc2-5ff32679"}	2026-09-17 05:48:06.557702+00
222	signup_attempt	lc4_d7fd9c32@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc4-d7fd9c32"}	2026-09-17 05:48:12.189674+00
223	signup_attempt	lc3_12f00ef4@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc3-12f00ef4"}	2026-09-17 05:48:17.683989+00
224	signup_attempt	lc_unl_6686819a@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc-unl-6686819a"}	2026-09-17 05:48:23.289747+00
225	signup_attempt	lc_b8663d4c@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc-b8663d4c"}	2026-09-17 05:48:43.593291+00
226	signup_attempt	lc_15776d1d@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc-15776d1d"}	2026-09-17 05:49:00.059746+00
227	signup_attempt	lc2_433bb7f4@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc2-433bb7f4"}	2026-09-17 05:49:07.424957+00
228	signup_attempt	lc4_e4c76f6f@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc4-e4c76f6f"}	2026-09-17 05:49:14.615926+00
229	signup_attempt	lc3_a231998a@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc3-a231998a"}	2026-09-17 05:49:21.374821+00
230	signup_attempt	lc_unl_c2ff06ec@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "lc-unl-c2ff06ec"}	2026-09-17 05:49:26.968496+00
231	signup_attempt	smoke_pub_4eb02eeb@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-pub-4eb02eeb"}	2026-09-17 05:49:33.551228+00
232	signup_attempt	smoke_ok_5d603465@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-ok-5d603465"}	2026-09-17 05:49:38.89361+00
233	signup_attempt	smoke_wp_bc497209@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-wp-bc497209"}	2026-09-17 05:49:44.572954+00
234	signup_attempt	smoke_ts_a4a14d0f@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-ts-a4a14d0f"}	2026-09-17 05:49:49.971552+00
235	signup_attempt	smoke_cfg_bfa89bd3@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-cfg-bfa89bd3"}	2026-09-17 05:49:55.620487+00
236	signup_attempt	smoke_rl_d733204d@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-rl-d733204d"}	2026-09-17 05:50:01.336844+00
237	signup_attempt	smoke_clr_6213d568@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-clr-6213d568"}	2026-09-17 05:50:09.549267+00
238	signup_attempt	smoke_tr_2ba6da18@example.com	\N	\N	127.0.0.1	python-httpx/0.28.1	{"slug": "smoke-tr-2ba6da18"}	2026-09-17 05:50:15.3082+00
239	signup_attempt	transportationhual@gmail.com	\N	\N	172.29.0.4	Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36	{"slug": "transportaion"}	2026-11-04 21:53:22.331264+00
\.


--
-- Data for Name: platform_subscriptions; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_subscriptions (id, tenant_id, plan, status, trial_ends_at, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: platform_tenant_members; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_tenant_members (id, tenant_id, platform_user_id, role, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: platform_tenant_user_map; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_tenant_user_map (id, platform_user_id, tenant_id, tenant_user_id, created_at, identity_link_type) FROM stdin;
\.


--
-- Data for Name: platform_tenants; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_tenants (id, name, slug, status, plan, modules_enabled, privacy_mode, audit_visibility_mode, email_provider_type, email_last_tested_at, email_last_test_result, db_host, db_port, db_name, db_user, ssl_mode, provisioning_mode, db_status, db_last_error, created_at, updated_at, db_last_error_at, provisioned_at, base_currency, timezone, country_code, billing_status, billing_provider, signup_attempt_id, provision_started_at, provision_error, created_from_claim_id, tenant_auth_mode, broker_auto_create_from_global, person_setup_ui_mode, doc_request_link_expiry_days, owner_profile_id) FROM stdin;
\.


--
-- Data for Name: platform_users; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_users (id, email, first_name, last_name, phone, password_hash, is_email_verified, status, verification_token_hash, verification_token_expires_at, created_at, updated_at, session_version, password_reset_token_hash, password_reset_expires_at, username, theme) FROM stdin;
\.


--
-- Data for Name: platform_workspace_claims; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_workspace_claims (id, slug, email, state, step, expires_at, created_at, updated_at, first_name, last_name, company_name, country_code, phone, plan, otp_last_sent_at, otp_send_count, last_slug_change_at, last_retry_provision_at, idempotency_key_last, last_error) FROM stdin;
\.


--
-- Data for Name: platform_workspace_intake_requests; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.platform_workspace_intake_requests (id, first_name, last_name, email, phone_number, selected_package_code, status, intake_token_hash, expires_at, consumed_at, continuation_token_hash, continuation_expires_at, client_ip_hash, user_agent_hash, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: reserved_slugs; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.reserved_slugs (id, slug, created_at) FROM stdin;
\.


--
-- Data for Name: signup_attempts; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.signup_attempts (id, email, first_name, last_name, company_name, slug_requested, country_code, phone, plan, state, otp_last_sent_at, otp_send_count, idempotency_key_last, expires_at, created_at, updated_at, last_slug_change_at, last_retry_provision_at) FROM stdin;
db881cab-1780-4c14-8491-9131aa0d4408	mkaamir@gmail.com	Mohammad	Khokhar	11036696	erp	CA	mkaamir@gmail.com	trial	PROVISIONED	2026-01-31 03:08:36.767176+00	1	ef4daf1f-603b-40b4-8c1b-4963a472fada	2026-02-01 03:08:37.078939+00	2026-01-31 03:08:37.155897+00	2026-01-31 03:09:15.69122+00	\N	\N
\.


--
-- Data for Name: signup_otp_tokens; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.signup_otp_tokens (id, attempt_id, email, code_hash, expires_at, used_at, send_count, last_sent_at, locked_until, failed_attempts, created_at, claim_id) FROM stdin;
\.


--
-- Data for Name: slug_reservations; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.slug_reservations (id, slug, attempt_id, email, status, reserved_until, created_at, updated_at, claim_id) FROM stdin;
\.


--
-- Data for Name: tenant_integration_secrets; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.tenant_integration_secrets (id, tenant_id, integration_type, provider, credential_ref, encrypted_payload, key_version, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: tenant_memberships; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.tenant_memberships (id, user_id, tenant_id, status, joined_at, is_break_glass_owner) FROM stdin;
\.


--
-- Data for Name: user_invites; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.user_invites (id, token_hash, user_id, tenant_id, inviter_user_id, expires_at, consumed_at, created_at) FROM stdin;
\.


--
-- Name: global_booking_broker_aliases_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.global_booking_broker_aliases_id_seq', 4, true);


--
-- Name: global_booking_broker_audit_events_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.global_booking_broker_audit_events_id_seq', 15, true);


--
-- Name: global_booking_broker_domains_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.global_booking_broker_domains_id_seq', 42, true);


--
-- Name: global_booking_broker_duplicate_candidates_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.global_booking_broker_duplicate_candidates_id_seq', 21, true);


--
-- Name: global_booking_broker_known_senders_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.global_booking_broker_known_senders_id_seq', 118, true);


--
-- Name: global_booking_broker_merge_previews_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.global_booking_broker_merge_previews_id_seq', 14, true);


--
-- Name: global_booking_brokers_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.global_booking_brokers_id_seq', 75, true);


--
-- Name: onboarding_token_lookup_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.onboarding_token_lookup_id_seq', 66, true);


--
-- Name: plan_features_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.plan_features_id_seq', 1, false);


--
-- Name: plans_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.plans_id_seq', 1, false);


--
-- Name: platform_admins_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_admins_id_seq', 1, false);


--
-- Name: platform_audit_log_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_audit_log_id_seq', 1, false);


--
-- Name: platform_company_profiles_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_company_profiles_id_seq', 10, true);


--
-- Name: platform_extraction_sanitized_patterns_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_extraction_sanitized_patterns_id_seq', 1, false);


--
-- Name: platform_gmail_mailbox_index_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_gmail_mailbox_index_id_seq', 4, true);


--
-- Name: platform_login_failure_events_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_login_failure_events_id_seq', 197, true);


--
-- Name: platform_login_password_fail_streaks_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_login_password_fail_streaks_id_seq', 65, true);


--
-- Name: platform_login_unlock_step_up_pending_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_login_unlock_step_up_pending_id_seq', 13, true);


--
-- Name: platform_onboarding_payloads_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_onboarding_payloads_id_seq', 166, true);


--
-- Name: platform_otp_tokens_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_otp_tokens_id_seq', 212, true);


--
-- Name: platform_security_events_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_security_events_id_seq', 240, true);


--
-- Name: platform_subscriptions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_subscriptions_id_seq', 185, true);


--
-- Name: platform_tenant_members_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_tenant_members_id_seq', 780, true);


--
-- Name: platform_tenant_user_map_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_tenant_user_map_id_seq', 126, true);


--
-- Name: platform_tenants_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.platform_tenants_id_seq', 491, true);


--
-- Name: reserved_slugs_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.reserved_slugs_id_seq', 1, false);


--
-- Name: signup_otp_tokens_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.signup_otp_tokens_id_seq', 13, true);


--
-- Name: slug_reservations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.slug_reservations_id_seq', 6, true);


--
-- Name: tenant_integration_secrets_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.tenant_integration_secrets_id_seq', 25, true);


--
-- Name: tenant_memberships_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.tenant_memberships_id_seq', 755, true);


--
-- Name: user_invites_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.user_invites_id_seq', 19, true);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: global_booking_broker_aliases global_booking_broker_aliases_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_aliases
    ADD CONSTRAINT global_booking_broker_aliases_pkey PRIMARY KEY (id);


--
-- Name: global_booking_broker_audit_events global_booking_broker_audit_events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_audit_events
    ADD CONSTRAINT global_booking_broker_audit_events_pkey PRIMARY KEY (id);


--
-- Name: global_booking_broker_domains global_booking_broker_domains_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_domains
    ADD CONSTRAINT global_booking_broker_domains_pkey PRIMARY KEY (id);


--
-- Name: global_booking_broker_duplicate_candidates global_booking_broker_duplicate_candidates_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_duplicate_candidates
    ADD CONSTRAINT global_booking_broker_duplicate_candidates_pkey PRIMARY KEY (id);


--
-- Name: global_booking_broker_known_senders global_booking_broker_known_senders_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_known_senders
    ADD CONSTRAINT global_booking_broker_known_senders_pkey PRIMARY KEY (id);


--
-- Name: global_booking_broker_merge_previews global_booking_broker_merge_previews_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_merge_previews
    ADD CONSTRAINT global_booking_broker_merge_previews_pkey PRIMARY KEY (id);


--
-- Name: global_booking_brokers global_booking_brokers_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_brokers
    ADD CONSTRAINT global_booking_brokers_pkey PRIMARY KEY (id);


--
-- Name: onboarding_token_lookup onboarding_token_lookup_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.onboarding_token_lookup
    ADD CONSTRAINT onboarding_token_lookup_pkey PRIMARY KEY (id);


--
-- Name: plan_features plan_features_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.plan_features
    ADD CONSTRAINT plan_features_pkey PRIMARY KEY (id);


--
-- Name: plans plans_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.plans
    ADD CONSTRAINT plans_pkey PRIMARY KEY (id);


--
-- Name: platform_admins platform_admins_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_admins
    ADD CONSTRAINT platform_admins_pkey PRIMARY KEY (id);


--
-- Name: platform_audit_log platform_audit_log_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_audit_log
    ADD CONSTRAINT platform_audit_log_pkey PRIMARY KEY (id);


--
-- Name: platform_company_profiles platform_company_profiles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_company_profiles
    ADD CONSTRAINT platform_company_profiles_pkey PRIMARY KEY (id);


--
-- Name: platform_company_profiles platform_company_profiles_tenant_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_company_profiles
    ADD CONSTRAINT platform_company_profiles_tenant_id_key UNIQUE (tenant_id);


--
-- Name: platform_extraction_sanitized_patterns platform_extraction_sanitized_patterns_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_extraction_sanitized_patterns
    ADD CONSTRAINT platform_extraction_sanitized_patterns_pkey PRIMARY KEY (id);


--
-- Name: platform_gmail_mailbox_index platform_gmail_mailbox_index_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_gmail_mailbox_index
    ADD CONSTRAINT platform_gmail_mailbox_index_pkey PRIMARY KEY (id);


--
-- Name: platform_login_failure_events platform_login_failure_events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_login_failure_events
    ADD CONSTRAINT platform_login_failure_events_pkey PRIMARY KEY (id);


--
-- Name: platform_login_otp_challenges platform_login_otp_challenges_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_login_otp_challenges
    ADD CONSTRAINT platform_login_otp_challenges_pkey PRIMARY KEY (id);


--
-- Name: platform_login_password_fail_streaks platform_login_password_fail_streaks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_login_password_fail_streaks
    ADD CONSTRAINT platform_login_password_fail_streaks_pkey PRIMARY KEY (id);


--
-- Name: platform_login_unlock_step_up_pending platform_login_unlock_step_up_pending_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_login_unlock_step_up_pending
    ADD CONSTRAINT platform_login_unlock_step_up_pending_pkey PRIMARY KEY (id);


--
-- Name: platform_onboarding_payloads platform_onboarding_payloads_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_onboarding_payloads
    ADD CONSTRAINT platform_onboarding_payloads_pkey PRIMARY KEY (id);


--
-- Name: platform_otp_tokens platform_otp_tokens_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_otp_tokens
    ADD CONSTRAINT platform_otp_tokens_pkey PRIMARY KEY (id);


--
-- Name: platform_owner_profiles platform_owner_profiles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_owner_profiles
    ADD CONSTRAINT platform_owner_profiles_pkey PRIMARY KEY (id);


--
-- Name: platform_security_events platform_security_events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_security_events
    ADD CONSTRAINT platform_security_events_pkey PRIMARY KEY (id);


--
-- Name: platform_subscriptions platform_subscriptions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_subscriptions
    ADD CONSTRAINT platform_subscriptions_pkey PRIMARY KEY (id);


--
-- Name: platform_tenant_members platform_tenant_members_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenant_members
    ADD CONSTRAINT platform_tenant_members_pkey PRIMARY KEY (id);


--
-- Name: platform_tenant_user_map platform_tenant_user_map_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenant_user_map
    ADD CONSTRAINT platform_tenant_user_map_pkey PRIMARY KEY (id);


--
-- Name: platform_tenants platform_tenants_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenants
    ADD CONSTRAINT platform_tenants_pkey PRIMARY KEY (id);


--
-- Name: platform_users platform_users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_users
    ADD CONSTRAINT platform_users_pkey PRIMARY KEY (id);


--
-- Name: platform_workspace_claims platform_workspace_claims_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_workspace_claims
    ADD CONSTRAINT platform_workspace_claims_pkey PRIMARY KEY (id);


--
-- Name: platform_workspace_intake_requests platform_workspace_intake_requests_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_workspace_intake_requests
    ADD CONSTRAINT platform_workspace_intake_requests_pkey PRIMARY KEY (id);


--
-- Name: reserved_slugs reserved_slugs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reserved_slugs
    ADD CONSTRAINT reserved_slugs_pkey PRIMARY KEY (id);


--
-- Name: reserved_slugs reserved_slugs_slug_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reserved_slugs
    ADD CONSTRAINT reserved_slugs_slug_key UNIQUE (slug);


--
-- Name: signup_attempts signup_attempts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.signup_attempts
    ADD CONSTRAINT signup_attempts_pkey PRIMARY KEY (id);


--
-- Name: signup_otp_tokens signup_otp_tokens_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.signup_otp_tokens
    ADD CONSTRAINT signup_otp_tokens_pkey PRIMARY KEY (id);


--
-- Name: slug_reservations slug_reservations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.slug_reservations
    ADD CONSTRAINT slug_reservations_pkey PRIMARY KEY (id);


--
-- Name: tenant_integration_secrets tenant_integration_secrets_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tenant_integration_secrets
    ADD CONSTRAINT tenant_integration_secrets_pkey PRIMARY KEY (id);


--
-- Name: tenant_memberships tenant_memberships_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tenant_memberships
    ADD CONSTRAINT tenant_memberships_pkey PRIMARY KEY (id);


--
-- Name: global_booking_broker_duplicate_candidates uq_global_booking_broker_dup_pair; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_duplicate_candidates
    ADD CONSTRAINT uq_global_booking_broker_dup_pair UNIQUE (broker_id_low, broker_id_high);


--
-- Name: plans uq_plans_slug; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.plans
    ADD CONSTRAINT uq_plans_slug UNIQUE (slug);


--
-- Name: platform_gmail_mailbox_index uq_platform_gmail_mailbox_index_norm; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_gmail_mailbox_index
    ADD CONSTRAINT uq_platform_gmail_mailbox_index_norm UNIQUE (gmail_address_norm);


--
-- Name: platform_owner_profiles uq_platform_owner_profiles_email_normalized; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_owner_profiles
    ADD CONSTRAINT uq_platform_owner_profiles_email_normalized UNIQUE (email_normalized);


--
-- Name: platform_tenant_members uq_platform_tenant_member_unique; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenant_members
    ADD CONSTRAINT uq_platform_tenant_member_unique UNIQUE (tenant_id, platform_user_id);


--
-- Name: platform_tenants uq_platform_tenants_slug; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenants
    ADD CONSTRAINT uq_platform_tenants_slug UNIQUE (slug);


--
-- Name: platform_users uq_platform_users_email; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_users
    ADD CONSTRAINT uq_platform_users_email UNIQUE (email);


--
-- Name: platform_workspace_intake_requests uq_platform_workspace_intake_token_hash; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_workspace_intake_requests
    ADD CONSTRAINT uq_platform_workspace_intake_token_hash UNIQUE (intake_token_hash);


--
-- Name: platform_login_password_fail_streaks uq_plpfs_tenant_fp; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_login_password_fail_streaks
    ADD CONSTRAINT uq_plpfs_tenant_fp UNIQUE (tenant_id, email_fingerprint);


--
-- Name: platform_login_unlock_step_up_pending uq_plusup_tenant_fp; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_login_unlock_step_up_pending
    ADD CONSTRAINT uq_plusup_tenant_fp UNIQUE (tenant_id, email_fingerprint);


--
-- Name: platform_tenant_user_map uq_ptum_platform_tenant; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenant_user_map
    ADD CONSTRAINT uq_ptum_platform_tenant UNIQUE (platform_user_id, tenant_id);


--
-- Name: platform_tenant_user_map uq_ptum_tenant_tuser; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenant_user_map
    ADD CONSTRAINT uq_ptum_tenant_tuser UNIQUE (tenant_id, tenant_user_id);


--
-- Name: signup_attempts uq_signup_attempt_email_slug; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.signup_attempts
    ADD CONSTRAINT uq_signup_attempt_email_slug UNIQUE (email, slug_requested);


--
-- Name: slug_reservations uq_slug_reservations_slug; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.slug_reservations
    ADD CONSTRAINT uq_slug_reservations_slug UNIQUE (slug);


--
-- Name: tenant_memberships uq_tenant_memberships_user_tenant; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tenant_memberships
    ADD CONSTRAINT uq_tenant_memberships_user_tenant UNIQUE (user_id, tenant_id);


--
-- Name: user_invites user_invites_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_invites
    ADD CONSTRAINT user_invites_pkey PRIMARY KEY (id);


--
-- Name: ix_gbb_dup_candidates_high; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_gbb_dup_candidates_high ON public.global_booking_broker_duplicate_candidates USING btree (broker_id_high);


--
-- Name: ix_gbb_dup_candidates_low; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_gbb_dup_candidates_low ON public.global_booking_broker_duplicate_candidates USING btree (broker_id_low);


--
-- Name: ix_gbb_dup_candidates_review_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_gbb_dup_candidates_review_status ON public.global_booking_broker_duplicate_candidates USING btree (review_status);


--
-- Name: ix_gbb_merge_previews_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_gbb_merge_previews_created ON public.global_booking_broker_merge_previews USING btree (created_at);


--
-- Name: ix_gbb_merge_previews_hash; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_gbb_merge_previews_hash ON public.global_booking_broker_merge_previews USING btree (preview_hash);


--
-- Name: ix_global_booking_broker_aliases_broker_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_global_booking_broker_aliases_broker_id ON public.global_booking_broker_aliases USING btree (global_broker_id);


--
-- Name: ix_global_booking_broker_audit_events_broker_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_global_booking_broker_audit_events_broker_id ON public.global_booking_broker_audit_events USING btree (global_broker_id);


--
-- Name: ix_global_booking_broker_audit_events_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_global_booking_broker_audit_events_created_at ON public.global_booking_broker_audit_events USING btree (created_at);


--
-- Name: ix_global_booking_broker_domains_broker_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_global_booking_broker_domains_broker_id ON public.global_booking_broker_domains USING btree (global_broker_id);


--
-- Name: ix_global_booking_broker_known_senders_broker_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_global_booking_broker_known_senders_broker_id ON public.global_booking_broker_known_senders USING btree (global_broker_id);


--
-- Name: ix_global_booking_brokers_canonical_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_global_booking_brokers_canonical_status ON public.global_booking_brokers USING btree (canonical_status);


--
-- Name: ix_global_booking_brokers_merged_into; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_global_booking_brokers_merged_into ON public.global_booking_brokers USING btree (merged_into_global_broker_id);


--
-- Name: ix_onboarding_token_lookup_application_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_onboarding_token_lookup_application_id ON public.onboarding_token_lookup USING btree (application_id);


--
-- Name: ix_onboarding_token_lookup_tenant_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_onboarding_token_lookup_tenant_id ON public.onboarding_token_lookup USING btree (tenant_id);


--
-- Name: ix_onboarding_token_lookup_token; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_onboarding_token_lookup_token ON public.onboarding_token_lookup USING btree (token);


--
-- Name: ix_otp_tokens_email_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_otp_tokens_email_created ON public.platform_otp_tokens USING btree (email, created_at);


--
-- Name: ix_otp_tokens_onboarding_payload_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_otp_tokens_onboarding_payload_id ON public.platform_otp_tokens USING btree (onboarding_payload_id);


--
-- Name: ix_pesp_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_pesp_active ON public.platform_extraction_sanitized_patterns USING btree (is_active);


--
-- Name: ix_pesp_broker_family; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_pesp_broker_family ON public.platform_extraction_sanitized_patterns USING btree (broker_family_key);


--
-- Name: ix_pesp_field_path; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_pesp_field_path ON public.platform_extraction_sanitized_patterns USING btree (field_path);


--
-- Name: ix_pesp_maturity; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_pesp_maturity ON public.platform_extraction_sanitized_patterns USING btree (maturity);


--
-- Name: ix_pesp_section_role; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_pesp_section_role ON public.platform_extraction_sanitized_patterns USING btree (section_role);


--
-- Name: ix_pesp_unique_tuples; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_pesp_unique_tuples ON public.platform_extraction_sanitized_patterns USING btree (broker_family_key, field_path, source_label_pattern, source_section_pattern, value_shape_class);


--
-- Name: ix_pesp_value_shape; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_pesp_value_shape ON public.platform_extraction_sanitized_patterns USING btree (value_shape_class);


--
-- Name: ix_platform_admins_created_by_admin_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_admins_created_by_admin_id ON public.platform_admins USING btree (created_by_admin_id);


--
-- Name: ix_platform_admins_email; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_platform_admins_email ON public.platform_admins USING btree (email);


--
-- Name: ix_platform_admins_platform_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_admins_platform_user_id ON public.platform_admins USING btree (platform_user_id);


--
-- Name: ix_platform_gmail_mailbox_index_tenant_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_gmail_mailbox_index_tenant_id ON public.platform_gmail_mailbox_index USING btree (tenant_id);


--
-- Name: ix_platform_login_failure_events_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_login_failure_events_created_at ON public.platform_login_failure_events USING btree (created_at);


--
-- Name: ix_platform_login_failure_events_email_fingerprint; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_login_failure_events_email_fingerprint ON public.platform_login_failure_events USING btree (email_fingerprint);


--
-- Name: ix_platform_login_failure_events_reason_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_login_failure_events_reason_code ON public.platform_login_failure_events USING btree (reason_code);


--
-- Name: ix_platform_login_failure_events_tenant_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_login_failure_events_tenant_id ON public.platform_login_failure_events USING btree (tenant_id);


--
-- Name: ix_platform_login_otp_challenges_tid_email; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_login_otp_challenges_tid_email ON public.platform_login_otp_challenges USING btree (tenant_id, email_norm);


--
-- Name: ix_platform_login_password_fail_streaks_tenant_fp; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_login_password_fail_streaks_tenant_fp ON public.platform_login_password_fail_streaks USING btree (tenant_id, email_fingerprint);


--
-- Name: ix_platform_login_unlock_step_up_pending_tenant_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_login_unlock_step_up_pending_tenant_id ON public.platform_login_unlock_step_up_pending USING btree (tenant_id);


--
-- Name: ix_platform_onboarding_payloads_normalized_email; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_onboarding_payloads_normalized_email ON public.platform_onboarding_payloads USING btree (normalized_email);


--
-- Name: ix_platform_onboarding_payloads_normalized_slug; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_onboarding_payloads_normalized_slug ON public.platform_onboarding_payloads USING btree (normalized_slug);


--
-- Name: ix_platform_onboarding_payloads_public_id; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_platform_onboarding_payloads_public_id ON public.platform_onboarding_payloads USING btree (public_id);


--
-- Name: ix_platform_onboarding_payloads_tenant_id; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_platform_onboarding_payloads_tenant_id ON public.platform_onboarding_payloads USING btree (tenant_id);


--
-- Name: ix_platform_otp_tokens_login_challenge_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_otp_tokens_login_challenge_id ON public.platform_otp_tokens USING btree (login_challenge_id);


--
-- Name: ix_platform_otp_tokens_login_step_up_lookup; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_otp_tokens_login_step_up_lookup ON public.platform_otp_tokens USING btree (purpose, tenant_id, email);


--
-- Name: ix_platform_owner_profiles_email_normalized; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_platform_owner_profiles_email_normalized ON public.platform_owner_profiles USING btree (email_normalized);


--
-- Name: ix_platform_tenant_user_map_platform_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_tenant_user_map_platform_user_id ON public.platform_tenant_user_map USING btree (platform_user_id);


--
-- Name: ix_platform_tenant_user_map_tenant_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_tenant_user_map_tenant_id ON public.platform_tenant_user_map USING btree (tenant_id);


--
-- Name: ix_platform_tenants_owner_profile_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_tenants_owner_profile_id ON public.platform_tenants USING btree (owner_profile_id);


--
-- Name: ix_platform_tenants_signup_attempt_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_tenants_signup_attempt_id ON public.platform_tenants USING btree (signup_attempt_id);


--
-- Name: ix_platform_users_username; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_users_username ON public.platform_users USING btree (username);


--
-- Name: ix_platform_workspace_intake_requests_email; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_workspace_intake_requests_email ON public.platform_workspace_intake_requests USING btree (email);


--
-- Name: ix_platform_workspace_intake_requests_status_expires; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_platform_workspace_intake_requests_status_expires ON public.platform_workspace_intake_requests USING btree (status, expires_at);


--
-- Name: ix_signup_otp_tokens_claim_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_signup_otp_tokens_claim_id ON public.signup_otp_tokens USING btree (claim_id);


--
-- Name: ix_slug_reservations_claim_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_slug_reservations_claim_id ON public.slug_reservations USING btree (claim_id);


--
-- Name: ix_tenant_integration_secrets_credential_ref; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_tenant_integration_secrets_credential_ref ON public.tenant_integration_secrets USING btree (credential_ref);


--
-- Name: ix_tenant_integration_secrets_tenant_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tenant_integration_secrets_tenant_type ON public.tenant_integration_secrets USING btree (tenant_id, integration_type);


--
-- Name: ix_tenant_memberships_tenant_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tenant_memberships_tenant_id ON public.tenant_memberships USING btree (tenant_id);


--
-- Name: ix_tenant_memberships_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tenant_memberships_user_id ON public.tenant_memberships USING btree (user_id);


--
-- Name: ix_user_invites_inviter_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_invites_inviter_user_id ON public.user_invites USING btree (inviter_user_id);


--
-- Name: ix_user_invites_tenant_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_invites_tenant_id ON public.user_invites USING btree (tenant_id);


--
-- Name: ix_user_invites_token_hash; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_user_invites_token_hash ON public.user_invites USING btree (token_hash);


--
-- Name: ix_user_invites_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_invites_user_id ON public.user_invites USING btree (user_id);


--
-- Name: ix_user_invites_user_tenant; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_invites_user_tenant ON public.user_invites USING btree (user_id, tenant_id);


--
-- Name: uq_global_booking_broker_aliases_alias_active; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_global_booking_broker_aliases_alias_active ON public.global_booking_broker_aliases USING btree (alias) WHERE (is_active IS TRUE);


--
-- Name: uq_global_booking_broker_domains_domain_active; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_global_booking_broker_domains_domain_active ON public.global_booking_broker_domains USING btree (domain) WHERE (is_active IS TRUE);


--
-- Name: uq_global_booking_broker_known_senders_email_active; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_global_booking_broker_known_senders_email_active ON public.global_booking_broker_known_senders USING btree (email_normalized) WHERE (is_active IS TRUE);


--
-- Name: uq_plans_featured_true; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_plans_featured_true ON public.plans USING btree (is_featured) WHERE (is_featured = true);


--
-- Name: uq_platform_onboarding_payloads_pending_email; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_platform_onboarding_payloads_pending_email ON public.platform_onboarding_payloads USING btree (normalized_email) WHERE ((tenant_id IS NULL) AND ((status)::text = 'PENDING'::text) AND (normalized_email IS NOT NULL));


--
-- Name: uq_platform_onboarding_payloads_pending_slug; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_platform_onboarding_payloads_pending_slug ON public.platform_onboarding_payloads USING btree (normalized_slug) WHERE ((tenant_id IS NULL) AND ((status)::text = 'PENDING'::text) AND (normalized_slug IS NOT NULL));


--
-- Name: uq_platform_users_username_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_platform_users_username_lower ON public.platform_users USING btree (lower((username)::text)) WHERE (username IS NOT NULL);


--
-- Name: uq_workspace_claims_email_claiming; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_workspace_claims_email_claiming ON public.platform_workspace_claims USING btree (email) WHERE (state = 'CLAIMING'::text);


--
-- Name: uq_workspace_claims_slug_claiming; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_workspace_claims_slug_claiming ON public.platform_workspace_claims USING btree (slug) WHERE (state = 'CLAIMING'::text);


--
-- Name: global_booking_brokers fk_global_booking_brokers_merged_into; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_brokers
    ADD CONSTRAINT fk_global_booking_brokers_merged_into FOREIGN KEY (merged_into_global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE RESTRICT;


--
-- Name: platform_otp_tokens fk_otp_tokens_onboarding_payload_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_otp_tokens
    ADD CONSTRAINT fk_otp_tokens_onboarding_payload_id FOREIGN KEY (onboarding_payload_id) REFERENCES public.platform_onboarding_payloads(id) ON DELETE SET NULL;


--
-- Name: platform_otp_tokens fk_platform_otp_tokens_login_challenge_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_otp_tokens
    ADD CONSTRAINT fk_platform_otp_tokens_login_challenge_id FOREIGN KEY (login_challenge_id) REFERENCES public.platform_login_otp_challenges(id) ON DELETE CASCADE;


--
-- Name: platform_otp_tokens fk_platform_otp_tokens_tenant_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_otp_tokens
    ADD CONSTRAINT fk_platform_otp_tokens_tenant_id FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: platform_tenants fk_platform_tenants_created_from_claim; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenants
    ADD CONSTRAINT fk_platform_tenants_created_from_claim FOREIGN KEY (created_from_claim_id) REFERENCES public.platform_workspace_claims(id) ON DELETE SET NULL;


--
-- Name: platform_tenants fk_platform_tenants_owner_profile_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenants
    ADD CONSTRAINT fk_platform_tenants_owner_profile_id FOREIGN KEY (owner_profile_id) REFERENCES public.platform_owner_profiles(id) ON DELETE RESTRICT;


--
-- Name: signup_otp_tokens fk_signup_otp_tokens_claim; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.signup_otp_tokens
    ADD CONSTRAINT fk_signup_otp_tokens_claim FOREIGN KEY (claim_id) REFERENCES public.platform_workspace_claims(id) ON DELETE CASCADE;


--
-- Name: slug_reservations fk_slug_reservations_claim; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.slug_reservations
    ADD CONSTRAINT fk_slug_reservations_claim FOREIGN KEY (claim_id) REFERENCES public.platform_workspace_claims(id) ON DELETE CASCADE;


--
-- Name: global_booking_broker_aliases global_booking_broker_aliases_global_broker_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_aliases
    ADD CONSTRAINT global_booking_broker_aliases_global_broker_id_fkey FOREIGN KEY (global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;


--
-- Name: global_booking_broker_audit_events global_booking_broker_audit_events_global_broker_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_audit_events
    ADD CONSTRAINT global_booking_broker_audit_events_global_broker_id_fkey FOREIGN KEY (global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;


--
-- Name: global_booking_broker_domains global_booking_broker_domains_global_broker_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_domains
    ADD CONSTRAINT global_booking_broker_domains_global_broker_id_fkey FOREIGN KEY (global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;


--
-- Name: global_booking_broker_duplicate_candidates global_booking_broker_duplicate_candidates_broker_id_high_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_duplicate_candidates
    ADD CONSTRAINT global_booking_broker_duplicate_candidates_broker_id_high_fkey FOREIGN KEY (broker_id_high) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;


--
-- Name: global_booking_broker_duplicate_candidates global_booking_broker_duplicate_candidates_broker_id_low_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_duplicate_candidates
    ADD CONSTRAINT global_booking_broker_duplicate_candidates_broker_id_low_fkey FOREIGN KEY (broker_id_low) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;


--
-- Name: global_booking_broker_known_senders global_booking_broker_known_senders_global_broker_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_known_senders
    ADD CONSTRAINT global_booking_broker_known_senders_global_broker_id_fkey FOREIGN KEY (global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;


--
-- Name: global_booking_broker_merge_previews global_booking_broker_merge_prev_survivor_global_broker_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_merge_previews
    ADD CONSTRAINT global_booking_broker_merge_prev_survivor_global_broker_id_fkey FOREIGN KEY (survivor_global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;


--
-- Name: global_booking_broker_merge_previews global_booking_broker_merge_previe_source_global_broker_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_merge_previews
    ADD CONSTRAINT global_booking_broker_merge_previe_source_global_broker_id_fkey FOREIGN KEY (source_global_broker_id) REFERENCES public.global_booking_brokers(id) ON DELETE CASCADE;


--
-- Name: global_booking_broker_merge_previews global_booking_broker_merge_preview_duplicate_candidate_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.global_booking_broker_merge_previews
    ADD CONSTRAINT global_booking_broker_merge_preview_duplicate_candidate_id_fkey FOREIGN KEY (duplicate_candidate_id) REFERENCES public.global_booking_broker_duplicate_candidates(id) ON DELETE SET NULL;


--
-- Name: plan_features plan_features_plan_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.plan_features
    ADD CONSTRAINT plan_features_plan_id_fkey FOREIGN KEY (plan_id) REFERENCES public.plans(id) ON DELETE CASCADE;


--
-- Name: platform_admins platform_admins_created_by_admin_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_admins
    ADD CONSTRAINT platform_admins_created_by_admin_id_fkey FOREIGN KEY (created_by_admin_id) REFERENCES public.platform_admins(id) ON DELETE SET NULL;


--
-- Name: platform_admins platform_admins_platform_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_admins
    ADD CONSTRAINT platform_admins_platform_user_id_fkey FOREIGN KEY (platform_user_id) REFERENCES public.platform_users(id) ON DELETE CASCADE;


--
-- Name: platform_company_profiles platform_company_profiles_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_company_profiles
    ADD CONSTRAINT platform_company_profiles_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: platform_gmail_mailbox_index platform_gmail_mailbox_index_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_gmail_mailbox_index
    ADD CONSTRAINT platform_gmail_mailbox_index_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: platform_login_failure_events platform_login_failure_events_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_login_failure_events
    ADD CONSTRAINT platform_login_failure_events_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: platform_login_otp_challenges platform_login_otp_challenges_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_login_otp_challenges
    ADD CONSTRAINT platform_login_otp_challenges_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: platform_login_password_fail_streaks platform_login_password_fail_streaks_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_login_password_fail_streaks
    ADD CONSTRAINT platform_login_password_fail_streaks_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: platform_login_unlock_step_up_pending platform_login_unlock_step_up_pending_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_login_unlock_step_up_pending
    ADD CONSTRAINT platform_login_unlock_step_up_pending_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: platform_onboarding_payloads platform_onboarding_payloads_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_onboarding_payloads
    ADD CONSTRAINT platform_onboarding_payloads_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: platform_otp_tokens platform_otp_tokens_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_otp_tokens
    ADD CONSTRAINT platform_otp_tokens_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.platform_users(id) ON DELETE CASCADE;


--
-- Name: platform_subscriptions platform_subscriptions_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_subscriptions
    ADD CONSTRAINT platform_subscriptions_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: platform_tenant_members platform_tenant_members_platform_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenant_members
    ADD CONSTRAINT platform_tenant_members_platform_user_id_fkey FOREIGN KEY (platform_user_id) REFERENCES public.platform_users(id) ON DELETE CASCADE;


--
-- Name: platform_tenant_members platform_tenant_members_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenant_members
    ADD CONSTRAINT platform_tenant_members_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: platform_tenant_user_map platform_tenant_user_map_platform_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenant_user_map
    ADD CONSTRAINT platform_tenant_user_map_platform_user_id_fkey FOREIGN KEY (platform_user_id) REFERENCES public.platform_users(id) ON DELETE CASCADE;


--
-- Name: platform_tenant_user_map platform_tenant_user_map_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platform_tenant_user_map
    ADD CONSTRAINT platform_tenant_user_map_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: signup_otp_tokens signup_otp_tokens_attempt_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.signup_otp_tokens
    ADD CONSTRAINT signup_otp_tokens_attempt_id_fkey FOREIGN KEY (attempt_id) REFERENCES public.signup_attempts(id) ON DELETE CASCADE;


--
-- Name: slug_reservations slug_reservations_attempt_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.slug_reservations
    ADD CONSTRAINT slug_reservations_attempt_id_fkey FOREIGN KEY (attempt_id) REFERENCES public.signup_attempts(id) ON DELETE CASCADE;


--
-- Name: tenant_integration_secrets tenant_integration_secrets_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tenant_integration_secrets
    ADD CONSTRAINT tenant_integration_secrets_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: tenant_memberships tenant_memberships_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tenant_memberships
    ADD CONSTRAINT tenant_memberships_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: tenant_memberships tenant_memberships_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tenant_memberships
    ADD CONSTRAINT tenant_memberships_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.platform_users(id) ON DELETE CASCADE;


--
-- Name: user_invites user_invites_inviter_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_invites
    ADD CONSTRAINT user_invites_inviter_user_id_fkey FOREIGN KEY (inviter_user_id) REFERENCES public.platform_users(id) ON DELETE SET NULL;


--
-- Name: user_invites user_invites_tenant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_invites
    ADD CONSTRAINT user_invites_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES public.platform_tenants(id) ON DELETE CASCADE;


--
-- Name: user_invites user_invites_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_invites
    ADD CONSTRAINT user_invites_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.platform_users(id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

