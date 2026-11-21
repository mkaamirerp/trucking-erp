#!/usr/bin/env bash
# THE way to install (or upgrade) a Platform database: canonical migrations, then the reference-data seed.
# Run inside the API container (DATABASE_URL / secrets are there):
#   docker exec truckerp-api bash -lc 'cd /app && bash tools/platform_install.sh'
# Fresh installs never stamp. Both steps are safe to re-run.
set -euo pipefail
cd "$(dirname "$0")/.."
alembic -c alembic_platform.ini upgrade head
python -m app.scripts.seed_platform_reference
