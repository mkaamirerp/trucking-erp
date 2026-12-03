# Owner instruction 2026-12-03 — Good-base item 10

Verbatim:

```
TASK: Good-base item 10 (GR-6 A5-A7, C1, C5; owner decision People MASTER §1A item 7 / Q6). Basic test only.
Read first: CLAUDE.md, docs/owner_instructions/INDEX.md, docs/owner_instructions/2026-12-02-good-base-work-order.md,
docs/fuel/MASTER.md, docs/people/MASTER.md §1A (items 7, 9), docs/reports/ec2/2026-12-01-gr6-driver-role-plan.md
(A5-A7, C1, C5, slice 2, slice 7). Save this instruction verbatim in docs/owner_instructions/ with an INDEX row
BEFORE starting. No assumptions: stop and ask if anything differs. Read every test file before running it on demo.

PART A — owner-operator found through the truck's dated owner Person
- Owner decision: the truck's ownership history keeps the OWNER PERSON with dates; fuel resolves
  truck -> owner Person on the transaction date -> that Person's payee (payees.person_id). No payee copy
  on the truck history.
- New tenant revision on the current head: add owner_person_id (nullable, FK people) to
  truck_ownership_history; drop truck_ownership_history.owner_operator_payee_id. Same for the trailer
  ownership history if one exists. Downgrade reverses. Move the pin.
- Write owner_person_id whenever ownership is set or changed (app/services/trucks.py create/update and
  the trailer equivalent): close the open history row, open a new one with ownership_type and
  owner_person_id (the existing open/close pattern in fleet_rules.py).
- Fuel (fuel_historical_resolution.py, fuel_financial_responsibility.py, ..._refresh.py): read
  owner_person_id from the covering history row, then the payee with payees.person_id = that person.
  No payee -> REVIEW with reason MISSING_PAYEE (not MISSING_OWNER_OPERATOR_PAYEE).
  fuel_transactions.owner_operator_payee_id (the resolved result on the transaction) stays as it is.
- Card assignment rows also carry owner_operator_payee_id (C5): do NOT change them; list where they are
  read and written in the report.

PART B — person id in a payee slot
- fuel_financial_responsibility_refresh.py ~337-350: for a person deduction, responsible_payee_id must be
  the payee id of txn.person_id (payees.person_id), never the person id. No payee -> REVIEW, MISSING_PAYEE.
  If the result needs storing somewhere it is not stored today, stop and report.

PART C — approved names (People MASTER §1A item 9)
- DRIVER_DEDUCTION -> PERSON_DEDUCTION; NOT_APPLICABLE_COMPANY_DRIVER -> NOT_APPLICABLE_EMPLOYEE;
  MISSING_DRIVER_PAYEE -> MISSING_PAYEE; COMPANY_DRIVER_* reason codes -> EMPLOYEE_*;
  provenance key driver_not_payee -> person_not_payee; policy "company_driver" -> "employee";
  resolve_company_driver_responsibility -> resolve_employee_responsibility; is_company_driver -> is_employee;
  MANUAL_DRIVER -> MANUAL_ENTRY (source type + connection method + catalog label "Manual entry").
- Same revision: UPDATE stored values in fuel_transactions (financial_responsibility, oo_pricing_status,
  reason/provenance JSON where stored) and fuel_source_batches.source_type; drop/recreate
  ck_fuel_source_batches_source_type with MANUAL_ENTRY. Downgrade reverses.
- grep apps/web/src for the old strings (fuel review filters/labels) and update them.

BASIC TEST (rolled-back transactions on demo or --throwaway where rows are deleted; no item 15 files)
(1) O/O truck with an owner Person who has a payee: fuel charge -> owner-operator, payee resolved (no review).
(2) same owner without a payee -> REVIEW, MISSING_PAYEE.
(3) truck sold mid-period: a charge before the change goes to the old owner, after it to the new one.
(4) employee cash advance -> PERSON_DEDUCTION with the employee's PAYEE id (not person id).
(5) a manual fuel entry is stored as MANUAL_ENTRY.
Migration up/down: --throwaway; name it. Web build must succeed.

DONE
Mark item 10 DONE (or PARTIAL with questions) in the work order. You are authorized to git commit and git
push to main and apply the revision on demo with the usual wrapper. Rebuild API and web, docker image
prune -f, confirm the containers have the new code and demo is at the new head. One short report, then stop.
```
