# Row 8 — `app/services/people_workspace.py` dependency review (no code moved)

> **DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person; driver is a role (`person_roles`).

- Size: 2,383 lines, 71 top-level functions; the router is already `people_directory.py`; schema file `schemas/people_workspace.py` (592 lines) still has the old name.
- Callers (non-test): `application_onboarding.py` (18 functions), `people_directory.py` (17), `people_documents.py` (8), `drivers.py`, `dashboard.py`, `loads.py`, `trips.py` (2–3 each), `person_application_tax_pii.py`, `person_credentials.py`, `pay_runs.py`; ~14 test files. 14 functions have no outside caller (helpers).
- Natural groups (line ranges) for a later split: (1) hire/approval + employee number (65–180, 475–525, 1249–1640) ; (2) directory read models + search/status (824–1166, 1083–1144); (3) audit (578–667, 1166–1249); (4) documents + hire packet (1640–2383, ~740 lines, the biggest); (5) driver-role read models used by dispatch/loads/trips (179–410, 753–770) — these are the ones that leave when row 29 and row 5 land.
- Risks: circular import comment in `operational_driver_display.py`; `build_people_detail_out` (211 lines) pulls compensation, credentials, documents together; the split must keep the public import path stable (re-export) so 14 test files and 10 routers keep working.
- Proposed plan (needs approval before moving code): create `app/services/people_directory/` package, move group by group, keep `people_workspace.py` as a thin re-export until all callers are updated, rename `schemas/people_workspace.py` → `people_directory.py`. Order: documents/hire packet first (isolated), then audit, then approval, last the read models after row 5.
- Not done: no code moved, no rename of the service/schema file (owner chose review only).
