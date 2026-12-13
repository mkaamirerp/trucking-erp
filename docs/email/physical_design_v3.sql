-- TruckERP company email: physical design, revision 3 technical validation (TR-06).
-- Tenant database. PostgreSQL 14+ syntax (GENERATED ALWAYS AS IDENTITY, partial and expression indexes).
--
-- STATUS: REVISED 2026-12-13 after the disposable PostgreSQL validation (docs/email/validation/RESULTS_2026-12-13.md). Applied on
-- PostgreSQL 15.7 on top of the real tenant baseline. Corrections C-1 to C-5 are folded in; owner decision Q-1 applied: a send request
-- pins the mailbox and connection (never silently another mailbox or sender), NOT a config; the claim uses the connection's current
-- verified active config and the attempt row records the exact config used. NOT an Alembic revision; never apply to tenant_demo
-- or any existing database without separate owner approval.
--
-- Conventions follow alembic_tenant/versions/tenant_baseline.py: every parent has UNIQUE (tenant_id, id) and every child
-- references it with a composite foreign key (tenant_id, parent_id), so no row can point into another tenant.
-- Existing-table types: people.id bigint, tenant_email_mailboxes.id integer, tenant_email_accounts.id integer.
--
-- Order: 0 preconditions, 1 helper functions, 2 tables (circular references closed with deferred ALTERs),
--        3 indexes, 4 guard triggers, 5 token-table extension.

BEGIN;

-- =====================================================================================================================
-- 0. Preconditions on existing tables
-- =====================================================================================================================
ALTER TABLE public.tenant_email_mailboxes
    ADD CONSTRAINT uq_tenant_email_mailboxes_tenant_id_id UNIQUE (tenant_id, id);

ALTER TABLE public.tenant_email_mailboxes
    ADD COLUMN lifecycle           varchar(10) NOT NULL DEFAULT 'draft',
    ADD COLUMN is_master           boolean     NOT NULL DEFAULT false,
    ADD COLUMN archived_at         timestamptz,
    ADD COLUMN created_by_user_id  bigint;

ALTER TABLE public.tenant_email_mailboxes
    ADD CONSTRAINT ck_tem_lifecycle CHECK (lifecycle IN ('draft', 'active', 'suspended', 'archived')),
    ADD CONSTRAINT ck_tem_master_not_archived CHECK (NOT is_master OR lifecycle <> 'archived'),
    ADD CONSTRAINT ck_tem_archived_at CHECK ((lifecycle = 'archived') = (archived_at IS NOT NULL));

-- Backfill: a legacy mailbox that is active stays usable for its legacy role. No master is chosen automatically.
UPDATE public.tenant_email_mailboxes SET lifecycle = 'active' WHERE is_active;

-- Pre-check before the unique index below (must return no rows, otherwise stop and resolve by hand):
--   SELECT tenant_id, lower(email_address), count(*) FROM public.tenant_email_mailboxes
--   WHERE lifecycle <> 'archived' GROUP BY 1, 2 HAVING count(*) > 1;
CREATE UNIQUE INDEX uq_tem_tenant_address_live
    ON public.tenant_email_mailboxes (tenant_id, lower(email_address)) WHERE lifecycle <> 'archived';
CREATE UNIQUE INDEX uq_tem_one_master
    ON public.tenant_email_mailboxes (tenant_id) WHERE is_master;

-- =====================================================================================================================
-- 1. Helper functions
-- =====================================================================================================================
CREATE FUNCTION public.email_refuse_delete() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% rows are never deleted', TG_TABLE_NAME USING ERRCODE = 'integrity_constraint_violation';
END $$;

CREATE FUNCTION public.email_refuse_update() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% rows are never updated', TG_TABLE_NAME USING ERRCODE = 'integrity_constraint_violation';
END $$;

-- =====================================================================================================================
-- 2. Tables
-- =====================================================================================================================

