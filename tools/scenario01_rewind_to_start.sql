-- TEST TOOL, DEMO ONLY, NEVER PRODUCTION. One-time rewind of Scenario 01 to its start state, used to make the baseline.
-- Run once on tenant_demo on 2026-12-05 (owner OK). audit_events is append-only and is not touched.
-- Counters (trip numbers, id sequences) are not reset.
\set ON_ERROR_STOP on
BEGIN;
DELETE FROM pay_statement_lines WHERE true;
DELETE FROM pay_statements WHERE true;
DELETE FROM pay_runs WHERE true;
DELETE FROM load_pod_reviews WHERE true;
DELETE FROM load_pod_evidence WHERE true;
DELETE FROM trip_miles WHERE true;
DELETE FROM work_hours WHERE true;
UPDATE loads SET custody_owner = 'unknown', custody_placement = 'unknown', custody_trip_id = NULL,
    custody_terminal_id = NULL, custody_trailer_id = NULL, custody_since_at = NULL, last_custody_event_id = NULL,
    active_trip_id = NULL, active_dispatch_trip_id = NULL, truck_id = NULL, trailer_id = NULL, person_id = NULL,
    trip_number = NULL WHERE true;
UPDATE load_stops SET arrived_at = NULL, departed_at = NULL WHERE true;
DELETE FROM load_stop_actions WHERE true;
DELETE FROM load_custody_events WHERE true;
DELETE FROM trip_loads WHERE true;
DELETE FROM trips WHERE true;
DELETE FROM equipment_current_attachments WHERE true;
DELETE FROM toll_transactions WHERE true;
DELETE FROM toll_manual_entry_stages WHERE true;
DELETE FROM toll_source_batches WHERE true;
DELETE FROM fuel_transactions WHERE true;
DELETE FROM fuel_source_controls WHERE true;
DELETE FROM fuel_source_batches WHERE true;
DELETE FROM fuel_manual_entry_stage WHERE true;
DELETE FROM fuel_bvd WHERE true;
COMMIT;
