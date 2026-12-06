Owner decision 2026-12-05 — Driver Inc./LLC ID series and payday

1. ID series: Driver Inc./LLC gets an O-series ID (same series as owner-operators).
   There are only two series for now: E (employee) and O (owner-operator).
   The Contractor series is future work — do not build it.
2. Payday: Driver Inc./LLC follows the same payday rule as owner-operators.
3. Remove the block at final approval for Driver Inc./LLC. It is hired like an
   owner-operator for ID and payday, and keeps its own pay type "Driver Inc./LLC".
4. Check only, no change: report which series TEST-Owen Fraser's ID 306 came from
   (E or O). If an owner-operator got an E-series ID, report it as a bug and stop.

Rules:
- Save this instruction verbatim under docs/owner_instructions/ and add an INDEX row first.
- Work on foundation/scenario-01, not main.
- Do not change Demo data directly; hire only through the screen.
- Read any test file before running it on Demo.
- Commit and push to foundation/scenario-01. You are authorized to run git commit
  and git push. Report the commit hash.
- End with one short report: items 1–4 as DONE / PARTIAL / NOT DONE.

## Owner answers after the item 4 bug report (2026-12-05, verbatim)

> 3

> yes all

Confirms: build the E and O series now (the rule for a new ID on a change of employment type is later); one running number for both series; existing IDs keep their number and gain the letter (E300, E303, O304, E305, O306, O307). Then items 1-3.
