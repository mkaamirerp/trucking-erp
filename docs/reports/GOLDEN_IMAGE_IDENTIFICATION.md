# Golden demo image identification

**Generated:** 2026-11-01 (UTC, playground host)  
**Purpose:** Protect running “golden” API/nginx images and map them to git.

## Protected Docker tags

Running containers were tagged so `latest` rebuilds cannot erase the reference:

| Tag | Image ID |
|-----|----------|
| `truckerp-api:golden-2026-11-01` | `sha256:3373aa88d0b9bff9fd53723fc7f32100643456f4c580ad49dc0d7e029003db05` |
| `truckerp-nginx:golden-2026-11-01` | `sha256:26abb715d36fe3910e92f85ba91ddc93eb567b091dcf61e292689d80b8f208e5` |

Same digests as prior tags `demo-golden-20261031-0122et` / `golden-oct31-0122`.

API source copied read-only to: `/home/admin/golden_api_app` (`docker cp truckerp-api:/app`).

## Git backup branch

| Item | Value |
|------|--------|
| Branch | `backup/gpt-review-68b6c29` → `68b6c29ec80c7b753d461d717d9a0a0dc365f794` |
| Push | `origin/backup/gpt-review-68b6c29` (success; no errors) |
| Commit subject | `fix(security): remove HTTP dev-playground load/trip wipe` |

No `.git` permission or lock issues observed when creating the branch on this host.

## API `app/` tree vs git (`diff -rq`, ignoring `__pycache__` / `*.pyc`)

Compared `/home/admin/golden_api_app/app` to `git archive <commit> app` for each candidate:

| Commit | Differing paths (count) | Notes |
|--------|-------------------------|--------|
| **`68b6c29`** | **1** | **Closest.** Only `app/routers/tenant_admin.py` differs. |
| `5e2f5a0` | 9 | Missing golden-only `app/deps/load_audit_actor.py`; several load/audit/reparse files differ. |
| `0a05bcc` | 9 | Same pattern as `5e2f5a0` (main tip). |
| `215b651` | 16 | CP5 release trim; more authz/equipment/loads drift. |
| `55fb1b4` | 16 | Dispatch F-02 tip; trailer/equipment drift vs golden. |

**Interpretation:** The golden API image matches git commit **`68b6c29`** for almost all of `app/`, except the running container still includes the **HTTP dev-playground reset loads/trips** block in `tenant_admin.py` that **`68b6c29` removes** (image likely built just before or without that security commit, or from a local layer). Treat **`68b6c29` + one router file drift** as the identification result.

## Nginx frontend bundle (served JS)

| Field | Value |
|-------|--------|
| File | `/usr/share/nginx/html/assets/index-CUPbpV4x.js` |
| Size | 2,778,605 bytes |
| mtime (container) | **2026-10-31 05:21 UTC** |

String search in that bundle:

| String | Present |
|--------|---------|
| `load-workspace-history` | **Yes** (1) |
| `Upload Revised RC` | **Yes** (1) |
| `Re-parse load` | **No** (0) |

Matches integrated-release load UI (History drawer, parked re-parse toolbar), not current `main` @ `0a05bcc` source.

## Summary table

| Layer | Closest git / artifact |
|-------|-------------------------|
| **API `app/`** | **`68b6c29ec80c7b753d461d717d9a0a0dc365f794`** (1-file drift: `tenant_admin.py`) |
| **Nginx JS** | Built **2026-10-31 05:21 UTC**; History + Upload Revised RC; no Re-parse toolbar string |
| **Protected tags** | `truckerp-api:golden-2026-11-01`, `truckerp-nginx:golden-2026-11-01` |
| **Host copy** | `/home/admin/golden_api_app` |

## Operations not performed (per task)

No pytest, migrations, rebuild, reload, deploy, or database writes. `main` and `gpt-review` branch refs were not modified.
