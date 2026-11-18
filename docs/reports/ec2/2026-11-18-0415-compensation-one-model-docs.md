# Compensation: one model — decision recorded (docs only)
- Branch people-slice-1; commit: this report's commit (see git log). No code, migration or deploy.
- GPTMASTER.md: new durable decision 8 (one compensation model per Person, person_id-keyed, UUID+name checks, no employee number before approval, needs Payroll tables first); PC01 note updated.
- docs/payroll_settlements/MASTER.md: new §3A with the same definition and requirements for the payroll DB design; §4 "two rate systems" marked superseded.
- Findings recorded earlier: two models exist (legacy driver-keyed `pay_profiles`; pending-pc01 `payees` + `compensation_profiles` used by Onboarding and People).
- Left open: my Part B commit makes People compensation reads query `payees` (absent live) -> People detail can error; needs fail-safe fix (recommended: dormant, reads empty, writes 409). 5 tests in test_people_workspace_compensation.py still fail (missing payees / entitlement / Driver-based fixtures).
- Decisions: 1. Approve the fail-safe fix next? 2. Update/replace the 5 obsolete tests then or leave for payroll design?
