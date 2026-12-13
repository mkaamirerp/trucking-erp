-- HISTORICAL: these corrections are now folded into physical_design_v3.sql. Do NOT apply on top of the revised file.
-- PROPOSED CORRECTIONS to docs/email/physical_design_v3.sql found by the disposable validation of 2026-12-13.
-- Additive: apply AFTER physical_design_v3.sql. physical_design_v3.sql itself is NOT edited (it is one of the four preserved
-- uncommitted email files). Each correction names the check in docs/email/validation/run_validation.py that failed before it.
-- STATUS: applied and re-tested ONLY on the disposable PostgreSQL 15.7 container. Not an Alembic revision. Not applied anywhere else.
BEGIN;

-- C-1 (checks: static audit CHECK-vs-width, 'business_record' can be stored).
-- ck_esrcp_source allows 'business_record' (15 characters) but the column was varchar(14): the value could never be stored.
ALTER TABLE public.email_send_recipients ALTER COLUMN address_source TYPE varchar(16);

-- C-2 (checks: test 12 'DB refuses accepted while a required recipient was rejected', G3).
-- The request outcome must agree with its recipients at the moment it leaves 'sending' (TR-07: never complete success when a
-- required recipient was refused). Recipient outcomes are written first, in the same transaction as the request outcome.
CREATE FUNCTION public.email_send_requests_outcome_check() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    n_pending int; n_req_not_acc int; n_acc int;
BEGIN
    IF NOT (OLD.state = 'sending' AND NEW.state IN ('accepted', 'partial', 'rejected')) THEN
        RETURN NEW;
    END IF;
    SELECT count(*) FILTER (WHERE outcome = 'pending'),
           count(*) FILTER (WHERE required AND outcome <> 'accepted'),
           count(*) FILTER (WHERE outcome = 'accepted')
      INTO n_pending, n_req_not_acc, n_acc
      FROM public.email_send_recipients WHERE tenant_id = NEW.tenant_id AND request_id = NEW.id;
    IF NEW.state = 'accepted' THEN
        IF n_pending > 0 OR n_req_not_acc > 0 THEN
            RAISE EXCEPTION 'accepted needs every required recipient accepted and none pending (% not accepted, % pending)', n_req_not_acc, n_pending;
        END IF;
        IF NEW.recipient_scope = 'all' AND NEW.required_outstanding <> 0 THEN
            RAISE EXCEPTION 'accepted with recipient_scope all must have required_outstanding 0';
        END IF;
    ELSIF NEW.state = 'partial' THEN
        IF n_acc = 0 OR n_req_not_acc = 0 OR NEW.required_outstanding < 1 THEN
            RAISE EXCEPTION 'partial needs at least one accepted recipient, at least one required recipient not accepted and required_outstanding >= 1';
        END IF;
    ELSIF NEW.state = 'rejected' THEN
        IF n_acc > 0 THEN
            RAISE EXCEPTION 'rejected is only for requests where no recipient was accepted';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_esr_outcome BEFORE UPDATE ON public.email_send_requests
    FOR EACH ROW EXECUTE FUNCTION public.email_send_requests_outcome_check();

-- C-3 (checks: G1, G2a, G2b). The deferred pointer check read NEW of the queued event, which is stale when the same
-- transaction changes the row again; it also never re-ran when a config left its state. It now reads the CURRENT rows.
CREATE OR REPLACE FUNCTION public.mailbox_connections_pointer_check() RETURNS trigger LANGUAGE plpgsql AS $$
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

-- C-5 (check: G7). The RFC 5322 Message-ID header that WE generate before hand-over. The design stored only the provider-returned id
-- (provider_message_id). Roundcube (rcmail->gen_message_id) and Mailspring (Message.headerMessageId, set when the draft is created)
-- both fix the Message-ID before sending; it is what lets an uncertain send be looked up later (Sent-folder search, bounce matching,
-- reply threading) without depending on a provider response that never arrived. Nullable here so the migration needs no backfill; the
-- worker library must always set it at claim. Immutable once written (see the guard below).
ALTER TABLE public.email_send_attempts ADD COLUMN header_message_id varchar(255);
CREATE UNIQUE INDEX uq_esa_header_message_id ON public.email_send_attempts (tenant_id, header_message_id) WHERE header_message_id IS NOT NULL;

-- C-4 (checks: G4a, G4b). An attempt row may only be inserted for the current claim of a sending request.
CREATE OR REPLACE FUNCTION public.email_send_attempts_guard() RETURNS trigger LANGUAGE plpgsql AS $$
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

COMMIT;
