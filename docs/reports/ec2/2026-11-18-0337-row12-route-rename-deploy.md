# Row 12: route rename + deploy
- Branch people-slice-1; commit: this report's commit (see git log).
- Renamed route/func combined-driver-approve-readiness -> combined-approve-readiness (router, web api.ts, route inventory test).
- Rebuilt and deployed API + nginx (web built first); image prune run (0 B reclaimed); 9.3 GB free before.
- Verified: tests/test_authz_route_inventory.py 1 failed, identical failure without my change (rbac routes, pre-existing); web build OK; API container healthy and contains only the new route name. HTTP probe inconclusive (400 on both, no tenant).
- Not done: stale mentions in docs/application_onboarding/MASTER.md and docs/rbac/CASBIN_ROUTE_CHECKLIST.md; Part B STOP report.
- Decisions: 1. Update those two docs? 2. Write the Part B STOP report now?
