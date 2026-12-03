# Owner instruction 2026-12-03 — Good-base item 8a

Verbatim:

```
TASK: Good-base item 8a (GR-6 A10, A11 + owner "Approve check", backend only). Basic test only.
Read first: CLAUDE.md, docs/owner_instructions/INDEX.md, docs/owner_instructions/2026-12-02-good-base-work-order.md,
docs/application_onboarding/MASTER.md section "Approve check — Fix / Ignore / Request", GOLDEN_RULES GR-6.
Save this instruction verbatim in docs/owner_instructions/ with an INDEX row BEFORE starting. Split item 8
in the work order into 8a (backend) and 8b (screen + Request email). No assumptions: stop and ask if anything
differs. Read every test file before running it on demo.

PART A — no default role (A10)
Remove every silent DRIVER default for the ROLE (requested_role_code): DB server_default (new tenant revision
on the current head; move the pin), model person_application.py, schemas application_onboarding.py
(99,103,214-215), admin invite application_onboarding_admin.py (274,285), approval.py:37 (`raw or "DRIVER"`),
router fallbacks application_onboarding.py:1281, 2343. An application may have no role until approval; the
Approve check makes it must-fix. Leave application_type (which FORM) as it is and say in the report where it
still defaults to DRIVER — owner decides later.

PART B — one Approve check (A11), every application type, both modes
- New service function (e.g. app/services/approve_check.py) that returns ALL problems, never stops at the
  first: list of {code, field, level, message} with level = MUST_FIX | IGNORABLE | REQUESTABLE.
- Classification (owner, Onboarding MASTER):
  MUST_FIX: job role, employment kind (Company/Owner-Operator), first name, last name, email,
            possible duplicate person (reuse the existing duplicate logic).
  IGNORABLE: compensation incomplete (incl. pay frequency, rates, deductions), optional details.
  REQUESTABLE: missing documents.
  Any OTHER check you find in today's code (e.g. Driver Setup for the Driver form, licence data):
  do NOT classify it yourself — list it as an owner question with what it guards; keep today's behaviour
  for it until answered.
- New role-neutral endpoint GET /applications/{id}/approve-check -> {ready, items[]}, for Combined approve
  AND Segmented hr-approve. Keep the old combined-approve-readiness endpoint working unchanged until 8b.
- Approve (both: Combined approve, Segmented hr-approve) accepts an optional list of ignored codes.
  It refuses (409, with the full list) if any MUST_FIX is open, or any IGNORABLE/REQUESTABLE is open and
  not in the ignored list. It runs BEFORE any Employee ID or document copy (item 6 order stays).
  The ignored codes go into the required "application approved" audit row.
- No new tables or columns. If "incomplete" needs storage beyond the audit row, stop and report.

BASIC TEST (rolled-back transactions on demo; no item 15 files)
(1) invite without a role -> saved with no role; approve-check lists role as MUST_FIX.
(2) approve-check returns several problems at once.
(3) approve with an open MUST_FIX -> 409, nothing written, no Employee ID taken.
(4) approve with compensation missing and its code ignored -> succeeds; the audit row lists it.
(5) same without ignoring -> 409.
(6) a non-driver application (e.g. DISPATCHER) goes through the same check.
Migration up/down: --throwaway for that test only; name it.

DONE
Mark 8a DONE (or PARTIAL with owner questions) in the work order. You are authorized to git commit and
git push to main and apply the revision on demo with the usual wrapper. Rebuild the API, docker image
prune -f, confirm the container has the new code and demo is at the new head. One short report, then stop.
```
