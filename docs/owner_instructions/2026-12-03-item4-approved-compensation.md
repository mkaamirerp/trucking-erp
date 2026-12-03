# Owner instruction 2026-12-03 — Good-base item 4

Verbatim:

```
TASK: Good-base item 4 (AGY P1-04): an approved application's compensation cannot be edited.
Basic test only. Read first: CLAUDE.md, docs/owner_instructions/INDEX.md,
docs/owner_instructions/2026-12-02-good-base-work-order.md. Save this instruction verbatim in
docs/owner_instructions/ with an INDEX row BEFORE starting. No assumptions: stop and ask if anything differs.

CHANGE (app/routers/application_onboarding.py, put_application_compensation_setup)
- Replace the status check (SUBMITTED or APPROVED) and the whole "app.person_id is set" branch that
  calls upsert_person_compensation_setup with the same guard the other setup cards use:
      _require_combined_setup_open(app)
  so the route only saves the setup JSON on a SUBMITTED application with no Person; anything else -> 409.
- After approval, compensation changes go only through People (PATCH /people/{person_id}/compensation-setup).
  Do not change that route.
- _require_combined_setup_open's two messages say "Driver setup"; it now guards employment, work
  details and compensation, so make them role-neutral (GR-6), e.g.
  "Setup can be edited only while the application is SUBMITTED; after approval use People." and
  "This application already has a person record; edit it in People."
- If upsert_person_compensation_setup's include_provisional=True path is now used by nothing, say so
  in the report; do not delete it in this item.

UI CHECK (read-only unless trivial)
- apps/web: does the application admin page still offer to save compensation after approval
  (putApplicationCompensationSetup)? If yes, report where. If hiding the Save button after approval
  is a one-line change, do it; otherwise report and leave it.

BASIC TEST
tools/run_tests.sh on the existing compensation-setup / onboarding test files that cover this route,
plus two new tests: (1) PUT compensation-setup on an APPROVED application -> 409 and nothing changes
in payees/compensation_profiles; (2) on a SUBMITTED application it still saves. Use TEST- data and
clean up through the app, not by direct database edits. Do not run the item 15 files.

DONE
Mark item 4 DONE with the hash in the work order. You are authorized to git commit and git push to main.
Rebuild the API (and the web image if the UI changed), docker image prune -f, confirm the containers
have the new code. One short report, then stop.
```
