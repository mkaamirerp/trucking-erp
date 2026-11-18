# Row 5, module 2 of 3 — equipment: driver_id -> person_id

> **DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person; driver is a role (`person_roles`).

- Branch people-slice-1; code commit `4529ef5f`. Deployed (web, API, nginx; prune run); demo migrated to `pp05b_equipment_person_id`; tenant pin moved to pp05b.
- Done: `driver_equipment_defaults` (PK tenant_id, person_id) and `equipment_current_attachments` (person_id, unique partial index) now reference `people` (tenant-scoped FK, RESTRICT); migration copies via drivers.person_id and refuses if a driver has no person. Equipment policy/state/context services, truck equipment endpoints (`equipment-state`, `confirm-current` use `person_id`), hints (`PersonAssignmentHintsOut`, truck hints return `person_id`) and the equipment UI renamed.
- Seams removed: `TripDetail.operational_driver_id`, the person->driver mapping, and the old `GET /api/v1/drivers/{id}/assignment-hints` route (gone, 404). Operation names `confirm_driver` / `release_driver` kept (role wording).
- Tests (module files): same failures as baseline; 12 errors in test_equipment_state_service fixed (fake session uses Person); web 93 tests pass; tsc 180 (baseline).
- REAL FLOW on demo (dev admin, real OpenAI parser): new rate confirmation parsed -> load Nov-26-0005 ready -> Dispatch queue -> roster has Marcus Reid (person 3) -> trip DM10001 created and assigned (person_id 3, truck 101, trailer 13006) -> equipment confirm (Marcus+101+13006) -> hints by person return the confirmed truck/trailer -> truck hints return person_id 3 -> release driver, drop trailer -> dashboard 200. Unknown person refused (see terminal). No fuel entry yet (module 3). API calls as the screens make them, no browser clicks.
- Side effects: trip prefix DM set by owner; deploy restarted the API; demo now has load 5, trip DM10001 (assigned) and equipment state for truck 101 released/dropped.
- Not done: module 3 (fuel); route checklist re-reconcile; throwaway companies not dropped; Priya/Daniel onboarding pending.
- Decisions: 1. Go-ahead for module 3 (fuel: fuel_transactions, fuel_card_account_assignments, fuel_transaction_financial_event)? 2. Drop the 7 throwaway companies?
