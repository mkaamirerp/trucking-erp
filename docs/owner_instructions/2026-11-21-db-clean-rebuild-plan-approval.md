# Owner instruction 2026-11-21 — Clean rebuild direction and plan approval (verbatim)

(The owner's direction after the interrupted tool call.)

ok we are changing the task now rather then saving the data we need to focus on fixing our database issue that we intially started its a dev you have afree hand with data because loosing data is not an issue fixing the problem is an issue once all done and we restart everything i do a first signup so it need to go as it should now extra alembic no two heads no migration issues comensation we are working on a design and we will crate all the tables vased on our new design so if comensation table hnder you delete them so tell me your plan

(The plan I presented: 1 one clean Platform baseline, delete legacy alembic/ + root alembic.ini + alembic_platform/history from the tree; 2 one clean Tenant baseline replacing the 160 tenant revisions, no exemptions; 3 models and migrations agree, autogenerate empty on both sides; 4 compensation: delete the 14 model-only payee/escrow models, create no tables; 5 provisioning + first-signup proof incl. interrupted retry; 6 the reset of trucking_erp and tenant_demo + API rebuild, only after the disposable proof; 7 final deliverable.)

## Owner's reply to the plan

1. Step 6: approved only after I review the disposable-DB proof. Stop before it.
2. Keep payees and compensation_profiles. Delete the 14 unused payee/escrow model
   classes only after proving nothing imports or uses them.
3. Yes — db-alignment only.

Add:
- Export global broker reference data (brokers, aliases, domains, known senders,
  related tables) and reload it via a seed script on every fresh Platform install.
- Prove provisioning seeds roles/permissions for every new company (no tenant_id=1
  hard-coding).
- tools/run_tests.sh must build Platform from the new baseline, not copy live schema.
- Full backup of trucking_erp and tenant_demo before step 6.
