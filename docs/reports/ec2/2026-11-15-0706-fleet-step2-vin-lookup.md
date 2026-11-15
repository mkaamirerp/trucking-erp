# Fleet step 2: Look up VIN — branch people-slice-1 (not deployed; no migration/config/Load/parser changes)
Commit: see `git log` (report committed with the work).
- New `GET /api/v1/trucks/vin-lookup/{vin}` (before `/{truck_id}`), bound assets.trucks/manage (one line in `app/authz/routes.py`); new `app/services/fleet_vin_lookup.py` calls NHTSA DecodeVinValues from the API (8 s timeout), sends only the VIN.
- Rate limit: existing `SlidingWindowLimiter` class, own bucket 60 per 10 min per tenant (429); `rate_limit.py` untouched.
- Invalid VIN (not 17 / I,O,Q / non-alphanumeric) -> 422 with no outbound call. Timeout/HTTP/JSON error -> 200 status "unavailable"; undecodable VIN -> status "not_decoded" with NHTSA text. No 500s.
- Mapping: year, make, model (ALL CAPS -> normal case), engine make/model, HP, fuel (diesel/gas/cng/electric or blank); body class + weight class text only; never gvwr_lbs or axles.
- Web: `VinLookupButton` on Add Truck (7 fields) and Add Trailer (year/make/model); fills only blank fields, lists filled fields + info lines; disabled while VIN has a warning unless "Look up anyway" is ticked; never blocks saving.
- Tests (tools/run_tests.sh): new test_fleet_vin_lookup 27 + test_fleet_step1_rules 67 = 94 passed; authz inventory+matrix: same 2 failures as untouched base. vitest fleetForm 10 passed (3 new). tsc: 2 old FleetPage errors (lines 166, 206), none new.
- Live (read-only, inside truckerp-api, new module piped in, sample VIN 1XKYD49X9FJ973044): all filled — 2015 Kenworth T680, Cummins ISX, 400 hp, diesel; Truck-Tractor, Class 8.
- Deploy: usual only (`npm run build`, `docker compose build --no-cache truckerp-nginx` + API rebuild, `up -d`, `docker image prune -f`); egress to vpic.nhtsa.dot.gov:443 already worked from the container.
Decisions: 1) Trailer users with trailers.manage but not trucks.manage get 403 on lookup (binding follows your spec) — add a trailer binding? 2) Rate limit is per process in memory; OK for single instance?
