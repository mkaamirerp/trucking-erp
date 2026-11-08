# People slice — next checkpoints (Windows lab / `people-slice-1`)

Track deferred work here so GitHub review and the agent todo list stay aligned.

## Slice A — People documents & hire packet (deferred)

**Goal:** Prove end-to-end on `http://demo.localhost:8080` that the new directory paperwork path works after D-new + FMP migrations.

**Checklist (when started):**

1. **Request documents** on a person (admin) — email/link flow if configured.
2. **Admin upload** on Documents panel — file lands in `people_documents` / `people_document_files`.
3. **Hire application (archived)** — read-only packet matches approval snapshot (`people_hire_packets`).
4. **Approve path** — onboarding promotion still copies intake docs to person scope (no `person_applications` scalar columns).
5. **Pytest** in `truckerp-api` with `TRUCKERP_DEV_PLAYGROUND=1` + demo host for people documents / onboarding tests.
6. Update [`PHYSICAL_DEDUPE_PHASE.md`](./PHYSICAL_DEDUPE_PHASE.md) status lines when done.

**Prereqs on laptop:** API @ `people-slice-1` head, tenant @ `person_application_tax_pii_fmp` (after contact drop), `PII_ENCRYPTION_KEY` in `local.env` / SSM, nginx rebuilt from `apps/web/dist`.

---

## Slice B — Local API startup (tenant migrate)

**Goal:** Windows lab must not call `tenant_upgrade_head.sh` on every API start (tenant graph often has **2 heads**).

**Done in repo:** [`scripts/start_api_local.sh`](../../scripts/start_api_local.sh) — skips tenant Alembic unless `LOCAL_TENANT_ALEMBIC_REVISION` is set; then runs `tenant_upgrade_revision.sh` only.

**Laptop compose:** `docker-compose.windows.yml` should mount the repo script:

`C:/ERP/trucking-erp-local/scripts/start_api_local.sh` → `/app/local-secrets/start_api_local.sh`

Optional pinned upgrade on start (usually leave empty after manual pin):

```text
LOCAL_TENANT_ALEMBIC_REVISION=drop_person_applications_contact_columns_fmp
```

---

## Slice C — `tenant_users` contact dedupe (not started)

Inventory readers/writers, STOP report, then one migration — see [`PHYSICAL_DEDUPE_PHASE.md`](./PHYSICAL_DEDUPE_PHASE.md) **D5**.
