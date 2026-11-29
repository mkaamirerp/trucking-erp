# Row 8 DONE — people_workspace service split, schema renamed (deployed to demo)

- Branch `people-slice-1`; commit: see `git log -1`. Pure move: no logic changed.
- `app/services/people_workspace.py` (2,259 lines) is now package `app/services/people_directory/`: `approval.py` (role codes, employee number, intake -> person fields, email checks, 558 lines), `audit.py` (maintenance audit, `write_people_patch_audit`, 249), `documents.py` (people documents, hire packet, upload tokens, 924), `read_models.py` (roster, list/detail, search, status, 547). No import cycles (approval -> audit; documents -> approval, audit; read_models -> approval, documents).
- Shim not kept: all 23 caller files (routers, services, tests) now import from the new modules; old service file deleted. `app/schemas/people_workspace.py` renamed `people_directory.py`, imports updated.
- Test fixes caused by the move: 3 string patch targets and 1 test that read the old file path now point at the new modules. Each module has its own logger (log name changed from `app.services.people_workspace` to e.g. `app.services.people_directory.audit`).
- Verified: 29 test files (everything that imports the service plus people/person/onboarding tests): 33 failed, 146 passed, 3 errors before and after; identical failing test names (pre-existing). Rebuilt and deployed to demo; signed-in check 200 on people, person detail, roster, dashboard, loads, trips, fuel, RBAC.
- Left: docs still mention `people_workspace.py` in older reports and MASTER notes (history, not edited); the old failing tests are not fixed.
- Decisions: 1. Fix the 33 pre-existing failures in these people tests as a separate task? 2. Next row?
