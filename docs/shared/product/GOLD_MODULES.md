# TruckERP gold modules

Each product module that has a verified production freeze gets:

- a **gold branch** (`gold/<module>`) pointing at the exact commit
- an **immutable tag** (`<module>-gold-YYYY-MM-DD`) at that same commit
- a **manifest** listing dependent files, the baked image (if applicable), and parked bugs

Do **not** mix modules in one gold move. Do **not** build production from a dirty tree.

| Module | Branch | Manifest | Current gold commit | Immutable tag | Status |
|---|---|---|---|---|---|
| Driver licence (OpenCV → processed JPEG → PDF417) | `gold/dl` | [DL_GOLD_MANIFEST.md](../../dl_parser/DL_GOLD_MANIFEST.md) | `ac650fff` | `dl-gold-2026-09-12` | **FINISHED** |
| Load Parser | `gold/load-parser` | [LOAD_PARSER_GOLD_MANIFEST.md](../../load_parser/LOAD_PARSER_GOLD_MANIFEST.md) | `7df3513b` | `load-parser-gold-2026-09-07` | **FINISHED** |
| Fuel | `gold/fuel` | [FUEL_GOLD_MANIFEST.md](../../fuel/FUEL_GOLD_MANIFEST.md) | verified on `people-slice-1` | `fuel-gold-2026-11-16` | **FINISHED** |
| Tolls | `main` | [docs/tolls/MASTER.md](../../tolls/MASTER.md) | verified | `tolls-finished` | **FINISHED** |
| Signup & Workspace Intake | `people-slice-1` | [docs/signup/MASTER.md](../../signup/MASTER.md) | verified | `signup-finished` | **FINISHED** |
| Tenant Identity & Login | `people-slice-1` | [docs/auth/TENANT_IDENTITY_MODEL.md](../../auth/TENANT_IDENTITY_MODEL.md) | Checkpoint B | `auth-finished` | **FINISHED** |
| Onboarding Application | `people-slice-1` | [ANCHOR_MULTI_ROLE_ONBOARDING_MVP.md](../../application_onboarding/ANCHOR_MULTI_ROLE_ONBOARDING_MVP.md) | verified | `onboarding-finished` | **FINISHED** |
| Brokers & Contacts | `people-slice-1` | [COMPANY_CONTACT_DOCUMENT_SAFETY.md](../../compliance/COMPANY_CONTACT_DOCUMENT_SAFETY.md) | verified | `broker-finished` | **FINISHED** |
| Fleet / Assets | `people-slice-1` | [docs/assets_fleet/MASTER.md](../../assets_fleet/MASTER.md) | commit `b0ed01d` | `fleet-v1-finished` | **FINISHED** |
| Database & Schemas | `people-slice-1` | `alembic_tenant/` | pristine (single head) | `db-pristine` | **FINISHED** |
| Dispatch | `people-slice-1` | [docs/load_trip/MASTER.md](../../load_trip/MASTER.md) | active development | in progress | **ONGOING** |
| Dashboard | `people-slice-1` | `apps/web/src/pages/DashboardPage.tsx` | active development | in progress | **IN PROGRESS** |
| Platform Admin Shell | `people-slice-1` | [PLATFORM_ADMIN_WEB_SHELL.md](../../platform/PLATFORM_ADMIN_WEB_SHELL.md) | active development | in progress | **ONGOING** |
| RBAC / AuthZ | `people-slice-1` | [CASBIN_RBAC_DECISIONS.md](../../reviews/CASBIN_RBAC_DECISIONS.md) | redesign | Casbin migration | **REBUILD ON CASBIN** |
| Email Intake | `people-slice-1` | [GMAIL_AUTOMATIC_INGESTION.md](../../email_intake/GMAIL_AUTOMATIC_INGESTION.md) | background engine | stable | **CLEAN / RUNNING** |

When a new gold module is created, add a row here and a sibling `*_GOLD_MANIFEST.md` that lists **only that module's files**.
