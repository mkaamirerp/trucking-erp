# Rename work — what is still missing (owner checklist)

> Scope: only the 42-row rename work in `RENAME_SHEET.md`. The product backlog stays in root `TODO.md` (one list, no competing logic). Update this file in the same commit as the row it touches.
> **DRIVER IS A ROLE, NOT A PERSON.** No file, table, route or model is named for a role; person things live under People.

## Owner decisions (2026-11-18)
- Rows 1-5 approved in order 4 → 3 → 2 → 5 → 1. Change only what each row forces (callers, imports, URLs, tests that use the table); no wording or label changes on screens.
- A (row 3): work-details fields move to columns on `people`, then drop `driver_person_extension`.
- B (row 2): phones fold into `people.mobile_phone/home_phone/work_phone`, then drop `driver_phones` (0 rows).
- C (row 5): split by module, trips and loads first; read `docs/load_trip/MASTER.md` first.
- D (row 1): stop writes, move routes to People, keep the empty `drivers` table until Payroll.
- Compensation is optional at approval until the Payroll tables exist; `pc01` stays pending.

## Open rows (status lives in RENAME_SHEET.md)
- [ ] Rows 1, 2, 3, 4, 5 (above). Row 8 service split, rows 6, 11, 13, 16-33 not re-checked here.
- [ ] Two rows with no owner decision yet: `people.phone / zip_code / platform_user_id`; the onboarding approval code inside `people_workspace`.

## Not on the sheet yet (owner wants these)
- [ ] Rename test files together with the code they test (e.g. `test_driver_onboarding_*`); wording inside tests stays. Needs owner yes.
- [ ] Final check after all rows: every URL the web app calls exists as a backend route; no import of a renamed or deleted file; every table used in code exists in migrations; Casbin/entitlement names in code match the renamed ones. Done by someone other than the agent that did the renames.
- [ ] Make People compensation fail safe (reads empty, writes clear "not available yet"); my Part B change makes People detail query `payees`, which does not exist live. After it: check People screen and an onboarding approval in the real flow.
- [ ] Block: pre-commit check that rejects a new file, table, route or model with "driver" in its name (owner has not yet said yes).

## Found by owner in the browser (not investigated)
- [ ] A load created from the parser shows on the Dashboard but **not on Dispatch**; Dispatch is empty. Every created load must show on Dispatch as "Unassigned". Check first whether it is caused by a rename or by the rebuild, then by the Dispatch code.
