"""Phase 1 git / DB safety guard tests (disposable fixtures only)."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
GIT_SAFETY = REPO_ROOT / "scripts" / "git_safety"


def _run_guard(env: dict | None = None, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    merged = os.environ.copy()
    if env:
        merged.update(env)
    return subprocess.run(
        [sys.executable, str(GIT_SAFETY / "staged_content_guard.py")],
        cwd=cwd or REPO_ROOT,
        env=merged,
        capture_output=True,
        text=True,
    )


def _init_temp_repo() -> Path:
    td = Path(tempfile.mkdtemp(prefix="truckerp_git_safety_"))
    subprocess.run(["git", "init", "-q"], cwd=td, check=True)
    subprocess.run(["git", "config", "user.email", "test@test"], cwd=td, check=True)
    subprocess.run(["git", "config", "user.name", "test"], cwd=td, check=True)
    # minimal manifest + lib for hook
    (td / "scripts" / "git_safety").mkdir(parents=True)
    for name in ("lib.py", "manifest.json", "staged_content_guard.py", "production_db_fingerprints.txt"):
        src = GIT_SAFETY / name
        if src.is_file():
            (td / "scripts" / "git_safety" / name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    return td


def test_classify_normal_dispatch_file():
    sys.path.insert(0, str(GIT_SAFETY))
    from lib import classify_path, load_manifest

    m = load_manifest()
    assert classify_path("apps/web/src/pages/DispatchHomeDashboard.tsx", m) == "NORMAL"


def test_classify_protected_auth():
    sys.path.insert(0, str(GIT_SAFETY))
    from lib import classify_path, load_manifest

    m = load_manifest()
    assert classify_path("app/routers/auth.py", m) == "PROTECTED"
    assert classify_path("docker-compose.yml", m) == "PROTECTED"


def test_classify_never_local_env():
    sys.path.insert(0, str(GIT_SAFETY))
    from lib import classify_path, load_manifest

    m = load_manifest()
    assert classify_path("local.env", m) == "NEVER"
    assert classify_path("docker-compose.local.yml", m) == "NEVER"


def test_staged_secret_rejected():
    td = _init_temp_repo()
    secret = td / "local.env"
    secret.write_text("DATABASE_URL=postgresql://user:pass@evil.rds.amazonaws.com/db\n", encoding="utf-8")
    subprocess.run(["git", "add", "local.env"], cwd=td, check=True)
    r = _run_guard(cwd=td)
    assert r.returncode == 1
    assert "NEVER" in r.stderr or "NEVER" in r.stdout or "BLOCK" in r.stderr


def test_protected_compose_requires_approval():
    td = _init_temp_repo()
    compose = td / "docker-compose.yml"
    compose.write_text("services:\n  truckerp-api:\n    environment:\n      BASE_DOMAIN: truckerp.me\n", encoding="utf-8")
    subprocess.run(["git", "add", "docker-compose.yml"], cwd=td, check=True)
    r = _run_guard(cwd=td)
    assert r.returncode == 1
    r2 = _run_guard(cwd=td, env={"TRUCKERP_PROTECTED_APPROVED": "1"})
    assert r2.returncode == 0


def test_normal_dispatch_file_allowed():
    td = _init_temp_repo()
    f = td / "apps/web/src/foo.tsx"
    f.parent.mkdir(parents=True)
    f.write_text("export default function X() { return null; }\n", encoding="utf-8")
    subprocess.run(["git", "add", "apps/web/src/foo.tsx"], cwd=td, check=True)
    r = _run_guard(cwd=td)
    assert r.returncode == 0


def test_local_db_guard_blocks_rds_on_laptop():
    sys.path.insert(0, str(GIT_SAFETY))
    from lib import check_local_db_urls

    env = {
        "DATABASE_URL": "postgresql://u:p@mydb.abc123.us-east-1.rds.amazonaws.com:5432/app",
        "TRUCKERP_LOCAL_DB_ALLOW_HOSTS": "127.0.0.1,localhost",
    }
    issues = check_local_db_urls(env)
    assert any("fingerprint" in i or "rds" in i for i in issues)


def test_local_db_guard_allows_localhost():
    sys.path.insert(0, str(GIT_SAFETY))
    from lib import check_local_db_urls

    env = {
        "TENANT_DATABASE_URL": "postgresql://u:p@127.0.0.1:5433/tenant_demo",
        "TRUCKERP_LOCAL_DB_ALLOW_HOSTS": "127.0.0.1,localhost",
    }
    assert check_local_db_urls(env) == []


def test_compose_parse_ec2_requirements():
    sys.path.insert(0, str(GIT_SAFETY))
    from lib import parse_compose_auth_env

    text = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    env = parse_compose_auth_env(text)
    assert env.get("BASE_DOMAIN") == "truckerp.me"
    assert env.get("COOKIE_DOMAIN") == ".truckerp.me"
    assert not env.get("PUBLIC_APP_PORT")


def test_migration_path_flagged_protected():
    sys.path.insert(0, str(GIT_SAFETY))
    from lib import classify_path, load_manifest

    m = load_manifest()
    assert classify_path("alembic_tenant/versions/abc123_test.py", m) == "PROTECTED"
