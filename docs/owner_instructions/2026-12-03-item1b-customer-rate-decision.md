# Owner instruction 2026-12-03 — Item 1b decision: customer rate

Verbatim:

```
Customer rate: NO auto-fill. Owner rule 2026-12-02: on the first parse of a rate confirmation the
customer rate is EMPTY (never filled from the RC rate or by the parser). The person processing the load
must enter it; saving without it is an error. Later it can be changed but never cleared (still required).
That is an app change, so NOT part of 1b.
For 1b: mark test_audit_accuracy_matrix's customer_rate assertion xfail with reason
"owner rule 2026-12-02: customer rate required, no RC auto-fill — work-order item", mark 1b DONE, and add
a new OPEN item to the work order: "Loads: customer rate required (rule above); remove
_fill_customer_rate_from_rc". Do not change app code now. Commit, push, report, stop.
```
