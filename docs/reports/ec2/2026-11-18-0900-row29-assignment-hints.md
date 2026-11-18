# Row 29 — assignment hints: already done by row 5 (tracker closed)

- Branch people-slice-1; commit: this one (docs only, no code change).
- Finding: the hints move was done in row 5 modules 1-2 (`1609c685`, `4529ef5f`): the driver hints route is gone; person-keyed hints live at `/api/v1/people/{person_id}/assignment-hints` (`app/routers/person_assignment_hints.py`), truck hints stay on `/trucks/{id}/assignment-hints`; equipment policy kept and now person_id.
- Changed: RENAME_SHEET row 29 -> DONE with evidence; count 14 DONE / 9 OPEN.
- Verified: tools/run_tests.sh on the two equipment_assignment test files, 12 passed.
- Not done: nothing for this row. Optional cosmetic: `app/schemas/dispatch_hints.py` keeps its file name (holds Person/Truck hint schemas); not renamed, as the sheet does not ask for it.
- Decision: 1. Next row? Remaining open: 1 (payroll redesign), 16, 19, 20, 21, 23, 24, 26, 28.
