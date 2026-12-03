# Owner instruction 2026-12-03 — Good-base item 9

Verbatim:

```
TASK: Good-base item 9 (GR-6 A13): a truck owner must be an owner-operator, not a Driver-role holder.
Basic test only. Read first: CLAUDE.md, docs/owner_instructions/INDEX.md,
docs/owner_instructions/2026-12-02-good-base-work-order.md, GOLDEN_RULES GR-6.
Save this instruction verbatim in docs/owner_instructions/ with an INDEX row BEFORE starting.
No assumptions: stop and ask if anything differs. Read every test file before running it on demo.

PROBLEM: app/services/fleet_rules.py owner_candidate_stmt picks active people with the DRIVER role.
A company employee can be made a truck owner (fuel/tolls then charged to an employee), and an
owner-operator who does not drive cannot be picked without a fake DRIVER role.

CHANGE (app/services/fleet_rules.py)
- owner_candidate_stmt: active people (Person.status ACTIVE) whose employment kind is owner-operator:
  people.employment_relationship_type == "owner_operator" (today's storage; Step 2 moves it to the
  Employment record). No role condition. Use the existing constant for "owner_operator" if one exists.
- check_owner_person: message "The owner must be an active owner-operator".
- Docstrings: role-neutral (GR-6). Remove DRIVER_ROLE_CODE from this file if now unused (it may still be
  used elsewhere — grep, don't delete shared constants).
- Frontend (FleetOwnerPicker / trucks screen): change only text that says "driver" for the owner
  (e.g. empty-list hint) to "owner-operator". No other UI change.
- Trailers: if trailers have the same owner rule through this code, it is covered; if they have their own
  copy, apply the same change there and say so.

BASIC TEST (rolled-back transactions on demo; no item 15 files)
(1) owner-candidates lists an active owner-operator who has NO driver role.
(2) it does NOT list an active company employee who has the DRIVER role.
(3) saving a truck with an employee as owner -> 400 "must be an active owner-operator";
    with an owner-operator -> saved.
Web build must succeed if the UI text changed.

DONE
Mark item 9 DONE with the hash in the work order. You are authorized to git commit and git push to main.
Rebuild the API (and web if changed), docker image prune -f, confirm the containers have the new code.
One short report, then stop.
```

Owner follow-up 2026-12-03, verbatim:

```
1: keep 422, change only the message. Finish the item.
```
