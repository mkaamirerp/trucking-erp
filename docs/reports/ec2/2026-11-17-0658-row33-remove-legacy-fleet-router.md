# Sheet #33 — legacy `app/routers/fleet.py` (GET /api/v1/fleet) removed

- Branch `people-slice-1`; code commit `70721a226dfc3be4b3302803ba1a62028dad7288`.
- Verified first: `fleet.py` only returned all of the tenant's trucks (newest first, unpaginated, TruckResponse) — a subset of `GET /api/v1/trucks`; its own docstring says "Legacy fleet list… use /api/v1/trucks"; no web, test, script, or other code calls `/api/v1/fleet` (the `/fleet` screen route is a separate frontend page and is untouched).
- Changed: deleted `app/routers/fleet.py`; removed its import and `include_router` from `app/main.py`. `app/routers/fleet.py.bak.20260103_034419` kept (sheet #36).
- Verified: route set diff = exactly one operation removed (`GET /api/v1/fleet`; 444 → 443); targeted tests (fleet registration, authz matrix/inventory/phase0/shadow, trucks/trailers) 6 failed / 182 passed, same 6 failing IDs as untouched code (pre-existing).
- Not deployed in this commit (see the batch report).
- Decision for owner: 1. Any dashboard/script outside this repo that calls /api/v1/fleet? (none found in this repo).
