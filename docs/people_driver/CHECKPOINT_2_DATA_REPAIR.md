# Checkpoint 2 — Administrator-approved People duplicate repair

**Authority:** [`PEOPLE_SOT_MASTER_PLAN.md`](./PEOPLE_SOT_MASTER_PLAN.md) §3, Checkpoint 2.

## Scope

- **Not** algorithmic merge by email.
- **Only** explicit survivor maps approved by the administrator.
- **Clone first** (`CREATE DATABASE … WITH TEMPLATE <source>` or fresh disposable tenant). **STOP** before shared/demo hosts unless the owner directs a specific map on a named database.

## Preconditions for `people_email_unique_{fmp,x5}`

1. Run the duplicate audit (read-only):

```sql
SELECT tenant_id, lower(btrim(email)) AS en, array_agg(id ORDER BY id) AS person_ids, count(*)
FROM people
WHERE coalesce(btrim(email), '') <> ''
GROUP BY tenant_id, lower(btrim(email))
HAVING count(*) > 1;
```

2. For each duplicate group, pick **one survivor** (prefer the row with `platform_user_id` and active `tenant_users` link when applicable).
3. Repoint dependent rows (`drivers`, `driver_profiles`, `person_roles`, `person_applications`, …) per an approved script.
4. **Disable** losers: `status = 'DISABLED'`, **clear** `email` on losers so the survivor holds the normalized address.
5. Re-run audit → **zero rows**.
6. Pin Alembic to `people_email_unique_fmp` or `people_email_unique_x5` on that tenant lineage (not blind `upgrade head` while branches are split).

DDL: [`alembic_tenant/people_email_unique_ddl.py`](../../alembic_tenant/people_email_unique_ddl.py) → index `uq_people_tenant_email_norm`.

---

## Approved survivor map — laptop `tenant_demo` (tenant_id **53**)

| Item | Value |
|------|--------|
| Survivor | **`people.id = 1`** (`platform_user_id` set, ACTIVE) |
| Losers | **`people.id IN (2, 3, 35, 36)`** → DISABLED, email cleared |
| Contact email | `mkaamir@gmail.com` on survivor only |
| Script | [`sql/tenant_demo_a2_survivor_merge_mkaamir_to_person_1.sql`](./sql/tenant_demo_a2_survivor_merge_mkaamir_to_person_1.sql) |

---

## Verification — local Docker (`tenant_demo`, 2026-11-07)

| Check | Result |
|-------|--------|
| Duplicate normalized emails | **0 groups** (audit query empty) |
| Survivor row | `id=1`, `status=ACTIVE`, email present |
| Loser rows | `id IN (2,3,35,36)`, `status=DISABLED`, email NULL |
| Partial unique index | `uq_people_tenant_email_norm` **present** on `people` |
| `alembic_version` | `people_directory_expansion_fmp` (index may predate stamped `people_email_unique_*`; harmless if index matches DDL) |

**Clone proof:** `CREATE DATABASE tenant_cp2_clone_throwaway WITH TEMPLATE tenant_demo` failed while API held connections (`source database is being accessed by other users`). Re-run clone verification during a quiet window or use `pg_dump` / disposable pytest tenant.

---

## Operator checklist

- [x] Administrator-approved map recorded (this doc + SQL)
- [x] Repair applied on laptop `tenant_demo` (A2)
- [x] Post-repair audit: no duplicate non-empty emails
- [ ] Optional: clone audit + duplicate insert negative test on throwaway DB
- [ ] Pin `people_email_unique_*` on FMP/x5 line when next migration slice is owner-approved (if revision not already stamped)

**STOP** for owner review before running new survivor maps on other tenants or EC2 `tenant_demo`.
