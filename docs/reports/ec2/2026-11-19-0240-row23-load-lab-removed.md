# Row 23 — Load Lab code removed (not deployed)

- Branch `people-slice-1`; commit: see `git log -1` (code + report).
- Deleted 25 backend/script files (router, model, 2 schemas, 8 lab services, 3 critical_extraction_v11 services + schema, 3 scripts) and web `LoadLabPage.tsx`; removed `/loads/lab` route, `LOAD_LAB`, 14 `LoadLab*` items in `api.ts`, router registration, model import, `load_lab` in `authz/matrix.py`, stale comments.
- `extraction_field_learning` service: removed its 2 Lab-only functions and 2 dead helpers (they imported the deleted model); table, model, schema and router kept (owner default).
- Kept: 2 Lab DB tables (no migration), `docs/fixtures/load_lab/`, `load_lab_uploads` cleanup in `reset_signup.sh`.
- Verified: 10 failures in the parser/authz tests I ran, identical set to the baseline without my change (duplicate-precheck test DB error `DuplicatePrecheckUnavailable`; `test_authz_matrix` report diff); 47 other tests passed; web `tsc` 180 errors = baseline. Not deployed or rebuilt.
- Undone: drop migration for the 2 tables; fixture rename; Lab uploads folder on disk.
- Decisions: 1. Approve a drop-tables migration (check demo row counts first)? 2. Fix the 10 baseline-failing tests (separate task)?
