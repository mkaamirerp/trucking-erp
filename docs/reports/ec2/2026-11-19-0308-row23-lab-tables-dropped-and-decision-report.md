# Row 23 DONE on demo + DECISION_REPORT.md removed

- Branch `people-slice-1`; commit: see `git log -1`.
- **Row counts before the permanent drop (tenant_demo):** `load_lab_extraction_runs` = 0, `load_lab_promote_audits` = 0 (counted twice, before the rebuild and right before the upgrade). Nothing was lost. Other company databases were NOT counted and NOT migrated (only demo).
- Deployed to demo with `scripts/rebuild.sh` (frontend, API, nginx images built; API healthy). This put the whole branch's undeployed work on demo (rows 1, 5, 17, 23 code). Then `tenant_upgrade_revision.sh pp23a_drop_load_lab_tables`: tenant_demo `pp05c` -> `pp23a`; 0 `load_lab*` tables remain.
- `DECISION_REPORT.md` deleted together with the test change: `_REPORT_PATH` removed from `matrix.py`, `write_decision_report(path)` takes an explicit path, the test writes to `tmp_path` and compares; `docs/rbac/MASTER.md` and the TODO line updated. Authz matrix/phase0/casbin-stored tests: 98 passed.
- Not verified: no browser or signed-in check of demo after the rebuild (curl to the public host returned 000 from this box); only container health.
- Open: other companies' Lab tables stay until they are migrated to pp23a; Lab upload files on disk (`load_lab_uploads/`).
- Decisions: 1. Do a signed-in demo check now (dev admin login)? 2. Migrate the other company databases to pp23a, and when?
