# Tenant document storage lifecycle

**Status:** Owner specification (target behavior). **Not implemented** as of `people-slice-1` after revert of commit `96c033b1` (see §9).

**Authority:** Product intent from owner discussion (2026-11-07). Engineering must not ship module routing or a separate `_staging` root until the gates in §8 pass.

---

## 1. Principle

| Phase | Where bytes live | In backups / DR |
|--------|------------------|-----------------|
| **In progress** (parse, review, uncommitted intake) | **Ephemeral local** on the API host (tenant-scoped paths) | No — disposable if the host is replaced |
| **Committed** (Save, Process, Create load, Approve, HR save) | **S3** under `{tenant_slug}/{module}/…` | Yes — DB `storage_key` + module are the contract |

Durable objects are always **`{tenant_slug}/{module}/…`**, never a single flat folder.

Prod default: **`STORAGE_PROVIDER=s3`** for committed bytes. Staging is always local (or a dedicated scratch volume).

---

## 2. One-server limit (why staging exists)

TruckERP on a small EC2 host uses **one** API container and **one** local volume (`LOCAL_STORAGE_DIR`, often `storage_persistent`).

- **In-progress** uploads (fuel PDF stage, toll review, load workspace draft, applicant upload before approve) must **not** fill that disk as if they were permanent.
- **Committed** tenant documents must **not** depend on that disk in production — they belong in **S3** so rebuild/replace of the server does not lose hire packets, RC PDFs, fuel imports, or toll files.

Draft-first is an **ops** rule, not a stored `draft` status on every screen.

---

## 3. Onboarding / hiring (locked rule)

`person_applications` stays a **separate, locked application record** (audit / compliance). Approval does **not** delete or merge away the application; it freezes the intake JSON and links `person_id`.

### 3.1 Two durable copies at approval

When an application is **approved** and document promotion runs, **both** of the following must end on **S3** (when `STORAGE_PROVIDER=s3`):

1. **People operational docs** — new rows under module **`people_docs`** (`people_documents` / `people_document_files`), as today via `copy_storage_blob_to_person_document`.
2. **Application record** — the **same hire packet** must remain viewable on the **locked application** (admin review, re-open closed application, litigation): intake `documents` / `files` slots must point at **durable** keys (typically still under **`applicant_dl`** / **`applicant_docs`**, but bytes on S3), not forever on ephemeral server disk.

Copying only into `people_docs` while leaving `applicant_*` on local staging is **not** compliant: the application’s own “View document” and any approve-time read of intake keys must use durable storage.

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

## 6. Current code (pre-routing; after revert)

- One global **`storage_provider`** (`local` or `s3`) in `app.core.storage.get_storage()` for **all** modules.
- **Approve → People** copies blobs via `promote_people_documents_from_application` / `copy_storage_blob_to_person_document` onto whatever backend is active (does **not** yet enforce dual S3 promotion for application intake keys).
- **Create load** RC promotion to durable commercial storage is **not** complete as a strict local→S3 handoff; workspace draft PDFs can remain on local paths until promote is built.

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

1. **Onboarding approve** — atomic promote: `people_docs` **and** update application intake keys to durable `applicant_*` S3 objects (two copies or shared key policy documented; both views must work).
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
| This file | Canonical spec replacing the 17-line stub. |

---

## 10. Ops reference

- S3 bucket: `truckerp-015421055625-us-east-1-an` (see `.cursor/rules/s3-document-storage.mdc`).
- Secrets: SSM on EC2; local laptop uses `Truck_erp/local.env` + `docker-compose.windows.yml` — unrelated to this lifecycle spec.