-- 2.4 credential generations (no secret column of any kind) ------------------------------------------------------------
CREATE TABLE public.mailbox_credential_generations (
    id                   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id            integer      NOT NULL,
    mailbox_id           integer      NOT NULL,
    kind                 varchar(20)  NOT NULL,
    ssm_name             varchar(512) NOT NULL,
    ssm_version          integer      NOT NULL,
    rotation_seq         integer      NOT NULL DEFAULT 0,
    refresh_claimed_by   varchar(64),
    refresh_lease_until  timestamptz,
    state                varchar(12)  NOT NULL DEFAULT 'pending',
    health               varchar(22)  NOT NULL DEFAULT 'ok',
    created_by_user_id   bigint       NOT NULL,
    created_at           timestamptz  NOT NULL DEFAULT now(),
    verified_at          timestamptz,
    activated_at         timestamptz,
    retired_at           timestamptz,
    last_refresh_at      timestamptz,
    CONSTRAINT uq_mcg_ssm_name UNIQUE (ssm_name),
    CONSTRAINT uq_mcg_tenant_id_id UNIQUE (tenant_id, id),
    CONSTRAINT uq_mcg_tenant_mailbox_id UNIQUE (tenant_id, mailbox_id, id),
    CONSTRAINT fk_mcg_mailbox FOREIGN KEY (tenant_id, mailbox_id)
        REFERENCES public.tenant_email_mailboxes (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT ck_mcg_kind CHECK (kind IN ('password', 'oauth_refresh_token')),
    CONSTRAINT ck_mcg_ssm_version CHECK (ssm_version >= 1),
    CONSTRAINT ck_mcg_rotation_seq CHECK (rotation_seq >= 0),
    CONSTRAINT ck_mcg_state CHECK (state IN
        ('pending', 'candidate', 'verified', 'active', 'superseded', 'revoked', 'failed', 'orphan')),
    CONSTRAINT ck_mcg_health CHECK (health IN ('ok', 'needs_reauthorization')),
    CONSTRAINT ck_mcg_refresh_lease CHECK ((refresh_claimed_by IS NULL) = (refresh_lease_until IS NULL)),
    CONSTRAINT ck_mcg_active_has_time CHECK (state <> 'active' OR activated_at IS NOT NULL)
);

-- 2.2 connections (health and throttle counters only; settings live in configs) ---------------------------------------
CREATE TABLE public.mailbox_connections (
    id                    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id             integer     NOT NULL,
    mailbox_id            integer     NOT NULL,
    direction             varchar(3)  NOT NULL,
    active_config_id      bigint,
    candidate_config_id   bigint,
    health                varchar(10) NOT NULL DEFAULT 'unknown',
    last_ok_at            timestamptz,
    last_accepted_at      timestamptz,
    last_error_class      varchar(48),
    legacy_account_id     integer,
    -- TR-05 atomic rate reservations: counters are changed only while this row is locked FOR UPDATE.
    minute_window_start   timestamptz,
    minute_count          integer     NOT NULL DEFAULT 0,
    day_window_start      timestamptz,
    day_count             integer     NOT NULL DEFAULT 0,
    retired_at            timestamptz,
    created_at            timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_mc_tenant_id_id UNIQUE (tenant_id, id),
    CONSTRAINT uq_mc_tenant_mailbox_id UNIQUE (tenant_id, mailbox_id, id),
    CONSTRAINT fk_mc_mailbox FOREIGN KEY (tenant_id, mailbox_id)
        REFERENCES public.tenant_email_mailboxes (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT fk_mc_legacy_account FOREIGN KEY (legacy_account_id)
        REFERENCES public.tenant_email_accounts (id) ON DELETE RESTRICT,
    CONSTRAINT ck_mc_direction CHECK (direction IN ('in', 'out')),
    CONSTRAINT ck_mc_health CHECK (health IN ('unknown', 'ok', 'degraded', 'failed', 'disabled')),
    CONSTRAINT ck_mc_pointers_differ CHECK (candidate_config_id IS NULL OR candidate_config_id IS DISTINCT FROM active_config_id),
    CONSTRAINT ck_mc_counts CHECK (minute_count >= 0 AND day_count >= 0)
);

-- 2.3 immutable configs ------------------------------------------------------------------------------------------------
CREATE TABLE public.mailbox_connection_configs (
    id                        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id                 integer      NOT NULL,
    mailbox_id                integer      NOT NULL,
    connection_id             bigint       NOT NULL,
    transport                 varchar(10)  NOT NULL,
    auth                      varchar(8)   NOT NULL,
    host                      varchar(255),
    port                      integer,
    security                  varchar(8),
    username                  varchar(320),
    sender_address            varchar(320) NOT NULL,
    credential_generation_id  bigint       NOT NULL,
    sent_copy_mode            varchar(16),
    max_per_minute            integer      NOT NULL,
    max_per_day               integer      NOT NULL,
    max_concurrent            integer      NOT NULL DEFAULT 2,
    state                     varchar(10)  NOT NULL DEFAULT 'draft',
    test_error_class          varchar(48),
    created_by_user_id        bigint       NOT NULL,
    created_at                timestamptz  NOT NULL DEFAULT now(),
    tested_at                 timestamptz,
    verified_at               timestamptz,
    activated_at              timestamptz,
    retired_at                timestamptz,
    CONSTRAINT uq_mcc_tenant_id_id UNIQUE (tenant_id, id),
    CONSTRAINT uq_mcc_tenant_connection_id UNIQUE (tenant_id, connection_id, id),
    CONSTRAINT fk_mcc_connection FOREIGN KEY (tenant_id, mailbox_id, connection_id)
        REFERENCES public.mailbox_connections (tenant_id, mailbox_id, id) ON DELETE RESTRICT,
    CONSTRAINT fk_mcc_generation FOREIGN KEY (tenant_id, mailbox_id, credential_generation_id)
        REFERENCES public.mailbox_credential_generations (tenant_id, mailbox_id, id) ON DELETE RESTRICT,
    CONSTRAINT ck_mcc_transport CHECK (transport IN ('smtp', 'imap', 'gmail_api', 'graph')),
    CONSTRAINT ck_mcc_auth CHECK (auth IN ('oauth2', 'password')),
    CONSTRAINT ck_mcc_security CHECK (security IS NULL OR security IN ('starttls', 'tls')),
    CONSTRAINT ck_mcc_host_port CHECK (transport NOT IN ('smtp', 'imap')
        OR (host IS NOT NULL AND port IS NOT NULL AND security IS NOT NULL AND port BETWEEN 1 AND 65535)),
    CONSTRAINT ck_mcc_limits CHECK (max_per_minute >= 1 AND max_per_day >= max_per_minute AND max_concurrent >= 1),
    CONSTRAINT ck_mcc_state CHECK (state IN
        ('draft', 'testing', 'verified', 'failed', 'active', 'superseded', 'discarded')),
    CONSTRAINT ck_mcc_verified_has_time CHECK (state NOT IN ('verified', 'active', 'superseded') OR verified_at IS NOT NULL),
    CONSTRAINT ck_mcc_active_has_time CHECK (state NOT IN ('active', 'superseded') OR activated_at IS NOT NULL)
);

-- Close the circular reference: connection -> its own configs. Deferred so the activation transaction may change the
-- config state and the pointer in any order; the constraint trigger in section 4 checks the final state at commit.
ALTER TABLE public.mailbox_connections
    ADD CONSTRAINT fk_mc_active_config FOREIGN KEY (tenant_id, id, active_config_id)
        REFERENCES public.mailbox_connection_configs (tenant_id, connection_id, id)
        DEFERRABLE INITIALLY DEFERRED,
    ADD CONSTRAINT fk_mc_candidate_config FOREIGN KEY (tenant_id, id, candidate_config_id)
        REFERENCES public.mailbox_connection_configs (tenant_id, connection_id, id)
        DEFERRABLE INITIALLY DEFERRED;

-- 2.5 module routes ----------------------------------------------------------------------------------------------------
CREATE TABLE public.mailbox_module_routes (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id           integer     NOT NULL,
    module              varchar(12) NOT NULL,
    mailbox_id          integer     NOT NULL,
    created_by_user_id  bigint      NOT NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_mmr_tenant_module UNIQUE (tenant_id, module),
    CONSTRAINT fk_mmr_mailbox FOREIGN KEY (tenant_id, mailbox_id)
        REFERENCES public.tenant_email_mailboxes (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT ck_mmr_module CHECK (module IN
        ('general', 'onboarding', 'hr', 'dispatch', 'payroll', 'accounting', 'management'))
);

-- 2.6 RC intake authorizations ----------------------------------------------------------------------------------------
CREATE TABLE public.mailbox_intake_authorizations (
    id                     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id              integer     NOT NULL,
    mailbox_id             integer     NOT NULL,
    scope                  varchar(10) NOT NULL DEFAULT 'rc_intake',
    source                 varchar(16) NOT NULL,
    authorized_by_user_id  bigint,
    authorized_at          timestamptz NOT NULL DEFAULT now(),
    revoked_at             timestamptz,
    CONSTRAINT fk_mia_mailbox FOREIGN KEY (tenant_id, mailbox_id)
        REFERENCES public.tenant_email_mailboxes (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT ck_mia_scope CHECK (scope = 'rc_intake'),
    CONSTRAINT ck_mia_source CHECK (source IN ('manual', 'legacy_backfill'))
);
CREATE UNIQUE INDEX uq_mia_live ON public.mailbox_intake_authorizations (tenant_id, mailbox_id, scope) WHERE revoked_at IS NULL;

-- 2.7 / 2.8 settings -------------------------------------------------------------------------------------------------
CREATE TABLE public.tenant_email_settings (
    tenant_id           integer     PRIMARY KEY,
    display_name_format varchar(16) NOT NULL DEFAULT 'employee_company',
    tenant_mail_paused  boolean     NOT NULL DEFAULT false,
    updated_by_user_id  bigint,
    updated_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_tes_format CHECK (display_name_format IN ('employee_company', 'company_only'))
);

CREATE TABLE public.tenant_email_event_settings (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id           integer     NOT NULL,
    event_key           varchar(64) NOT NULL,
    mode                varchar(9)  NOT NULL DEFAULT 'manual',
    updated_by_user_id  bigint,
    updated_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_tees_tenant_event UNIQUE (tenant_id, event_key),
    CONSTRAINT ck_tees_mode CHECK (mode IN ('manual', 'automatic'))
);

-- 2.10 template versions, then 2.9 templates (templates point at versions) ---------------------------------------------
CREATE TABLE public.email_template_versions (
    id                    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id             integer     NOT NULL,
    template_key          varchar(64) NOT NULL,
    version               integer     NOT NULL,
    origin                varchar(14) NOT NULL,
    state                 varchar(10) NOT NULL DEFAULT 'draft',
    subject_blocks        jsonb       NOT NULL,
    body_blocks           jsonb       NOT NULL,
    button_label          varchar(60),
    content_sha256        char(64),
    created_by_user_id    bigint      NOT NULL,
    published_by_user_id  bigint,
    created_at            timestamptz NOT NULL DEFAULT now(),
    published_at          timestamptz,
    withdrawn_reason      varchar(240),
    CONSTRAINT uq_etv_tenant_key_version UNIQUE (tenant_id, template_key, version),
    CONSTRAINT uq_etv_tenant_key_id UNIQUE (tenant_id, template_key, id),
    CONSTRAINT uq_etv_tenant_id_id UNIQUE (tenant_id, id),
    CONSTRAINT ck_etv_version CHECK (version >= 1),
    CONSTRAINT ck_etv_origin CHECK (origin IN ('system_default', 'tenant')),
    CONSTRAINT ck_etv_state CHECK (state IN ('draft', 'published', 'retired', 'withdrawn')),
    CONSTRAINT ck_etv_published CHECK (state = 'draft' OR (content_sha256 IS NOT NULL AND published_at IS NOT NULL)),
    CONSTRAINT ck_etv_withdrawn CHECK (state <> 'withdrawn' OR withdrawn_reason IS NOT NULL)
);

CREATE TABLE public.email_templates (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id           integer     NOT NULL,
    template_key        varchar(64) NOT NULL,
    active_version_id   bigint,
    updated_by_user_id  bigint,
    updated_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_et_tenant_key UNIQUE (tenant_id, template_key),
    CONSTRAINT fk_et_active_version FOREIGN KEY (tenant_id, template_key, active_version_id)
        REFERENCES public.email_template_versions (tenant_id, template_key, id) ON DELETE RESTRICT
);

-- 2.11 send requests ---------------------------------------------------------------------------------------------------
CREATE TABLE public.email_send_requests (
    id                      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id               integer      NOT NULL,
    business_event_key      varchar(160) NOT NULL,
    resend_seq              integer      NOT NULL DEFAULT 0,
    resend_of_request_id    bigint,
    resend_reason           varchar(240),
    is_latest               boolean      NOT NULL DEFAULT true,
    module                  varchar(12)  NOT NULL,
    source_module           varchar(32)  NOT NULL,
    source_type             varchar(48)  NOT NULL,
    source_id               varchar(64)  NOT NULL,
    source_version          integer      NOT NULL DEFAULT 1,
    subject_person_id       bigint,
    required                boolean      NOT NULL DEFAULT false,
    template_key            varchar(64)  NOT NULL,
    template_version_id     bigint       NOT NULL,
    template_substituted    boolean      NOT NULL DEFAULT false,
    params                  jsonb        NOT NULL,
    attachment_refs         jsonb        NOT NULL DEFAULT '[]'::jsonb,
    edited                  boolean      NOT NULL DEFAULT false,
    supersedes_links        boolean      NOT NULL DEFAULT true,
    recipient_scope         varchar(11)  NOT NULL DEFAULT 'all',
    mode                    varchar(9)   NOT NULL,
    requested_by_user_id    bigint,
    requested_by_person_id  bigint,
    requested_by_system     varchar(48),
    batch_id                uuid,
    mailbox_id              integer,
    connection_id           bigint,
    sender_address          varchar(320) NOT NULL,
    route_source            varchar(8),
    state                   varchar(10)  NOT NULL DEFAULT 'queued',
    state_reason            varchar(48),
    attempt_count           integer      NOT NULL DEFAULT 0,
    claim_seq               integer      NOT NULL DEFAULT 0,
    next_attempt_at         timestamptz,
    claimed_by              varchar(64),
    lease_until             timestamptz,
    required_outstanding    integer      NOT NULL DEFAULT 0,
    payload_sha256          char(64),
    created_at              timestamptz  NOT NULL DEFAULT now(),
    updated_at              timestamptz  NOT NULL DEFAULT now(),
    finished_at             timestamptz,
    CONSTRAINT uq_esr_tenant_id_id UNIQUE (tenant_id, id),
    CONSTRAINT uq_esr_tenant_key_seq UNIQUE (tenant_id, business_event_key, resend_seq),
    CONSTRAINT fk_esr_resend_of FOREIGN KEY (tenant_id, resend_of_request_id)
        REFERENCES public.email_send_requests (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT fk_esr_subject_person FOREIGN KEY (tenant_id, subject_person_id)
        REFERENCES public.people (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT fk_esr_template_version FOREIGN KEY (tenant_id, template_key, template_version_id)
        REFERENCES public.email_template_versions (tenant_id, template_key, id) ON DELETE RESTRICT,
    CONSTRAINT fk_esr_mailbox FOREIGN KEY (tenant_id, mailbox_id)
        REFERENCES public.tenant_email_mailboxes (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT fk_esr_connection FOREIGN KEY (tenant_id, mailbox_id, connection_id)
        REFERENCES public.mailbox_connections (tenant_id, mailbox_id, id) ON DELETE RESTRICT,
    CONSTRAINT ck_esr_module CHECK (module IN
        ('general', 'onboarding', 'hr', 'dispatch', 'payroll', 'accounting', 'management')),
    CONSTRAINT ck_esr_mode CHECK (mode IN ('manual', 'automatic')),
    CONSTRAINT ck_esr_scope CHECK (recipient_scope IN ('all', 'failed_only')),
    CONSTRAINT ck_esr_route_source CHECK (route_source IS NULL OR route_source IN ('override', 'master')),
    CONSTRAINT ck_esr_state CHECK (state IN
        ('queued', 'sending', 'deferred', 'accepted', 'partial', 'rejected', 'exhausted', 'uncertain', 'blocked', 'cancelled')),
    CONSTRAINT ck_esr_resend CHECK ((resend_seq = 0) = (resend_of_request_id IS NULL)),
    CONSTRAINT ck_esr_resend_reason CHECK (resend_seq = 0 OR resend_reason IS NOT NULL),
    CONSTRAINT ck_esr_scope_needs_resend CHECK (recipient_scope = 'all' OR resend_seq > 0),
    CONSTRAINT ck_esr_actor CHECK (requested_by_system IS NOT NULL OR requested_by_user_id IS NOT NULL),
    CONSTRAINT ck_esr_actor_one CHECK (NOT (requested_by_system IS NOT NULL AND requested_by_user_id IS NOT NULL)),
    CONSTRAINT ck_esr_counts CHECK (attempt_count >= 0 AND claim_seq >= 0 AND required_outstanding >= 0),
    CONSTRAINT ck_esr_inflight_times CHECK (
        (state NOT IN ('queued', 'deferred') OR next_attempt_at IS NOT NULL)),
    CONSTRAINT ck_esr_sending_lease CHECK (
        state <> 'sending' OR (claimed_by IS NOT NULL AND lease_until IS NOT NULL AND claim_seq >= 1)),
    CONSTRAINT ck_esr_idle_no_lease CHECK (
        state = 'sending' OR (claimed_by IS NULL AND lease_until IS NULL)),
    CONSTRAINT ck_esr_finished CHECK (
        (state IN ('queued', 'sending', 'deferred')) = (finished_at IS NULL)),
    CONSTRAINT ck_esr_reason_required CHECK (state NOT IN ('blocked', 'exhausted') OR state_reason IS NOT NULL)
);

-- 2.12 recipients ------------------------------------------------------------------------------------------------------
CREATE TABLE public.email_send_recipients (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id       integer      NOT NULL,
    request_id      bigint       NOT NULL,
    kind            varchar(3)   NOT NULL,
    address         varchar(320) NOT NULL,
    address_source  varchar(16)  NOT NULL,
    person_id       bigint,
    required        boolean      NOT NULL DEFAULT true,
    outcome         varchar(8)   NOT NULL DEFAULT 'pending',
    provider_code   varchar(64),
    CONSTRAINT uq_esrcp_tenant_id_id UNIQUE (tenant_id, id),
    CONSTRAINT fk_esrcp_request FOREIGN KEY (tenant_id, request_id)
        REFERENCES public.email_send_requests (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT fk_esrcp_person FOREIGN KEY (tenant_id, person_id)
        REFERENCES public.people (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT ck_esrcp_kind CHECK (kind IN ('to', 'cc', 'bcc')),
    CONSTRAINT ck_esrcp_source CHECK (address_source IN ('people_current', 'business_record', 'manual')),
    CONSTRAINT ck_esrcp_outcome CHECK (outcome IN ('pending', 'accepted', 'rejected', 'deferred', 'unknown')),
    CONSTRAINT ck_esrcp_to_required CHECK (kind <> 'to' OR required),
    CONSTRAINT ck_esrcp_address CHECK (position('@' in address) > 1 AND address = btrim(address))
);

-- 2.13 attempts --------------------------------------------------------------------------------------------------------
CREATE TABLE public.email_send_attempts (
    id                        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id                 integer     NOT NULL,
    request_id                bigint      NOT NULL,
    attempt_no                integer     NOT NULL,
    fence                     integer     NOT NULL,
    idempotency_key           varchar(96) NOT NULL,
    connection_config_id      bigint      NOT NULL,
    credential_generation_id  bigint      NOT NULL,
    worker_id                 varchar(64) NOT NULL,
    phase                     varchar(13) NOT NULL DEFAULT 'claimed',
    started_at                timestamptz NOT NULL DEFAULT now(),
    handed_over_at            timestamptz,
    finished_at               timestamptz,
    outcome                   varchar(22),
    provider_code             varchar(64),
    provider_message_id       varchar(255),
    header_message_id         varchar(255),
    error_class               varchar(48),
    late_outcome              varchar(22),
    late_at                   timestamptz,
    CONSTRAINT uq_esa_request_attempt UNIQUE (tenant_id, request_id, attempt_no),
    CONSTRAINT uq_esa_request_fence UNIQUE (tenant_id, request_id, fence),
    CONSTRAINT uq_esa_idempotency UNIQUE (tenant_id, idempotency_key),
    CONSTRAINT fk_esa_request FOREIGN KEY (tenant_id, request_id)
        REFERENCES public.email_send_requests (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT fk_esa_config FOREIGN KEY (tenant_id, connection_config_id)
        REFERENCES public.mailbox_connection_configs (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT fk_esa_generation FOREIGN KEY (tenant_id, credential_generation_id)
        REFERENCES public.mailbox_credential_generations (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT ck_esa_phase CHECK (phase IN ('claimed', 'connecting', 'handed_over', 'responded')),
    CONSTRAINT ck_esa_outcome CHECK (outcome IS NULL OR outcome IN
        ('accepted', 'partial', 'rejected', 'deferred', 'uncertain', 'aborted_pre_handover')),
    CONSTRAINT ck_esa_late CHECK (late_outcome IS NULL OR (outcome = 'uncertain' AND late_at IS NOT NULL)),
    CONSTRAINT ck_esa_finish CHECK ((outcome IS NULL) = (finished_at IS NULL)),
    CONSTRAINT ck_esa_handover CHECK (phase NOT IN ('handed_over', 'responded') OR handed_over_at IS NOT NULL),
    CONSTRAINT ck_esa_numbers CHECK (attempt_no >= 1 AND fence >= 1)
);

-- 2.14 delivery reports (N-6; insert-only) ----------------------------------------------------------------------------
CREATE TABLE public.email_delivery_reports (
    id                     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id              integer      NOT NULL,
    request_id             bigint       NOT NULL,
    recipient_id           bigint,
    reason_code            varchar(32)  NOT NULL,
    reason_note            varchar(500),
    reported_by_user_id    bigint       NOT NULL,
    reported_by_person_id  bigint,
    reported_at            timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT uq_edr_tenant_id_id UNIQUE (tenant_id, id),
    CONSTRAINT fk_edr_request FOREIGN KEY (tenant_id, request_id)
        REFERENCES public.email_send_requests (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT fk_edr_recipient FOREIGN KEY (tenant_id, recipient_id)
        REFERENCES public.email_send_recipients (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT fk_edr_person FOREIGN KEY (tenant_id, reported_by_person_id)
        REFERENCES public.people (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT ck_edr_reason CHECK (reason_code IN
        ('bounced', 'mailbox_full', 'address_blocked', 'address_invalid', 'not_received', 'other')),
    CONSTRAINT ck_edr_note CHECK (reason_code <> 'other' OR reason_note IS NOT NULL)
);

-- 2.15 temporary encrypted payload for EDITED emails (TR-01). The only place message text may exist, and only briefly. ---
CREATE TABLE public.email_send_payloads (
    tenant_id    integer     NOT NULL,
    request_id   bigint      NOT NULL,
    key_id       smallint    NOT NULL,
    nonce        bytea       NOT NULL,
    ciphertext   bytea       NOT NULL,
    created_at  timestamptz  NOT NULL DEFAULT now(),
    expires_at   timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, request_id),
    CONSTRAINT fk_esp_request FOREIGN KEY (tenant_id, request_id)
        REFERENCES public.email_send_requests (tenant_id, id) ON DELETE RESTRICT,
    CONSTRAINT ck_esp_nonce CHECK (octet_length(nonce) = 12),
    CONSTRAINT ck_esp_size CHECK (octet_length(ciphertext) BETWEEN 17 AND 262144),
    CONSTRAINT ck_esp_ttl CHECK (expires_at > created_at AND expires_at <= created_at + interval '24 hours')
);

-- =====================================================================================================================
-- 3. Indexes
-- =====================================================================================================================
-- connections
CREATE UNIQUE INDEX uq_mc_live ON public.mailbox_connections (mailbox_id, direction) WHERE retired_at IS NULL;
-- configs: one candidate and one active per connection
CREATE UNIQUE INDEX uq_mcc_one_candidate ON public.mailbox_connection_configs (connection_id)
    WHERE state IN ('draft', 'testing', 'verified');
CREATE UNIQUE INDEX uq_mcc_one_active ON public.mailbox_connection_configs (connection_id) WHERE state = 'active';
CREATE INDEX ix_mcc_generation ON public.mailbox_connection_configs (credential_generation_id);
-- templates
CREATE UNIQUE INDEX uq_etv_one_draft ON public.email_template_versions (tenant_id, template_key) WHERE state = 'draft';
-- requests
CREATE UNIQUE INDEX uq_esr_one_latest ON public.email_send_requests (tenant_id, business_event_key) WHERE is_latest;
CREATE UNIQUE INDEX uq_esr_one_in_flight ON public.email_send_requests (tenant_id, business_event_key)
    WHERE state IN ('queued', 'sending', 'deferred');
CREATE INDEX ix_esr_claim ON public.email_send_requests (connection_id, next_attempt_at, id)
    WHERE state IN ('queued', 'deferred');
CREATE INDEX ix_esr_lease ON public.email_send_requests (lease_until) WHERE state = 'sending';
CREATE INDEX ix_esr_batch ON public.email_send_requests (batch_id) WHERE batch_id IS NOT NULL;
CREATE INDEX ix_esr_source ON public.email_send_requests (tenant_id, source_module, source_type, source_id);
-- Dashboard (TR-09). The query predicate must repeat this predicate exactly for the planner to use the index.
CREATE INDEX ix_esr_action_required ON public.email_send_requests (tenant_id, module, created_at DESC, id DESC)
    INCLUDE (business_event_key, state, required_outstanding)
    WHERE is_latest AND required AND (state <> 'accepted' OR required_outstanding > 0);
-- recipients / attempts / reports / payloads
CREATE UNIQUE INDEX uq_esrcp_address ON public.email_send_recipients (request_id, kind, lower(address));
CREATE INDEX ix_esrcp_request ON public.email_send_recipients (tenant_id, request_id);
CREATE UNIQUE INDEX uq_esa_header_message_id ON public.email_send_attempts (tenant_id, header_message_id) WHERE header_message_id IS NOT NULL;
CREATE INDEX ix_esa_inflight ON public.email_send_attempts (connection_config_id) WHERE outcome IS NULL;
CREATE INDEX ix_esa_config_started ON public.email_send_attempts (connection_config_id, started_at);
CREATE INDEX ix_edr_request ON public.email_delivery_reports (tenant_id, request_id);
CREATE INDEX ix_esp_expires ON public.email_send_payloads (expires_at);

-- =====================================================================================================================
-- 4. Guard triggers
-- =====================================================================================================================

-- 4.1 send requests: insert rules, immutable columns, state machine, fencing counter, resend linkage -----------------
CREATE FUNCTION public.email_send_request_transition_ok(old_state text, new_state text) RETURNS boolean
LANGUAGE sql IMMUTABLE AS $$
    SELECT old_state = new_state OR (old_state, new_state) IN (
        ('queued',   'sending'), ('queued',   'blocked'), ('queued',   'cancelled'),
        ('deferred', 'sending'), ('deferred', 'exhausted'), ('deferred', 'cancelled'),
        ('sending',  'accepted'), ('sending', 'partial'), ('sending', 'rejected'), ('sending', 'deferred'),
        ('sending',  'uncertain'), ('sending', 'blocked'), ('sending', 'exhausted'));
$$;

CREATE FUNCTION public.email_send_requests_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    parent public.email_send_requests%ROWTYPE;
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'email_send_requests rows are never deleted' USING ERRCODE = 'integrity_constraint_violation';
    END IF;

    IF TG_OP = 'INSERT' THEN
        IF NEW.state NOT IN ('queued', 'blocked') THEN
            RAISE EXCEPTION 'a send request starts queued or blocked, not %', NEW.state;
        END IF;
        IF NEW.attempt_count <> 0 OR NEW.claim_seq <> 0 OR NOT NEW.is_latest THEN
            RAISE EXCEPTION 'a new send request starts with attempt_count 0, claim_seq 0 and is_latest true';
        END IF;
        IF NEW.resend_seq > 0 THEN
            SELECT * INTO parent FROM public.email_send_requests
             WHERE tenant_id = NEW.tenant_id AND id = NEW.resend_of_request_id FOR UPDATE;
            IF NOT FOUND
               OR parent.business_event_key <> NEW.business_event_key
               OR NOT parent.is_latest
               OR parent.resend_seq + 1 <> NEW.resend_seq THEN
                RAISE EXCEPTION 'resend must follow the latest request of the same business event';
            END IF;
            IF parent.state IN ('queued', 'sending', 'deferred') THEN
                RAISE EXCEPTION 'a request of this event is still in flight';
            END IF;
            -- allowed by the UPDATE branch below: is_latest true -> false on a terminal row
            UPDATE public.email_send_requests SET is_latest = false, updated_at = now()
             WHERE tenant_id = parent.tenant_id AND id = parent.id;
        END IF;
        RETURN NEW;
    END IF;

    -- UPDATE ---------------------------------------------------------------------------------------------------------
    IF NEW.id IS DISTINCT FROM OLD.id OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
       OR NEW.business_event_key IS DISTINCT FROM OLD.business_event_key
       OR NEW.resend_seq IS DISTINCT FROM OLD.resend_seq
       OR NEW.resend_of_request_id IS DISTINCT FROM OLD.resend_of_request_id
       OR NEW.resend_reason IS DISTINCT FROM OLD.resend_reason
       OR NEW.module IS DISTINCT FROM OLD.module
       OR NEW.source_module IS DISTINCT FROM OLD.source_module
       OR NEW.source_type IS DISTINCT FROM OLD.source_type
       OR NEW.source_id IS DISTINCT FROM OLD.source_id
       OR NEW.source_version IS DISTINCT FROM OLD.source_version
       OR NEW.subject_person_id IS DISTINCT FROM OLD.subject_person_id
       OR NEW.required IS DISTINCT FROM OLD.required
       OR NEW.template_key IS DISTINCT FROM OLD.template_key
       OR NEW.template_version_id IS DISTINCT FROM OLD.template_version_id
       OR NEW.template_substituted IS DISTINCT FROM OLD.template_substituted
       OR NEW.params IS DISTINCT FROM OLD.params
       OR NEW.attachment_refs IS DISTINCT FROM OLD.attachment_refs
       OR NEW.edited IS DISTINCT FROM OLD.edited
       OR NEW.supersedes_links IS DISTINCT FROM OLD.supersedes_links
       OR NEW.recipient_scope IS DISTINCT FROM OLD.recipient_scope
       OR NEW.mode IS DISTINCT FROM OLD.mode
       OR NEW.requested_by_user_id IS DISTINCT FROM OLD.requested_by_user_id
       OR NEW.requested_by_person_id IS DISTINCT FROM OLD.requested_by_person_id
       OR NEW.requested_by_system IS DISTINCT FROM OLD.requested_by_system
       OR NEW.batch_id IS DISTINCT FROM OLD.batch_id
       OR NEW.mailbox_id IS DISTINCT FROM OLD.mailbox_id
       OR NEW.connection_id IS DISTINCT FROM OLD.connection_id
       OR NEW.sender_address IS DISTINCT FROM OLD.sender_address
       OR NEW.route_source IS DISTINCT FROM OLD.route_source
       OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'immutable column of email_send_requests changed' USING ERRCODE = 'integrity_constraint_violation';
    END IF;

    IF OLD.is_latest IS DISTINCT FROM NEW.is_latest AND NOT (OLD.is_latest AND NOT NEW.is_latest) THEN
        RAISE EXCEPTION 'is_latest may only change from true to false';
    END IF;
    IF OLD.payload_sha256 IS NOT NULL AND NEW.payload_sha256 IS DISTINCT FROM OLD.payload_sha256 THEN
        RAISE EXCEPTION 'payload_sha256 is set once';
    END IF;

    IF OLD.state IN ('accepted', 'partial', 'rejected', 'exhausted', 'uncertain', 'blocked', 'cancelled') THEN
        -- terminal: only is_latest and updated_at may move
        IF NEW.state IS DISTINCT FROM OLD.state OR NEW.state_reason IS DISTINCT FROM OLD.state_reason
           OR NEW.attempt_count IS DISTINCT FROM OLD.attempt_count OR NEW.claim_seq IS DISTINCT FROM OLD.claim_seq
           OR NEW.next_attempt_at IS DISTINCT FROM OLD.next_attempt_at OR NEW.claimed_by IS DISTINCT FROM OLD.claimed_by
           OR NEW.lease_until IS DISTINCT FROM OLD.lease_until OR NEW.required_outstanding IS DISTINCT FROM OLD.required_outstanding
           OR NEW.payload_sha256 IS DISTINCT FROM OLD.payload_sha256 OR NEW.finished_at IS DISTINCT FROM OLD.finished_at THEN
            RAISE EXCEPTION 'a terminal send request (%) cannot change', OLD.state;
        END IF;
        RETURN NEW;
    END IF;

    IF NOT public.email_send_request_transition_ok(OLD.state, NEW.state) THEN
        RAISE EXCEPTION 'forbidden send request transition % -> %', OLD.state, NEW.state;
    END IF;

    -- fencing counter: +1 exactly when a worker claims, never otherwise
    IF OLD.state IN ('queued', 'deferred') AND NEW.state = 'sending' THEN
        IF NEW.claim_seq <> OLD.claim_seq + 1 OR NEW.attempt_count <> OLD.attempt_count + 1 THEN
            RAISE EXCEPTION 'a claim must raise claim_seq and attempt_count by exactly 1';
        END IF;
    ELSIF NEW.claim_seq IS DISTINCT FROM OLD.claim_seq THEN
        RAISE EXCEPTION 'claim_seq changes only at a claim';
    END IF;
    NEW.updated_at := now();
    RETURN NEW;
END $$;

CREATE TRIGGER trg_esr_guard BEFORE INSERT OR UPDATE OR DELETE ON public.email_send_requests
    FOR EACH ROW EXECUTE FUNCTION public.email_send_requests_guard();

-- 4.1b the request outcome must agree with its recipients (TR-07: never complete success when a required recipient was refused)
CREATE FUNCTION public.email_send_requests_outcome_check() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    n_pending int; n_req_not_acc int; n_acc int; n_to int; n_to_open int;
BEGIN
    IF OLD.state IN ('queued', 'deferred') AND NEW.state = 'sending' THEN
        -- review concern 1: a claim needs at least one 'to' recipient that still has to be sent to
        SELECT count(*) INTO n_to_open FROM public.email_send_recipients
         WHERE tenant_id = NEW.tenant_id AND request_id = NEW.id AND kind = 'to' AND outcome IN ('pending', 'deferred');
        IF n_to_open = 0 THEN
            RAISE EXCEPTION 'a request cannot be claimed without a To recipient that is still pending or deferred';
        END IF;
        RETURN NEW;
    END IF;
    IF NOT (OLD.state = 'sending' AND NEW.state IN ('accepted', 'partial', 'rejected')) THEN
        RETURN NEW;
    END IF;
    SELECT count(*) FILTER (WHERE outcome = 'pending'),
           count(*) FILTER (WHERE required AND outcome <> 'accepted'),
           count(*) FILTER (WHERE outcome = 'accepted'),
           count(*) FILTER (WHERE kind = 'to')
      INTO n_pending, n_req_not_acc, n_acc, n_to
      FROM public.email_send_recipients WHERE tenant_id = NEW.tenant_id AND request_id = NEW.id;
    IF NEW.state = 'accepted' THEN
        IF n_to = 0 OR n_acc = 0 THEN
            RAISE EXCEPTION 'accepted needs at least one To recipient and at least one accepted recipient (% To, % accepted)', n_to, n_acc;
        END IF;
        IF n_pending > 0 OR n_req_not_acc > 0 THEN
            RAISE EXCEPTION 'accepted needs every required recipient accepted and none pending (% not accepted, % pending)', n_req_not_acc, n_pending;
        END IF;
        IF NEW.recipient_scope = 'all' AND NEW.required_outstanding <> 0 THEN
            RAISE EXCEPTION 'accepted with recipient_scope all must have required_outstanding 0';
        END IF;
    ELSIF NEW.state = 'partial' THEN
        IF n_acc = 0 OR n_req_not_acc = 0 OR NEW.required_outstanding < 1 OR n_pending > 0 THEN
            RAISE EXCEPTION 'partial needs at least one accepted recipient, at least one required recipient not accepted, none pending and required_outstanding >= 1';
        END IF;
    ELSIF NEW.state = 'rejected' THEN
        IF n_acc > 0 OR n_pending > 0 THEN
            RAISE EXCEPTION 'rejected is only for requests where no recipient was accepted and none is pending';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_esr_outcome BEFORE UPDATE ON public.email_send_requests
    FOR EACH ROW EXECUTE FUNCTION public.email_send_requests_outcome_check();

-- 4.2 recipients: immutable except outcome / provider_code, set once while the request is sending ----------------------
CREATE FUNCTION public.email_send_recipients_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE st text;
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'email_send_recipients rows are never deleted' USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF TG_OP = 'INSERT' THEN
        SELECT state INTO st FROM public.email_send_requests WHERE tenant_id = NEW.tenant_id AND id = NEW.request_id;
        IF st IS DISTINCT FROM 'queued' AND st IS DISTINCT FROM 'blocked' THEN
            RAISE EXCEPTION 'recipients are added only while the request is queued or blocked';
        END IF;
        RETURN NEW;
    END IF;
    IF NEW.id IS DISTINCT FROM OLD.id OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id OR NEW.request_id IS DISTINCT FROM OLD.request_id
       OR NEW.kind IS DISTINCT FROM OLD.kind OR NEW.address IS DISTINCT FROM OLD.address
       OR NEW.address_source IS DISTINCT FROM OLD.address_source OR NEW.person_id IS DISTINCT FROM OLD.person_id
       OR NEW.required IS DISTINCT FROM OLD.required THEN
        RAISE EXCEPTION 'immutable column of email_send_recipients changed' USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF NEW.outcome IS DISTINCT FROM OLD.outcome OR NEW.provider_code IS DISTINCT FROM OLD.provider_code THEN
        -- review concern 2: an outcome is written only by the worker that holds the request (state sending)
        SELECT state INTO st FROM public.email_send_requests WHERE tenant_id = NEW.tenant_id AND id = NEW.request_id;
        IF st IS DISTINCT FROM 'sending' THEN
            RAISE EXCEPTION 'a recipient outcome can change only while its request is sending (request is %)', st;
        END IF;
        -- review concern 3: pending and deferred (temporary failure) may still move; accepted, rejected and unknown are final
        IF OLD.outcome NOT IN ('pending', 'deferred') THEN
            RAISE EXCEPTION 'recipient outcome % is final', OLD.outcome;
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_esrcp_guard BEFORE INSERT OR UPDATE OR DELETE ON public.email_send_recipients
    FOR EACH ROW EXECUTE FUNCTION public.email_send_recipients_guard();

-- 4.3 attempts: insert-only; one forward update path; the stale-worker result lands only in late_* ----------------------
CREATE FUNCTION public.email_send_attempts_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    phase_rank_old int; phase_rank_new int;
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'email_send_attempts rows are never deleted' USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF TG_OP = 'INSERT' THEN
        IF NEW.phase <> 'claimed' OR NEW.outcome IS NOT NULL THEN
            RAISE EXCEPTION 'an attempt starts in phase claimed with no outcome';
        END IF;
        -- C-4: the attempt must belong to the claim that has just happened (same transaction as the claim UPDATE)
        IF NOT EXISTS (SELECT 1 FROM public.email_send_requests r
                        WHERE r.tenant_id = NEW.tenant_id AND r.id = NEW.request_id AND r.state = 'sending'
                          AND r.claim_seq = NEW.fence AND r.attempt_count = NEW.attempt_no AND r.claimed_by = NEW.worker_id) THEN
            RAISE EXCEPTION 'an attempt must match the current claim of a sending request (fence, attempt_no, worker)';
        END IF;
        -- owner decision 2026-12-13: the current verified (active) config of the request's own connection is authoritative at send time
        IF NOT EXISTS (SELECT 1 FROM public.email_send_requests r
                         JOIN public.mailbox_connections k ON k.tenant_id = r.tenant_id AND k.id = r.connection_id
                        WHERE r.tenant_id = NEW.tenant_id AND r.id = NEW.request_id AND k.active_config_id = NEW.connection_config_id) THEN
            RAISE EXCEPTION 'an attempt must use the active config of the request''s own connection';
        END IF;
        -- review concern 4: the sender recorded on the request must equal the config's sender (no silent change of sender address)
        IF NOT EXISTS (SELECT 1 FROM public.email_send_requests r
                         JOIN public.mailbox_connection_configs g ON g.tenant_id = r.tenant_id AND g.id = NEW.connection_config_id
                        WHERE r.tenant_id = NEW.tenant_id AND r.id = NEW.request_id AND lower(g.sender_address) = lower(r.sender_address)) THEN
            RAISE EXCEPTION 'the config sender address differs from the sender address pinned on the request';
        END IF;
        -- review concern 5: the credential generation of the attempt is the one that belongs to that exact config
        IF NOT EXISTS (SELECT 1 FROM public.mailbox_connection_configs g
                        WHERE g.tenant_id = NEW.tenant_id AND g.id = NEW.connection_config_id
                          AND g.credential_generation_id = NEW.credential_generation_id) THEN
            RAISE EXCEPTION 'the credential generation does not belong to the config used by this attempt';
        END IF;
        RETURN NEW;
    END IF;
    IF NEW.id IS DISTINCT FROM OLD.id OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id OR NEW.request_id IS DISTINCT FROM OLD.request_id
       OR NEW.attempt_no IS DISTINCT FROM OLD.attempt_no OR NEW.fence IS DISTINCT FROM OLD.fence
       OR NEW.idempotency_key IS DISTINCT FROM OLD.idempotency_key
       OR NEW.connection_config_id IS DISTINCT FROM OLD.connection_config_id
       OR NEW.credential_generation_id IS DISTINCT FROM OLD.credential_generation_id
       OR NEW.worker_id IS DISTINCT FROM OLD.worker_id OR NEW.started_at IS DISTINCT FROM OLD.started_at
       OR NEW.header_message_id IS DISTINCT FROM OLD.header_message_id THEN
        RAISE EXCEPTION 'immutable column of email_send_attempts changed' USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    phase_rank_old := array_position(ARRAY['claimed','connecting','handed_over','responded'], OLD.phase);
    phase_rank_new := array_position(ARRAY['claimed','connecting','handed_over','responded'], NEW.phase);
    IF phase_rank_new < phase_rank_old THEN
        RAISE EXCEPTION 'attempt phase never goes backwards';
    END IF;
    IF OLD.handed_over_at IS NOT NULL AND NEW.handed_over_at IS DISTINCT FROM OLD.handed_over_at THEN
        RAISE EXCEPTION 'handed_over_at is set once';
    END IF;
    IF OLD.outcome IS NOT NULL THEN
        -- finished: the outcome is final. Only a late result of the stale worker may be added, once, to an uncertain attempt.
        IF NEW.outcome IS DISTINCT FROM OLD.outcome OR NEW.finished_at IS DISTINCT FROM OLD.finished_at
           OR NEW.provider_code IS DISTINCT FROM OLD.provider_code OR NEW.provider_message_id IS DISTINCT FROM OLD.provider_message_id
           OR NEW.error_class IS DISTINCT FROM OLD.error_class OR NEW.phase IS DISTINCT FROM OLD.phase THEN
            RAISE EXCEPTION 'a finished attempt cannot change';
        END IF;
        IF OLD.late_outcome IS NOT NULL AND NEW.late_outcome IS DISTINCT FROM OLD.late_outcome THEN
            RAISE EXCEPTION 'late_outcome is set once';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_esa_guard BEFORE INSERT OR UPDATE OR DELETE ON public.email_send_attempts
    FOR EACH ROW EXECUTE FUNCTION public.email_send_attempts_guard();

-- 4.4 delivery reports: insert-only, only on the latest accepted request --------------------------------------------
CREATE FUNCTION public.email_delivery_reports_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r public.email_send_requests%ROWTYPE;
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        RAISE EXCEPTION 'email_delivery_reports rows are never changed' USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    SELECT * INTO r FROM public.email_send_requests WHERE tenant_id = NEW.tenant_id AND id = NEW.request_id;
    IF NOT FOUND OR r.state <> 'accepted' OR NOT r.is_latest THEN
        RAISE EXCEPTION 'a delivery report needs the latest accepted request';
    END IF;
    IF NEW.recipient_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM public.email_send_recipients x
         WHERE x.tenant_id = NEW.tenant_id AND x.id = NEW.recipient_id AND x.request_id = NEW.request_id) THEN
        RAISE EXCEPTION 'report recipient belongs to another request';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_edr_guard BEFORE INSERT OR UPDATE OR DELETE ON public.email_delivery_reports
    FOR EACH ROW EXECUTE FUNCTION public.email_delivery_reports_guard();

-- 4.5 configs: immutable settings, state machine -----------------------------------------------------------------------
CREATE FUNCTION public.mailbox_connection_configs_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'mailbox_connection_configs rows are never deleted' USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF TG_OP = 'INSERT' THEN
        IF NEW.state <> 'draft' THEN RAISE EXCEPTION 'a config starts as draft'; END IF;
        RETURN NEW;
    END IF;
    IF NEW.id IS DISTINCT FROM OLD.id OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id OR NEW.mailbox_id IS DISTINCT FROM OLD.mailbox_id
       OR NEW.connection_id IS DISTINCT FROM OLD.connection_id OR NEW.transport IS DISTINCT FROM OLD.transport
       OR NEW.auth IS DISTINCT FROM OLD.auth OR NEW.host IS DISTINCT FROM OLD.host OR NEW.port IS DISTINCT FROM OLD.port
       OR NEW.security IS DISTINCT FROM OLD.security OR NEW.username IS DISTINCT FROM OLD.username
       OR NEW.sender_address IS DISTINCT FROM OLD.sender_address
       OR NEW.credential_generation_id IS DISTINCT FROM OLD.credential_generation_id
       OR NEW.sent_copy_mode IS DISTINCT FROM OLD.sent_copy_mode
       OR NEW.max_per_minute IS DISTINCT FROM OLD.max_per_minute OR NEW.max_per_day IS DISTINCT FROM OLD.max_per_day
       OR NEW.max_concurrent IS DISTINCT FROM OLD.max_concurrent
       OR NEW.created_by_user_id IS DISTINCT FROM OLD.created_by_user_id OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'a connection config is immutable: create a new config instead' USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF NEW.state IS DISTINCT FROM OLD.state AND (OLD.state, NEW.state) NOT IN (
        ('draft', 'testing'), ('draft', 'discarded'),
        ('testing', 'verified'), ('testing', 'failed'), ('testing', 'discarded'),
        ('verified', 'active'), ('verified', 'discarded'),
        ('failed', 'discarded'),
        ('active', 'superseded')) THEN
        RAISE EXCEPTION 'forbidden config transition % -> %', OLD.state, NEW.state;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_mcc_guard BEFORE INSERT OR UPDATE OR DELETE ON public.mailbox_connection_configs
    FOR EACH ROW EXECUTE FUNCTION public.mailbox_connection_configs_guard();

-- 4.6 connection pointers: checked at COMMIT so the activation transaction may order its statements freely ----------
CREATE FUNCTION public.mailbox_connections_pointer_check() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE cur public.mailbox_connections%ROWTYPE;
BEGIN
    SELECT * INTO cur FROM public.mailbox_connections WHERE tenant_id = NEW.tenant_id AND id = NEW.id;
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF cur.active_config_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM public.mailbox_connection_configs c
         WHERE c.tenant_id = cur.tenant_id AND c.id = cur.active_config_id AND c.state = 'active') THEN
        RAISE EXCEPTION 'active_config_id must point at a config in state active';
    END IF;
    IF cur.candidate_config_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM public.mailbox_connection_configs c
         WHERE c.tenant_id = cur.tenant_id AND c.id = cur.candidate_config_id AND c.state IN ('draft', 'testing', 'verified')) THEN
        RAISE EXCEPTION 'candidate_config_id must point at a draft, testing or verified config';
    END IF;
    RETURN NULL;
END $$;

CREATE CONSTRAINT TRIGGER trg_mc_pointer_check AFTER INSERT OR UPDATE ON public.mailbox_connections
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION public.mailbox_connections_pointer_check();

-- 4.6b a config that leaves its state while a connection still points at it is refused at COMMIT
CREATE FUNCTION public.mailbox_connection_configs_pointer_recheck() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE cur_state text;
BEGIN
    SELECT state INTO cur_state FROM public.mailbox_connection_configs WHERE tenant_id = NEW.tenant_id AND id = NEW.id;
    IF EXISTS (SELECT 1 FROM public.mailbox_connections k
                WHERE k.tenant_id = NEW.tenant_id AND k.id = NEW.connection_id
                  AND ((k.active_config_id = NEW.id AND cur_state <> 'active')
                    OR (k.candidate_config_id = NEW.id AND cur_state NOT IN ('draft', 'testing', 'verified')))) THEN
        RAISE EXCEPTION 'a connection pointer still names config % which is now %', NEW.id, cur_state;
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER trg_mcc_pointer_recheck AFTER UPDATE OF state ON public.mailbox_connection_configs
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION public.mailbox_connection_configs_pointer_recheck();

-- 4.7 credential generations: identity immutable, versions only move forward --------------------------------------------
CREATE FUNCTION public.mailbox_credential_generations_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'mailbox_credential_generations rows are never deleted' USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF TG_OP = 'INSERT' THEN RETURN NEW; END IF;
    IF NEW.id IS DISTINCT FROM OLD.id OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id OR NEW.mailbox_id IS DISTINCT FROM OLD.mailbox_id
       OR NEW.kind IS DISTINCT FROM OLD.kind OR NEW.ssm_name IS DISTINCT FROM OLD.ssm_name
       OR NEW.created_by_user_id IS DISTINCT FROM OLD.created_by_user_id OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'immutable column of mailbox_credential_generations changed' USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF NEW.ssm_version < OLD.ssm_version OR NEW.rotation_seq < OLD.rotation_seq THEN
        RAISE EXCEPTION 'ssm_version and rotation_seq never go backwards';
    END IF;
    IF NEW.state IS DISTINCT FROM OLD.state AND (OLD.state, NEW.state) NOT IN (
        ('pending', 'candidate'), ('pending', 'failed'), ('pending', 'orphan'),
        ('candidate', 'verified'), ('candidate', 'failed'), ('candidate', 'orphan'),
        ('verified', 'active'), ('verified', 'failed'), ('verified', 'orphan'),
        ('active', 'superseded'), ('active', 'revoked')) THEN
        RAISE EXCEPTION 'forbidden credential generation transition % -> %', OLD.state, NEW.state;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_mcg_guard BEFORE INSERT OR UPDATE OR DELETE ON public.mailbox_credential_generations
    FOR EACH ROW EXECUTE FUNCTION public.mailbox_credential_generations_guard();

-- 4.8 template versions: only a draft is editable; published rows are frozen; never deleted once published ---------------
CREATE FUNCTION public.email_template_versions_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.state <> 'draft' THEN
            RAISE EXCEPTION 'only a draft template version can be deleted' USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        RETURN OLD;
    END IF;
    IF TG_OP = 'INSERT' THEN
        IF NEW.state <> 'draft' THEN
            RAISE EXCEPTION 'a template version starts as draft (system defaults are inserted as draft and published in the same transaction)';
        END IF;
        RETURN NEW;
    END IF;
    IF NEW.id IS DISTINCT FROM OLD.id OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
       OR NEW.template_key IS DISTINCT FROM OLD.template_key OR NEW.version IS DISTINCT FROM OLD.version
       OR NEW.origin IS DISTINCT FROM OLD.origin OR NEW.created_by_user_id IS DISTINCT FROM OLD.created_by_user_id
       OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'identity of a template version never changes' USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF OLD.state <> 'draft' AND (NEW.subject_blocks IS DISTINCT FROM OLD.subject_blocks
       OR NEW.body_blocks IS DISTINCT FROM OLD.body_blocks OR NEW.button_label IS DISTINCT FROM OLD.button_label
       OR NEW.content_sha256 IS DISTINCT FROM OLD.content_sha256 OR NEW.published_at IS DISTINCT FROM OLD.published_at
       OR NEW.published_by_user_id IS DISTINCT FROM OLD.published_by_user_id) THEN
        RAISE EXCEPTION 'a published template version is immutable' USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF NEW.state IS DISTINCT FROM OLD.state AND (OLD.state, NEW.state) NOT IN (
        ('draft', 'published'), ('published', 'retired'), ('published', 'withdrawn'), ('retired', 'withdrawn')) THEN
        RAISE EXCEPTION 'forbidden template version transition % -> %', OLD.state, NEW.state;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_etv_guard BEFORE INSERT OR UPDATE OR DELETE ON public.email_template_versions
    FOR EACH ROW EXECUTE FUNCTION public.email_template_versions_guard();

-- 4.8b active template pointer must name a published version of the same tenant and key -----------------------------
CREATE FUNCTION public.email_templates_pointer_check() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.active_version_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM public.email_template_versions v
         WHERE v.tenant_id = NEW.tenant_id AND v.template_key = NEW.template_key
           AND v.id = NEW.active_version_id AND v.state = 'published') THEN
        RAISE EXCEPTION 'the active template version must be published';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_et_pointer BEFORE INSERT OR UPDATE ON public.email_templates
    FOR EACH ROW EXECUTE FUNCTION public.email_templates_pointer_check();

-- 4.9 payloads: never updated; deleted only by the worker/reaper (plain DELETE is allowed on this table by design) ------
CREATE TRIGGER trg_esp_no_update BEFORE UPDATE ON public.email_send_payloads
    FOR EACH ROW EXECUTE FUNCTION public.email_refuse_update();

-- =====================================================================================================================
-- 5. Token-table extension (TR-02). Both personal-link tables get the same two columns.
-- =====================================================================================================================
ALTER TABLE public.application_access_tokens
    ADD COLUMN issued_kind           varchar(5),
    ADD COLUMN issued_by_request_id  bigint,
    ADD CONSTRAINT ck_aat_issued_kind CHECK (issued_kind IS NULL OR issued_kind IN ('email', 'copy')),
    ADD CONSTRAINT fk_aat_issued_by_request FOREIGN KEY (tenant_id, issued_by_request_id)
        REFERENCES public.email_send_requests (tenant_id, id) ON DELETE RESTRICT;

ALTER TABLE public.people_document_upload_tokens
    ADD COLUMN issued_kind           varchar(5),
    ADD COLUMN issued_by_request_id  bigint,
    ADD CONSTRAINT ck_pdut_issued_kind CHECK (issued_kind IS NULL OR issued_kind IN ('email', 'copy')),
    ADD CONSTRAINT fk_pdut_issued_by_request FOREIGN KEY (tenant_id, issued_by_request_id)
        REFERENCES public.email_send_requests (tenant_id, id) ON DELETE RESTRICT;

COMMIT;
