# Row 17 — Access Policies page → Casbin: STOPPED for owner decision

- Branch `people-slice-1`; no code changed. Commit: see git log for this report.
- Rename already done (`44a04a4`); only "connect to Casbin" remained.
- Not started because `TODO.md` RBAC Design says "Owner discussion first; no code until approved". `docs/rbac/MASTER.md` calls the stored-policy RBAC legacy.
- Fact: the page reads/writes DB tables via `/rbac` admin API (`rbac_admin_service`, `rbac_*`); Casbin today is static files (`app/authz/casbin/policy.csv`), shadow-only, with no per-company storage and no per-person add-ons/deny.
- Verified: read-only review of docs and code; no tests run (nothing changed). Disk 9.5 GB free.
- Decisions needed:
  1. Where do company-editable Access Policies live (MASTER §6): DB table feeding a Casbin adapter, or files?
  2. Keep the current page layout (Off/View/Edit matrix) and map each cell to Casbin resource/action pairs from `catalog.py`?
  3. Is deleting the legacy stored-RBAC code (TODO list) part of row 17 or separate?
  4. Until decided, should row 17 stay PARTIAL, or become DONE as a rename-only row?
- Owner answer 2026-11-19: Q1 = policies live in a DB table (per company). Q2-Q4 still open.
