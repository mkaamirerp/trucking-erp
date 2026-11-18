# Compensation fail-safe (option 1) + People bug fixes + TODO
- Branch people-slice-1; commit: this report's commit (see git log). API rebuilt and restarted (healthy), image prune run; nginx/web unchanged.
- Fail-safe: `compensation_storage_available()` (to_regclass); reads return empty, writes refused with 409 "needs the payroll tables", approval guard skips the compensation requirement while tables are absent (other approval checks unchanged).
- Found by the real flow, not by tests: my Part A rename made the People route `get_person_compensation_setup` shadow the service function, so People GET and PATCH compensation-setup returned 500. Fixed with an import alias in `people_directory.py`.
- TODO.md: "Delete when payroll is designed" entry for legacy `pay_profiles` (owner approval needed for the drop).
- Real flow on the running stack (throwaway company, real signup): People list/detail 200; GET compensation-setup 200 empty; PATCH 409 with clear message; onboarding applications list 200. NOT run: a full driver-application approval (needs emailed invite token + confirmed CDL images). Approval covered by 2 new unit tests (guard skips when storage absent; identity check) and the existing approval tests: 7 failed / 3 passed before and after my change (CDL not confirmed, unrelated).
- Tests: person_compensation_setup 31 passed (5 new); with people-compensation + route-inventory files: 31 passed, 6 failed (same 6 as before; missing payees / entitlement / Driver fixtures).
- Left: throwaway companies flowb1439e9b and flowfd882e82 still exist (dropping is destructive; not done). 
- Decisions: 1. Drop the two throwaway companies? 2. Run a full driver approval live once CDL image fixtures exist? 3. Rewrite/retire the 5 obsolete compensation tests now or at payroll design?
