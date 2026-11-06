# People directory vs occupational roles (universal)

**Status:** Product + data-model vocabulary lock for **all** modules and documents.

## One sentence (use in UI copy, specs, onboarding, support runbooks)

**Everyone in the company directory is a Person; driver, dispatcher, mechanic, HR, and similar job functions are roles—not separate kinds of people.**

## Rules (non-negotiable wording for docs and new writing)

1. **`people`** = **company directory** — *who they are* (identity, contact, status, and other approved person-level fields).
2. **`person_roles`** = **what job they do** — occupational **roles** (DRIVER, DISPATCHER, MECHANIC, HR, …). One person may have **many** active roles.
3. **Do not** describe DRIVER, DISPATCHER, MECHANIC, or HR as “a type of record” or “a second directory.” Say **person + role(s)**.
4. **RBAC / “can log in and do X”** is **authorization**, not an occupational role. Do not conflate app permissions with `person_roles` job hats (see [`people_driver/PEOPLE_SOT_MASTER_PLAN.md`](../../people_driver/PEOPLE_SOT_MASTER_PLAN.md)).
5. Legacy operational tables (e.g. **`drivers`** during migration) are **projections / assignment keys** tied to **`people`**, not a parallel identity master. Prefer **`people` + `person_roles` + role-specific profiles** for durable workforce truth.

## Pointers

- People SoT plan and plane diagram: [`people_driver/PEOPLE_SOT_MASTER_PLAN.md`](../../people_driver/PEOPLE_SOT_MASTER_PLAN.md)
- Physical dedupe / directory columns: [`people_driver/PHYSICAL_DEDUPE_PHASE.md`](../../people_driver/PHYSICAL_DEDUPE_PHASE.md)
- Agent charter (read before cross-module changes): [`AGENTS.md`](../../../AGENTS.md)
