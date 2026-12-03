# Owner instruction 2026-12-03 — Item 2 follow-up

Verbatim:

```
1: yes — remove the two drivers checks from scripts/tenant_migrate_preflight.sh (drivers was retired on
purpose in the clean baseline), run the wrapper, apply au01 on demo, then run the UPDATE/DELETE-refused test.
2: yes — the compensation correction stops storing amounts now. Add an OPEN work-order item:
"Audit reads restrict finance_sensitive (RBAC); then record pay amounts in audit again".
Before closing item 2: (a) fix the lifecycle test that imports a module that no longer exists if this item
caused it (otherwise report what caused it); (b) add one basic demo test: final approval writes the
application-approved and compensation-applied audit rows. The event-loop error in the combined run:
just report it, don't chase it.
Then mark item 2 DONE, commit, push, report, stop.
```
