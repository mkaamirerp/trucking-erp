# Owner instruction 2026-12-01 — GR-6 "Driver is a role, not a person": investigation + plan only

(Saved verbatim as received.)

TASK: Investigation + plan only. "Driver is a role, not a person" (GR-6) — find every place
the code treats driver as a kind of person, and plan the fix. NO code, schema, data or
migration changes in this task.

Read first: CLAUDE.md, AGENTS.md, docs/architecture/GOLDEN_RULES.md (GR-2, GR-5, GR-6),
docs/owner_instructions/INDEX.md, docs/people/MASTER.md, docs/application_onboarding/MASTER.md,
docs/payroll_settlements/MASTER.md §3, docs/bugs/AGY_PRIORITY_1_AUDIT_20261128.md,
docs/reports/ec2/RENAME_SHEET.md.
Save this instruction verbatim in docs/owner_instructions/ with an INDEX row before starting.

Owner's rule for this work:
- Payroll pays a PERSON (Employee ID + name), on terms HR/Onboarding approved
  (what, how much, how often). Payroll does not depend on the person's role.
- The role only decides where work data comes from (trips/miles for the driver role,
  hours for others). It never decides who is paid or on what terms.
- Employment kind is one of four: Employee, Owner-operator, Contractor, Staffing.

1. INVENTORY. Find every name that uses "driver" for something that belongs to the Person:
   enum values, DB columns/types/defaults/check constraints, models, schemas, services,
   API routes and request/response fields, frontend fields/labels, seeds, tests, docs.
   Must include at least: PayeeType.DRIVER, EMPLOYEE_DRIVER, CONTRACTOR_COMPANY_DRIVER,
   DRIVER_DEDUCTION, NOT_APPLICABLE_COMPANY_DRIVER, MANUAL_DRIVER, driver_operating_subtype,
   app/schemas/driver.py, operational_driver_display.py.
   For each: file:line, what it really means, and classify:
   A = person/employment/pay thing wrongly named driver (must change)
   B = truly driver-role only (licence, HOS, trip assignment, team driver) (keep)
   C = unsure (explain why).

2. IMPACT BY MODULE. For every A item, list who reads and writes it, per module:
   People, Onboarding/Applications, HR approval, Compensation/Payees, Payroll (what is left),
   Fuel, Tolls, Dispatch/Loads/Trips, Assets/Fleet, RBAC, Signup/Provisioning, Docs/Hire packets,
   Frontend screens. Say exactly what would break if the name/value changed, and how to fix it.

3. DUPLICATES. Where the same employment fact is stored twice (people vs person_work_details,
   AGY P1-01/02/03), list the copies and which code writes each.

4. PLAN. Propose the order of the fix in small slices (one module or contract per slice),
   each with: files touched, migration (one clean tenant revision on the reset DB; values
   to rename, no data to keep), tests to run via tools/run_tests.sh, how to prove it end
   to end in the real flow (hire a person -> approve -> compensation -> fuel/toll deduction
   reaches that person's payee), and rollback.
   Do NOT decide owner questions. List them separately, at least:
   - one Employment record (where employment kind and dates live) — options + trade-offs
   - payee types (Person vs owner-operator business) — options + trade-offs
   - new names for each A item — propose, owner approves.

5. RISKS. Anything that cannot be fixed by rename alone, anything touching Platform DB,
   external integrations, or the throwaway-only test group.

OUTPUT: write the report to docs/reports/ec2/2026-12-01-gr6-driver-role-plan.md
(owner asked for this report). You are authorized to git commit and git push that file
and the owner_instructions files ONLY, directly to main. Report the commit hash.
End with one short terminal summary: counts of A/B/C, number of slices, owner questions.
