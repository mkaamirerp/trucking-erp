# Phase 1 — Git, configuration & database protection

Read-only audit and guards for **local development** vs **EC2 production**. These tools do **not** deploy, migrate production, or change `start_api_with_ssm.sh` behavior on EC2.

## Install (laptop)

```powershell
cd C:\ERP\trucking-erp-local
.\scripts\git_safety\install_hooks.ps1
```

## Commands

| Script | Purpose |
|--------|---------|
| `staged_content_guard.py` | Pre-commit: NEVER / PROTECTED / secret patterns |
| `local_db_guard.py` | Block laptop-host DB URLs that look like production |
| `local_alembic_wrapper.py` | Run Alembic on laptop only after `local_db_guard` |
| `release_preflight.py` | Full outgoing range check before release review |

### Protected commits

Set **`TRUCKERP_PROTECTED_APPROVED=1`** only after owner review when staging auth, compose, nginx, or migrations.

### Local DB

- External config: `C:\ERP\Truck_erp\local.env` + `docker-compose.local.yml` (**outside git**).
- Laptop-host Alembic: prefer `docker exec truckerp-api` + `tenant_upgrade_head.sh`.
- Optional: `TRUCKERP_LOCAL_STACK=1` in env when URLs use Docker service host `truckerp-postgres`.

### Release preflight

```bash
python scripts/git_safety/release_preflight.py origin/Dispatch
```

Does **not** trigger deployment. Set `TRUCKERP_PREFLIGHT_SKIP_TESTS=1` to skip pytest/npm when Docker/npm unavailable.

## Classifications

See `manifest.json`: **NEVER COMMIT**, **PROTECTED**, **NORMAL**.

Production migration execution remains **`scripts/tenant_upgrade_head.sh`** inside **`truckerp-api`** — not modified by Phase 1.
