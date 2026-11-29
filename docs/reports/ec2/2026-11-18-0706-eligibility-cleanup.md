# Eligibility cleanup (trip assignment)
- Branch people-slice-1; code commit `d8060dc2`. API rebuilt/restarted (prune run).
- `person_assignment_block_reason`: removed the application check and its 2 imports; docstring updated. Gate is now ACTIVE + active DRIVER role (HR approval) + not terminated.
- Tests (trip assignment, eligibility, assign-trip, lifecycle: 5 files): 8 failed, 4 passed, 7 skipped, 14 errors — identical to the run before the change (same failing tests; the failures are the old no-subscription/setup ones).
- Real API (throwaway `flow062b7da0`): ACTIVE person + active DRIVER role + SUBMITTED (non-approved) DRIVER application -> assigned to the trip, 200. Person without the DRIVER role -> 409 DRIVER_NOT_ASSIGNABLE "Person does not have an active DRIVER role".
- Not done: module 2 not started.
