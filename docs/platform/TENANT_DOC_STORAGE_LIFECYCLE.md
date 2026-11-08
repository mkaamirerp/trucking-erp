# Tenant document storage lifecycle

**Status:** Owner specification. **Onboarding approve (§3.1) implemented** on `people-slice-1` (applicant staging, dual durable copy at approve). Fuel/load routing remain future checkpoints (§4, §8).

**Authority:** Product intent from owner discussion (2026-11-07). Engineering must not ship module routing or a separate `_staging` root until the gates in §8 pass.

---

## 1. Principle

| Phase | Where bytes live | In backups / DR |
|--------|------------------|-----------------|
| **In progress** (parse, review, uncommitted intake) | **Ephemeral local** on the API host (tenant-scoped paths) | No — disposable if the host is replaced |
| **Committed** (Save, Process, Create load, Approve, HR save) | **S3** under `{tenant_slug}/{module}/…` | Yes — DB `storage_key` + module are the contract |

Durable objects are always **`{tenant_slug}/{module}/…`**, never a single flat folder.

**Durable committed bytes:** **`STORAGE_PROVIDER=s3`** only (`enforce_storage_provider_policy` at API startup; default `s3`). `local` durable is allowed only when `ENVIRONMENT` is `test`|`testing`|`ci` (pytest). Staging is always local scratch (or a dedicated volume), not durable storage.

---

## 2. One-server limit (why staging exists)

TruckERP on a small EC2 host uses **one** API container and **one** local volume (`LOCAL_STORAGE_DIR`, often `storage_persistent`).

- **In-progress** uploads (fuel PDF stage, toll review, load workspace draft, applicant upload before approve) must **not** fill that disk as if they were permanent.
- **Committed** tenant documents must **not** depend on that disk in production — they belong in **S3** so rebuild/replace of the server does not lose hire packets, RC PDFs, fuel imports, or toll files.

Draft-first is an **ops** rule, not a stored `draft` status on every screen.

---

## 3. Onboarding / hiring (locked rule)

`person_applications` stays a **separate, locked application record** (audit / compliance). Approval does **not** delete or merge away the application; it freezes the intake JSON and links `person_id`.

### 3.1 Two durable copies at approval (owner approved — application folder on S3)

**Owner decision (2026-11-07):** On approve, hire-packet bytes live in S3 under the **per-application folder** (same key layout as today’s storage helpers). People get a second copy under **`people_docs`**.

When an application is **approved** and document promotion runs, **both** of the following must end on **S3** (when `STORAGE_PROVIDER=s3`):

1. **People operational docs** — module **`people_docs`**:  
   `{tenant_slug}/people_docs/person/{person_id}/doc/{people_document_id}/…`  
   Created via `copy_storage_blob_to_person_document` (or equivalent promote from staging source).

2. **Locked application record** — modules **`applicant_dl`** and **`applicant_docs`**, **scoped by application id** (the **application folder** on S3):  
   - `{tenant_slug}/applicant_dl/application/{application_id}/…` (license front/back, etc.)  
   - `{tenant_slug}/applicant_docs/application/{application_id}/…` (W-9, medical, etc.)  
   Intake `files` / `documents` slots on `person_applications` must be **updated** to these durable keys (and modules) in the same transaction as approve. Admin “View document” on the closed application reads **this** prefix, not staging and not People-only pointers.

**Approve transaction (target):** for each intake blob — read from in-progress local staging (if needed) → **PutObject** to the application-folder key on S3 → **PutObject** (or server-side copy) to the `people_docs` key → persist DB + frozen intake JSON → **delete local staging only after DB commit**.

**Driver licence (owner decision):** keep only the applicant-confirmed processed JPEG from **Use This Photo**. Both side and `*_PROCESSED` metadata refer to the same single storage key (`storage_key`, `file_id`, `enh_file_id`). Delete original/older processed staging keys after confirmation commits, including prior retakes. On approval promote that one image per side to the durable application folder and copy the same bytes to `people_docs`; refuse approval for unconfirmed DRIVER sides. Previews and PDF417 use that confirmed image.

Copying only into `people_docs` while leaving `applicant_*` on server disk or staging is **not** compliant.

**Physical files:** Two objects on S3 at approval (application folder + people_docs). Keys differ; content is the same bytes unless a future owner decision allows shared object + dual pointers (not approved now).

### 3.2 While in progress (before approve)

Applicant uploads may live on **local staging only** (`applicant_dl`, `applicant_docs`). That is correct **only until** approve promotes **both** sides (§3.1).

### 3.3 Rejected and abandoned applications (open item)

Policy for **REJECTED** / abandoned / expired applications is **not locked** in this doc:

- Whether staging blobs are purged immediately, TTL’d, or kept for audit must be owner-decided.
- Until then: do not assume automatic purge; do not point production at a staging root that would hide already-written keys (§7).

---

## 4. Other product flows (target)

| Area | Staging (local) module | Durable (S3) module | Promote trigger |
|------|------------------------|---------------------|-----------------|
| Fuel BVD | `fuel_bvd_stage` | `fuel_bvd` | User **Process / Save** import |
| Fuel Nationwide | `fuel_nationwide_stage` | `fuel_nationwide` | Same pattern |
| Tolls | review scratch (if any) | `toll` | User **saves** verified batch |
| Load RC / workspace | `load_workspace_draft(s)` | load commercial evidence / RC | **Create load** (not at parse) |
| Company / pay | — | `company_docs`, `pay_documents` | On save |
| Email intake | — | `email_intake` | On persist (durable at write) |

Browsers use **API download URLs**, not public S3 URLs.

Optional later: date prefixes (`YYYY/MM/`) under module — **new commits only**; no silent key rewrites.

---

## 5. Central routing (future implementation)

Reasonable shape: a single **`get_storage(module, phase)`** (or explicit **staging** vs **durable** writers) that:

- Writes **staging** to local scratch only.
- Writes **durable** to S3 when configured.
- **Promote** on each commit point: read staging → put S3 → update DB keys → delete staging **only after** DB commit.

Routing **without** promote handlers and **without** backfill is unsafe (see §7).

---

## 6. Current code

- **`applicant_dl` / `applicant_docs` uploads** → local **staging** (`{_staging}/…` same key shape).
- **Reads** → staging, then **durable** fallback (legacy keys on main local root or S3 keep working).
- **Approve** → `promote_applicant_blob_to_durable` (application folder on durable/S3) + `copy_storage_blob_to_person_document` (`people_docs`); `person_applications.intake_payload` keeps **`applicant_*`** module keys; hire packet uses that intake (not `people_docs` pointers).
- **Other modules** — single **`get_storage()`** / durable backend (no stage split yet).
- **Create load** RC promotion — still **not** implemented (§8.3).

---

## 7. Why naive “staging module list” was reverted

Commit `96c033b1` (reverted on `people-slice-1` as `c1566153`) routed `applicant_*` and load workspace modules to `{LOCAL_STORAGE_DIR}/_staging` **for all reads**, with no migration:

- **Existing in-flight applications** and **existing workspace draft PDFs** stored under the previous root (or S3) became **unreadable** → “View document” / approve **missing file**.
- **`applicant_*` stayed staging forever** → People copy could reach S3 but the **locked application** did not (violates §3.1).
- **Create load** did not move RC to S3 → on an S3-enabled server, created loads could leave RC **only on disk** (regression vs intent in §4).

Do not re-enable that pattern without §8.

---

## 8. Implementation gates (owner approval each)

Before turning on staging/durable routing in any shared or production environment:

1. **Onboarding approve** — atomic promote: **`people_docs`** copy **and** **`applicant_*/application/{application_id}/`** folder on S3 with intake JSON key rewrite (owner approved layout). Both views must work after approve.
2. **Backfill / read fallback** — one-time migration or dual-path read (old key location + new staging root) for existing `storage_key` values; prove on disposable DB + cloned blobs.
3. **Create load** — promote workspace draft PDF (and revised RCs) to durable load commercial module on create; update retention class / keys.
4. **Fuel/toll stage** — promote on Process/Save + purge stage (existing module split, wired to promote).
5. **Tests** — approve with `STORAGE_PROVIDER=s3`, view on application + People, replace API host without data loss for approved hires; load create RC on S3.
6. **Rejected/abandoned** — implement owner policy (§3.3) or document explicit “no purge” + disk budget.

Recommended delivery: **platform checkpoint** on an owner-named branch; **not** bundled silently into People slice work.

---

## 9. History

| Commit | Action |
|--------|--------|
| `96c033b1` | Implemented module→staging/durable routing + `_staging` root (**not authorized** as docs-only task; broke existing keys). |
| `c1566153` | Revert of `96c033b1`. |
| `2c6c00a1` | Owner: application-folder S3 layout on approve (§3.1) — doc only. |
| (follow-up) | Onboarding staging + approve dual-promote in `app.core.storage` + `promote_people_documents_from_application`. |

---

## 10. Ops reference

- S3 bucket: `truckerp-015421055625-us-east-1-an` (see `.cursor/rules/s3-document-storage.mdc`).
- Secrets: SSM on EC2; local laptop uses `Truck_erp/local.env` + `docker-compose.windows.yml` — unrelated to this lifecycle spec.
