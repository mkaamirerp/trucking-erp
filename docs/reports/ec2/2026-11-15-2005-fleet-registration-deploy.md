# Fleet registration upload deployed to demo — branch people-slice-1, commit 9cd5c8e (+ this report)
- Preflight: FK rule now exempts `fk_tenant_users_person_id` (plain FK by design since the identity model); all other FK, orphan and cross-tenant checks unchanged.
- Rebuilt demo from people-slice-1 (scripts/rebuild.sh), `docker image prune -f`, disk 9.7 GB free.
- `tenant_upgrade_head.sh` on tenant_demo: preflight passed, cp01 -> fr01_registration_owner_names applied.
- Verified: API container up; tenant_demo at fr01 with owner columns present. Feature tests were passed earlier (55 + 3 + 60).
- Not done: your browser checklist (Demo > Fleet > Add Truck > Upload registration, see previous report). Other tenants not upgraded (only tenant_demo).
- Docs not updated: TENANT_IDENTITY_MODEL / old B19 note still mention the old rule.
Decisions: 1) Update the outdated docs now? 2) Upgrade other tenant DBs when ready?
