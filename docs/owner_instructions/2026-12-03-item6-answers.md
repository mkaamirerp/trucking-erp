# Owner instruction 2026-12-03 — item 6 answers

Verbatim:

```
1: yes, fix the import in this item.
2: yes, add test_onboarding_phase1_workflow_gating.py to item 15. Leave the Employee ID sequence as it is
   (301 used up is acceptable; demo is reset before production). Second time this happened: before running
   ANY test file on demo, read it; if it commits and deletes real rows, don't run it — ask me.
3: yes: submit requires an email (drafts may stay without); prefill it from the invite. Small change in
   both submit routes; if it turns out bigger, report and stop.
Part B: before deleting copied files after a failed commit, check whether the approval actually committed
(the Person/application row exists); delete only if it did not.
Then finish item 6: tests, commit, push, rebuild, prune, report, stop.
```
