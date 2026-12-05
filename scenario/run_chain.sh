#!/usr/bin/env bash
# DEMO ONLY test run of Scenario 01 through the screens: four Trips, two PODs, miles, hours, draft pay run.
# Start from a reset (tools/scenario01_reset.sh). Stops at the first refused or missing step.
set -euo pipefail
cd "$(dirname "$0")"
F="$HOME/f01/browser/bin/python"
ALEX="TEST-Alex CityDriver"; BLAIR="TEST-Blair OwnerOperator"
q() { docker exec truckerp-postgres psql -U postgres -d tenant_demo -At -c "$1"; }
run() {  # one screen script; any HTTP error it reports stops the chain
  local out
  out=$($F "$@" 2>&1) || { echo "$out" | tail -4; echo "STOP: $*" >&2; exit 1; }
  if echo "$out" | grep -qE "\['[0-9]{3} "; then echo "$out" | grep -E "\['[0-9]{3} "; echo "STOP: $*" >&2; exit 1; fi
  echo "ok: $*"
}
assign() { run ui_assign.py "$@"; T=$(q "select trip_number from trips order by id desc limit 1"); IDS+=("$(q "select max(id) from trips")"); }
[ "$(q "select count(*) from trips")" = 0 ] || { echo "STOP: trips exist; reset first" >&2; exit 1; }
IDS=()

assign Dec-26-0004 "$ALEX" 101 TEST-T01
run ui_press.py "$T" "Confirm equipment in use" "Start Trip" "Confirm start"
run ui_press.py "$T" "Accept Custody"
run ui_stop.py "$T" "TEST Toronto Shipper" "Arrive" "Confirm arrival" "Depart" "Confirm departure"
run ui_press.py "$T" "select=TEST Toronto Yard" "select=on_trailer" "Handoff"
run ui_press.py "$T" "Confirm equipment in use" "Drop trailer" "Release driver"
run ui_press.py "$T" "Complete Trip"

assign Dec-26-0004 "$BLAIR" 201 TEST-T01
run ui_press.py "$T" "Confirm equipment in use" "Start Trip" "Confirm start"
run ui_press.py "$T" "Take Custody"
run ui_stop.py "$T" "TEST Boston Receiver" "Arrive" "Confirm arrival" "Start Unloading" "Confirm unloading started" "Complete Unloading" "Confirm unloading completed" "Depart" "Confirm departure"
run ui_press.py "$T" "Final Delivery" "Confirm final delivery"
run ui_pod.py Dec-26-0004 POD_TEST_RC_1001.pdf
run ui_press.py "$T" "Complete Trip"

assign Dec-26-0005 "$BLAIR" 201 TEST-T01
run ui_press.py "$T" "Confirm equipment in use" "Start Trip" "Confirm start" "Accept Custody"
run ui_stop.py "$T" "TEST Albany Shipper" "Arrive" "Confirm arrival" "Depart" "Confirm departure"
run ui_press.py "$T" "select=TEST Toronto Yard" "select=on_trailer" "Handoff"
# The trailer must be dropped before Complete Trip: a completed Trip offers no Drop button.
run ui_press.py "$T" "Confirm equipment in use" "Drop trailer" "Release driver"
run ui_press.py "$T" "Complete Trip"

assign Dec-26-0005 "$ALEX" 101 TEST-T01
run ui_press.py "$T" "Confirm equipment in use" "Start Trip" "Confirm start" "Take Custody"
run ui_stop.py "$T" "TEST Markham Receiver" "Arrive" "Confirm arrival" "Start Unloading" "Confirm unloading started" "Complete Unloading" "Confirm unloading completed" "Depart" "Confirm departure"
run ui_press.py "$T" "Final Delivery" "Confirm final delivery"
run ui_pod.py Dec-26-0005 POD_TEST_RC_1002.pdf
run ui_press.py "$T" "Confirm equipment in use" "Drop trailer" "Release driver"
run ui_press.py "$T" "Complete Trip"

$F ui_pay.py "${IDS[@]}"
