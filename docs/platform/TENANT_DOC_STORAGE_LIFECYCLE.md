# Tenant document storage lifecycle

## Model

- **In progress** (onboarding uploads, fuel/toll import **stage** PDFs, load workspace draft PDFs): stored under **local staging** only (`{local_storage_dir}/_staging` by default). Cheap to purge; does not fill durable disk/S3 with throwaway bytes.
- **Committed** (approve onboarding → people docs, fuel/toll **import** save, toll PDF, pay/company docs, load commercial evidence after promote): stored on **durable** backend — **S3** when `STORAGE_PROVIDER=s3`, else the main local root.

Routing is centralized in `app.core.storage.get_storage(module)` via `STAGING_STORAGE_MODULES`.

## Ops

- Set `STORAGE_PROVIDER=s3` (and bucket/region via existing settings) on API hosts for durable paths.
- Optional `STAGING_LOCAL_STORAGE_DIR` overrides the staging root; default is `<LOCAL_STORAGE_DIR>/_staging`.

## Not in this checkpoint

- Promoting load workspace draft PDFs to S3 on **Create load** remains a separate change (draft module stays staging until then).
