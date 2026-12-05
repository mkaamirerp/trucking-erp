Owner instruction 2026-12-05 (night run) — fix Claude's onboarding / People bug findings

Owner is asleep. Fix every finding below in order. If a finding needs an owner
decision, do NOT guess: skip it, write the question in the report, move on.
Finish the open worker-type instruction first.

LOGIC BUGS (code)
1. No E/O series — DONE already (O308). Only confirm IDs show the letter everywhere.
2. Driver Inc. is saved on the Person as company_driver (hiring_terms.py
   save_terms: "owner_operator" if setup == "oo" else "company_driver"). The three
   driver types exist only on the hiring screen. The Person must store all three
   (EMPLOYEE, DRIVER_INC, OWNER_OPERATOR) so Payroll never treats Driver Inc. as
   an employee (T4/CPP/EI). Prove with Nadia Costa O308.
3. Compensation has no currency field. Add currency (CAD/USD, ISO) to the approved
   pay terms and the hiring screen; pay runs show earnings with currency.
4. Non-drivers are forced to "Company" (pay_setup returns "emp" for every
   non-driver), but Onboarding §1.9 says Company or Owner-Operator.
   OWNER DECISION NEEDED — skip, ask.
5. Hiring no longer fills driver details (long haul/local, team) since the Driver
   Setup card was removed. Restore them for DRIVER applications, then check a new
   hire passes Dispatch eligibility (People MASTER §4) and can be assigned a trip.
6. Escrow required for every driver — NOT A BUG (owner decided escrow applies to
   all drivers). No change.

CONFIRM BOX (ApplicationOnboardingAdminDetailPage.tsx line ~1343)
   Remove: "active driver who can be assigned to trips" (GR-6; Hired is not ready
   to work), "the applicant link keeps working" (links are revoked), "stays
   pending until you mark onboarding complete" (Combined completes it). Wording
   must fit every role. Update its test.

DOCS FIGHTING EACH OTHER (one pass; delete old text, never leave two logics)
7. Employee ID: Onboarding §1.5 says "300"; must be E300 / O series, one shared counter.
8. "Driver on payroll" → "Company driver" in every doc.
9. Non-driver kinds: Onboarding §1.9 (Company or O/O) vs Approve check
   ("others: Company"). Waits on finding 4 — skip, ask.
10. Out of date in Onboarding MASTER: §2 still describes the Configure tab and
    Driver Setup card; §1.12 says deductions NOT BUILT; header says "Combined
    approval is final hire" (now 7 stages). Update to what is built.
11. Status words: docs say Hired → Awaiting start / Not ready / Ready for work, but
    People status is only ACTIVE / SUSPENDED / DISABLED. OWNER DECISION NEEDED —
    skip, ask.
12. Driver Inc. needs corporation legal name, BN, HST (People §1A item 2) but the
    application form never asks. Add them to the Driver Inc. form; save to the
    payee as Pay to: Business.

ALSO (from the People screen)
13. All people "Type" column shows "—" for everyone. Show Company / Driver Inc. /
    Owner-operator. Depends on finding 2.

Rules:
- Save this instruction verbatim under docs/owner_instructions/ and add an INDEX row first.
- Work on foundation/scenario-01 only.
- No direct Demo data changes; hire only through screens or API.
- Data on Demo looks real: real-looking names, every field filled, no TEST- names.
- Read every test file before running it; destructive tests only with --throwaway.
- Run each touched test file before and after your change; report any new failure.
- Commit and push to foundation/scenario-01 after each finding. You are authorized
  to run git commit and git push. docker image prune -f after every build;
  check df -h / before long runs.
- End with ONE short report: findings 1–13 as DONE / PARTIAL / NOT DONE / SKIPPED
  (with the question), commit hashes, newly failing tests.
