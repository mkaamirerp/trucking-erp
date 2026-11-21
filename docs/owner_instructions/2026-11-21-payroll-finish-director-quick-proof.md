# Owner instruction 2026-11-21 — Finish payroll removal, DIRECTOR job role, quick proof (verbatim)

Not approving step 6 yet.

1. Finish payroll removal as instructed: remove pay_periods, pay_profiles,
   pay_entries (models, routes, schemas, tests, UI pages) and the Payroll menu item.
   Docs and Cards belong to payroll — their removal is approved.
   Keep payees and compensation_profiles and the payroll.* capability names.
2. New owner decision (2026-11-21, docs/people/MASTER.md person_roles): add DIRECTOR
   as the 9th job role. At signup, provisioning gives the owner job role DIRECTOR,
   Owner (full) access and Employee ID 300.
3. Quick proof only — do NOT run the full test suite: on disposable databases,
   fresh install Platform + Tenant, start the API, sign up and provision one company
   with no errors, and confirm the owner has DIRECTOR, Owner access and Employee ID 300.
Then stop and report.
