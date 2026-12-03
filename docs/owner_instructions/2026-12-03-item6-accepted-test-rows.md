# Owner instruction 2026-12-03 — item 6 accepted; which test files are safe on demo

Verbatim:

```
Item 6 accepted. Yes: test files that only leave test-marked audit rows on demo are safe to run.
Still not allowed without asking: deleting rows, or changing/creating real (non-test) data that stays.
Run test_audit_one_trail.py, report only if it fails. Stop.
```
