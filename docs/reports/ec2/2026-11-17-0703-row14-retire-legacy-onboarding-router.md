# Sheet #14 — legacy `onboarding.py` (/api/v1/onboarding/driver-license/*) retired

- Branch `people-slice-1`; code commit `3e792f80f2beaeb898e6d52aa477588cd94fd09b`.
- Checked first: the module is marked LEGACY_ONBOARDING_2026Q1 (old existing-driver flow); no web, script, tool or other code calls the two routes; `schemas/onboarding.py` was used only by this router. The confirm route was the only writer through it to the legacy `drivers` row + `driver_profiles` mirror.
- Changed: deleted `app/routers/onboarding.py` and `app/schemas/onboarding.py`; removed import/`include_router` in `app/main.py`; removed the 2 route entries from `tests/test_authz_route_inventory.py` and the confirm row from `tests/test_driver_write_admin_gate.py`. The helper services it used are still used elsewhere and untouched.
- Verified: route set diff = exactly 2 operations removed (`POST /api/v1/onboarding/driver-license/confirm`, `.../ocr`; 444 → 442 with #33); 5 test files 12 failed / 13 passed, same failing IDs as before (pre-existing).
- Deployed together with #33 and #18 (see below).
