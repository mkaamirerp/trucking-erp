# Row 23 — Load Lab tables dropped by migration pp23a (not applied to any live DB)

- Branch `people-slice-1`; commit: see `git log -1`.
- New tenant migration `pp23a_drop_load_lab_tables` (after pp05c): drops `load_lab_promote_audits`, `load_lab_extraction_runs`. Downgrade recreates both EMPTY at final shape (older Lab migrations alter them on the way down); rows are not restored.
- Tenant pin moved to pp23a in `app/core/config.py`, `scripts/demo_clone_runner.py`, 3 schema tests.
- Verified: dw1 downgrade/upgrade, equipment, ln01 schema tests 15 passed, 9 skipped (throwaway DB only).
- Not done: not applied to demo or any company; I did NOT count live Lab rows (no DB access taken). Applying drops any rows permanently.
- Decisions: 1. Apply on demo now (needs your OK to touch the demo DB / deploy)? Row 23 becomes DONE after that.
