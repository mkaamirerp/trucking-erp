# CLAUDE.md — rules for Claude sessions on this repo (EC2)

Read `AGENTS.md` first; it still applies.

**DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person; driver is a role (`person_roles`). Never write "driver application", "driver approval" or "driver compensation" for something every Person has; say person, and mention the role only as an attribute.

**Rename sheet:** the owner's 42-row rename list and its status are in `docs/reports/ec2/RENAME_SHEET.md`. Read it before any rename work and update the row's Status/Evidence in the same commit.

## Owner instructions survive chat disconnects

Chat history is lost between sessions; the repo is the only memory. **Before any work, read `docs/owner_instructions/INDEX.md`** and every OPEN instruction file it lists. When the owner gives a new instruction (or re-sends one), first save it verbatim as `docs/owner_instructions/<YYYY-MM-DD>-<name>.md` and add an INDEX row, then work. Update the INDEX status in the same commit as the work. The final report must list every numbered item of the instruction with DONE / PARTIAL / NOT DONE. If you find the owner referring to an instruction you cannot find there, say so and ask for it; never reconstruct it.

## Final report (every task)

The owner watches the terminal while you work. He does not want the work history copied around — he wants one short report at the end.

1. When the task is finished (or you STOP for a decision), write the report to
   `docs/reports/ec2/<YYYY-MM-DD-HHMM>-<short-task-name>.md` (UTC time).
2. Report content, **at most 15 lines**:
   - commit hash(es) and branch;
   - what changed (one line per item);
   - how it was verified (tests run with counts, live checks);
   - anything left undone;
   - decisions needed from the owner (numbered questions).
   No step-by-step narrative, no command output dumps.
3. Commit the report together with the work (or alone, if the task changed no code) and push to the working branch.
4. In the terminal, end with only: the report path and a 3-line summary.

## Server hygiene

- After every `docker compose build`, run `docker image prune -f` (dangling images only). On 2026-11-13 leftover build images filled the root disk to 100% and Postgres started failing writes.
- Before a long run (full test suite, migrations), check `df -h /`; stop and report if less than 3 GB is free.
- Tests run only through tools/run_tests.sh. **All tests run on the demo company as the dev admin account** (owner rule 2026-11-19): `tools/run_tests.sh [pytest args]`. No fake companies or fake databases. Tests that create data on demo must clean up after themselves or use clearly marked names (`TEST-…`). Never run destructive tests on demo (drop tables, reset a company, step migrations backwards, create/drop databases): `tests/conftest.py` skips and lists them, and a SQL guard refuses DROP/TRUNCATE/ALTER/CREATE TABLE, DELETE without WHERE and writes to `platform_*` tables. Those skipped tests (migration up/down schema tests, database create/drop, throwaway-company tests) run only with `tools/run_tests.sh --throwaway` (disposable Postgres in RAM); say which tests are in that group in every report.
