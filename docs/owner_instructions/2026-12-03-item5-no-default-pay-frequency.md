# Owner instruction 2026-12-03 — Good-base item 5

Verbatim:

```
TASK: Good-base item 5 (AGY P1-06): no silent BIWEEKLY default anywhere. Basic test only.
Read first: CLAUDE.md, docs/owner_instructions/INDEX.md, docs/owner_instructions/2026-12-02-good-base-work-order.md,
docs/payroll_settlements/MASTER.md §3 (pay frequency has no default; owner rule).
Save this instruction verbatim in docs/owner_instructions/ with an INDEX row BEFORE starting.
No assumptions: stop and ask if anything differs.

OWNER RULE: pay frequency (settlement_frequency) is always chosen by a person. No default in the API,
the model, the database or the screen. Missing = error, never BIWEEKLY.

CHANGES
1. app/schemas/person_compensation_setup.py:65 — make settlement_frequency required:
       settlement_frequency: SettlementFrequency
   (no default). Missing -> 422 from validation.
2. app/models/payee.py:119-120 — remove default= and server_default= on settlement_frequency.
3. New tenant revision on top of pr01_person_role_once: ALTER the compensation_profiles column to DROP
   DEFAULT (keep NOT NULL). Downgrade sets the default back. Move the version pin.
4. apps/web/src/components/PersonCompensationSetupAdminPanel.tsx:64 — no "BIWEEKLY" fallback: start empty
   when the row has none; the dropdown gets an empty "Select pay frequency" option; Save is refused
   (field error) until one is picked. Change nothing else on that screen.
5. grep app/, apps/web/src, scripts/, tools/ and seeds for any other place that fills a frequency when none
   is given (including the approval path that applies the setup JSON). List them. Fix only ones that
   silently pick a value; if a fix is more than a line or two, stop and report.

BASIC TEST
tools/run_tests.sh on the existing compensation-setup test files (not item 15 files), plus new tests:
(1) compensation save without settlement_frequency -> 422, nothing written;
(2) save with WEEKLY -> saved as WEEKLY;
(3) final approval whose setup has no frequency -> refused, nothing written.
Use rolled-back transactions like item 4. Migration up/down: --throwaway for that test only; name it.

DONE
Mark item 5 DONE with the hash in the work order. You are authorized to git commit and git push to main,
and to apply the revision on demo with the usual wrapper. Rebuild the API and the web image, docker image
prune -f, confirm both containers have the new code and demo is at the new head. One short report, then stop.
```
