# Owner instruction 2026-12-03 — Good-base item 16

Verbatim:

```
TASK: Good-base item 16 (GPT review, verified): two small holes. Basic test only.
Read first: CLAUDE.md, docs/owner_instructions/INDEX.md, docs/owner_instructions/2026-12-02-good-base-work-order.md
(item 16). Save this instruction verbatim in docs/owner_instructions/ with an INDEX row BEFORE starting.
No assumptions: stop and ask if anything differs. Read every test file before running it on demo.

PART A — compensation save must lock like approval
app/routers/application_onboarding.py put_application_compensation_setup uses
_get_person_application_admin_or_404 (no lock); approval uses _get_person_application_admin_for_update_or_404.
Change the compensation save to the FOR UPDATE variant, so a save and an approval of the same application
run one after the other, never interleaved. Check setup-employment and setup-work-details already lock
(they should); say so.
Test (--throwaway, two sessions): session 1 locks the application for approval and approves; session 2's
compensation save waits, then gets 409 because the application is no longer SUBMITTED; nothing saved.

PART B — audit_events cannot be truncated
New tenant revision on the current head: a statement-level trigger
  BEFORE TRUNCATE ON public.audit_events FOR EACH STATEMENT -> raise exception (same message style as the
  existing append-only function; reuse it if it works for statement triggers, otherwise a second function).
Downgrade drops it. Move the pin.
Test (--throwaway): TRUNCATE audit_events is refused. Migration up/down: --throwaway; name it.

DONE
Mark item 16 DONE with the hash in the work order. You are authorized to git commit and git push to main and
apply the revision on demo with the usual wrapper. Rebuild the API, docker image prune -f, confirm the container
has the new code and demo is at the new head. One short report, then stop.
```
