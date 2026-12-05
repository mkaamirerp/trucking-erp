-- TEST TOOL, DEMO ONLY, NEVER PRODUCTION. Run through tools/scenario01_reset.sh.
-- Clears what dispatching and pay created, so the same loads can be dispatched again.
-- Fuel and toll imports are NOT touched; deleting pay lines makes them available to the next pay run.
\set ON_ERROR_STOP on
BEGIN;
DELETE FROM pay_statement_lines WHERE true;
DELETE FROM pay_statements WHERE true;
DELETE FROM pay_runs WHERE true;
DELETE FROM load_pod_reviews WHERE true;
DELETE FROM load_pod_evidence WHERE true;
DELETE FROM trip_miles WHERE true;
DELETE FROM work_hours WHERE true;
DELETE FROM future_movement_plan_loads WHERE true;
DELETE FROM future_movement_plans WHERE true;
DELETE FROM load_dispatch_instructions WHERE true;
UPDATE loads SET status = 'ready', custody_owner = 'unknown', custody_placement = 'unknown', custody_trip_id = NULL,
    custody_terminal_id = NULL, custody_trailer_id = NULL, custody_since_at = NULL, last_custody_event_id = NULL,
    active_trip_id = NULL, active_dispatch_trip_id = NULL, truck_id = NULL, trailer_id = NULL, person_id = NULL,
    trip_number = NULL WHERE true;
UPDATE load_stops SET arrived_at = NULL, departed_at = NULL WHERE true;
UPDATE trailers SET placement_confidence = 'unknown', placement_terminal_id = NULL, placement_confirmed_at = NULL,
    placement_version = 0 WHERE true;
DELETE FROM load_stop_actions WHERE true;
DELETE FROM load_custody_events WHERE true;
DELETE FROM trip_loads WHERE true;
DELETE FROM trips WHERE true;
DELETE FROM dispatch_trips WHERE true;
DELETE FROM equipment_current_attachments WHERE true;
COMMIT;
