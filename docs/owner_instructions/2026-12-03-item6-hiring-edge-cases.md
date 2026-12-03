# Owner instruction 2026-12-03 — Good-base item 6

Verbatim:

```
TASK: Good-base item 6 (AGY P1-07): hiring edge cases. Basic test only.
Read first: CLAUDE.md, docs/owner_instructions/INDEX.md, docs/owner_instructions/2026-12-02-good-base-work-order.md,
docs/application_onboarding/MASTER.md. Save this instruction verbatim in docs/owner_instructions/ with an INDEX
row BEFORE starting. No assumptions: stop and ask if anything differs.

OWNER RULES (record in Onboarding MASTER):
- Invites are sent by EMAIL ONLY. No phone/SMS invites (cost and spam). Phone may still be collected as a
  contact field, never as the way to invite or to identify a duplicate.
- Employee ID gaps are acceptable only when approval fails at the final save; never because of a
  validation failure.

PART A — email-only invites (app/routers/application_onboarding_admin.py)
- InviteLinkRequest: email required; remove the "email or phone" rule; phone optional and only stored as
  contact. Same for invite-check (_invite_lookup): match by email only.
- Applicant form: check whether a submitted application can have an empty email. If yes, report where;
  if making it required is a one-line schema change, do it.
- UI: if the invite screen lets you invite with phone only, make email required there (small change only;
  otherwise report).

PART B — no burned Employee ID / no orphan documents (approval path:
app/services/people_directory/approval.py ~236-288, app/routers/application_onboarding.py ~2956-3017)
- Order the final approval so ALL validations (role, setup completeness, compensation, duplicates) run
  BEFORE assign_employee_number_on_first_approve and BEFORE any document is copied to permanent storage.
- Document copies: copy only after the database commit succeeds; if the copy then fails, report it the
  way the code already reports storage failures (do not undo the approval). If that order is not possible
  in this code, keep the copy before commit but delete the copied files when the transaction rolls back.
  Say which you did and why.

PART C — remove the double assignment of setup_status / current_workflow_lane in
_approve_person_application_impl (keep the final, correct values).

BASIC TEST (rolled-back transactions on demo, like items 4-5; not the item 15 files)
(1) invite with phone only -> 422; with email -> works.
(2) final approval that fails validation -> no Employee ID taken (sequence value unchanged) and no
    document copied.
(3) a successful approval still gets an Employee ID and its documents.

DONE
Mark item 6 DONE with the hash in the work order. You are authorized to git commit and git push to main.
Rebuild the API (and web if changed), docker image prune -f, confirm the containers have the new code.
One short report, then stop.
```
