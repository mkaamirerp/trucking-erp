# Owner instruction 2026-12-03 — Good-base item 3: database safety

Verbatim:

```
TASK: Good-base item 3 (AGY P1-11, P1-12): database safety. Basic test only.
Read first: CLAUDE.md, docs/owner_instructions/INDEX.md, docs/owner_instructions/2026-12-02-good-base-work-order.md,
docs/bugs/AGY_PRIORITY_1_AUDIT_20261128.md (P1-11, P1-12). Save this instruction verbatim in
docs/owner_instructions/ with an INDEX row. No assumptions: anything unclear is a question for the owner.

OWNER DECISION (record it in the work order, item 3): each company has its own database, so a record can
never link to another company's record. The 56 links without tenant_id are NOT changed; P1-11's
composite-FK fix is "not needed by design". Do not change any existing foreign key in this item.
The real isolation risk is the app opening the wrong company database: Part D tests that.

PART A — company-ID check (tools/db_integrity_check.py)
For each tenant database: every table with a tenant_id column holds only ONE tenant_id value, equal to
that company's id in the platform registry. Report table + count on failure. Run it on demo (read-only).

PART B — one role per person (new tenant revision on top of au01_one_audit_trail)
- First, read-only: any duplicate (tenant_id, person_id, role_code) on demo? If yes, stop and report.
- Add UNIQUE (tenant_id, person_id, role_code) on person_roles. Downgrade drops it.
- Check provisioning and role-assignment code still work (ON CONFLICT targets must match).
  Move the version pin as before.

PART C — model = database (P1-12)
- Run the Alembic model-vs-database comparison for the tenant track against demo (read-only). List
  every difference.
- Fix in the MODELS every purely technical difference: constraints/indexes/FKs in __table_args__,
  ondelete (database is right), timezone-aware timestamps (same type as the database), integer sizes.
- Do NOT decide differences that change behaviour (e.g. PersonRole.is_active default: model true,
  database false). List them as owner questions with what each choice changes; leave them as they are.
- Goal: comparison shows no differences except the listed owner questions.

PART D — the right company database, every time (tests only; no app change unless a test fails)
- Find and list the code path that picks the company database for a request (host/subdomain, login
  token, session) and for background jobs. List the existing tests that cover it.
- Basic tests (two companies needed, so run with tools/run_tests.sh --throwaway and name them):
  1. A user of company A calling with company B's host gets refused, and nothing is read from or
     written to B's database.
  2. A login token issued for company A cannot be used on company B (refused).
  3. A request for company A only ever opens A's database (assert the database name used).
- If a test fails, stop and report. Do not fix the app in this item.

BASIC TEST
tools/run_tests.sh on the tests touching person_roles, payees/compensation, people documents and audit;
plus one new test: the same role twice for one person is refused. Migration up/down and Part D in the
throwaway group; name them. Run tools/db_integrity_check.py on demo after the migration.

DONE
Mark item 3 DONE (or PARTIAL with the owner questions) in the work order. You are authorized to git commit
and git push to main and to apply the new revision on demo with the usual wrapper. Rebuild the API,
docker image prune -f, confirm the container has the new code and demo is at the new head.
One short report, then stop.
```
