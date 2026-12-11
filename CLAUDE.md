# CLAUDE.md — rules for Claude sessions on this repo (EC2)

Read `AGENTS.md` first; it still applies.

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](docs/architecture/GOLDEN_RULES.md).

**No branches (owner rule 2026-12-01).** Commit and push straight to `main`. No feature or review branches.

**Rename sheet:** the owner's 42-row rename list and its status are in `docs/reports/ec2/RENAME_SHEET.md`. Read it before any rename work and update the row's Status/Evidence in the same commit.

## Owner instructions survive chat disconnects

Chat history is lost between sessions; the repo is the only memory. **Before any work, read `docs/owner_instructions/INDEX.md`** and every OPEN instruction file it lists. When the owner gives a new instruction (or re-sends one), first save it verbatim and add an INDEX row, then work. Where to save it follows the documentation rule in `AGENTS.md`: in the module's own instruction file where one exists (scanner / driver licence / OCR: append to `docs/dl/OWNER_INSTRUCTIONS.md`), otherwise as `docs/owner_instructions/<YYYY-MM-DD>-<name>.md`. Update the INDEX status in the same commit as the work. The final report must list every numbered item of the instruction with DONE / PARTIAL / NOT DONE. If you find the owner referring to an instruction you cannot find there, say so and ask for it; never reconstruct it.

## Final report (only when the owner asks)

Do NOT write report files (`docs/reports/ec2/...`) unless the owner asks for one (owner rule 2026-11-20). At the end of a task, answer in the terminal with a short summary: what changed, how it was verified, what is undone, decisions needed. For an owner instruction with numbered items, still list each item as DONE / PARTIAL / NOT DONE in that terminal summary. The rename sheet and INDEX status updates still apply.

## Server hygiene

- After every `docker compose build`, run `docker image prune -f` (dangling images only). On 2026-11-13 leftover build images filled the root disk to 100% and Postgres started failing writes.
- Before a long run (full test suite, migrations), check `df -h /`; stop and report if less than 3 GB is free.
- Tests run only through tools/run_tests.sh. **All tests run on the demo company as the dev admin account** (owner rule 2026-11-19): `tools/run_tests.sh [pytest args]`. No fake companies or fake databases. Tests that create data on demo must clean up after themselves. **Data on Demo must look real** (owner rule 2026-12-05): real-looking names and every field filled; never `TEST-` names. Never run destructive tests on demo (drop tables, reset a company, step migrations backwards, create/drop databases): `tests/conftest.py` skips and lists them, and a SQL guard refuses DROP/TRUNCATE/ALTER/CREATE TABLE, DELETE without WHERE and writes to `platform_*` tables. Those skipped tests (migration up/down schema tests, database create/drop, throwaway-company tests) run only with `tools/run_tests.sh --throwaway` (disposable Postgres in RAM); say which tests are in that group in every report.
