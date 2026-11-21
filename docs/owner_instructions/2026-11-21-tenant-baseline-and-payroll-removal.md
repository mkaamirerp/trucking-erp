# Owner instruction 2026-11-21 — Tenant baseline, roles proof, payroll router removal, db_full_audit (verbatim)

Not approving step 6 yet.

1. Build the clean Tenant baseline as planned (step 2): one root revision replacing
   all 160 revisions, from the current models, minus the junk you listed. History is
   not needed (owner decision). Remove the hash pins and audit tooling it makes obsolete.
2. Prove provisioning seeds roles and permissions for every new company (two-company
   test, both have their roles; no tenant_id=1).
3. Remove app/routers/pay_runs.py and the 7 payroll models it and autogenerate hide
   (PayDocument, ChargeCategory, PayRunOverride, PayeePayoutPreference, PayoutRail,
   pay_runs, pay_run_items), after proving nothing else uses them. Keep payees and
   compensation_profiles.
4. Fix or retire scripts/db_full_audit.sh so nothing references removed objects.
Then report, and stop before step 6.
