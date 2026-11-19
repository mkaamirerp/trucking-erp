# Row 23 — Load Lab removal: dependency review (STOPPED, report-first per TODO.md)

- Branch `people-slice-1`; no code changed; commit: see `git log -1`.
- Remove (no outside user): `routers/load_lab.py` + `main.py` registration; `models/load_lab.py` (+`models/__init__.py`); `schemas/load_lab*.py` (2); `services/load_lab*.py` (9); `critical_extraction_v11_*` (3 services + 1 schema, used only by Lab files); 2 scripts in `app/scripts`; `tools/run_load_lab_contract_pair_eval.py`; web `LoadLabPage.tsx`, `/loads/lab` route, `LoadLab*` calls in `api.ts`, `LOAD_LAB` in `routes.ts` (no menu link exists).
- Edit, not delete: `authz/matrix.py` line 42 (route list), `dev_purge_loads_and_trips.py` docstring, `tools/reset_signup.sh` + `tests/test_reset_signup_protections.py` (`load_lab_uploads` folder cleanup), stale Lab comment in `LoadWorkspacePage.tsx:1334`.
- Keep: `docs/fixtures/load_lab/` (5 production-parser tests read it; rename later); `test_load_document_parse_guarded.py:425` and `test_openai_chat_json_schema.py:242` assert the parser has NO Lab import (still true).
- Shared piece: `extraction_field_learning` (model, service, schema, `platform_extraction_learning` router) has a `load_lab_run` origin; only Lab writes it, so after removal it records nothing. Table has no FK to Lab.
- Database: 2 Lab tables (`load_lab_extraction_runs`, `load_lab_promote_audits`) from tenant migrations `k9j8…`, `l9a8…`, `m8n7…`, `v0a1…`; needs a NEW drop migration. I did not look at live data (no DB access taken).
- Verified: read-only grep; production parser imports no Lab code. No tests run.
- Decisions:
  1. Approve removing code listed above (one commit, then module tests)?
  2. Keep `extraction_field_learning` as is (origin unused) or remove with Lab?
  3. Approve a new tenant migration that drops the 2 Lab tables, and may I check row counts on demo first? Export or discard existing runs?
  4. Rename `docs/fixtures/load_lab/` now or later?
