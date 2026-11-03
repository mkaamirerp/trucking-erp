#!/usr/bin/env python3
"""
Release preflight — fail closed. Does NOT deploy.

Usage:
  python scripts/git_safety/release_preflight.py [base_ref]
  Default base_ref: origin/Dispatch
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

_GIT_SAFETY = Path(__file__).resolve().parent
sys.path.insert(0, str(_GIT_SAFETY))

from lib import (
    REPO_ROOT,
    changed_files_in_range,
    classify_path,
    eprint,
    load_manifest,
    parse_compose_auth_env,
    run_git,
)


def _require_file(rel: str, errors: list[str]) -> str | None:
    p = REPO_ROOT / rel
    if not p.is_file():
        errors.append(f"missing required file: {rel}")
        return None
    return p.read_text(encoding="utf-8")


def _migration_files(paths: list[str]) -> list[str]:
    out: list[str] = []
    for p in paths:
        if p.startswith("alembic_platform/versions/") or p.startswith("alembic_tenant/versions/"):
            if p.endswith(".py") and "__pycache__" not in p:
                out.append(p)
    return out


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else "origin/Dispatch"
    manifest = load_manifest()
    errors: list[str] = []
    warnings: list[str] = []

    r = run_git("rev-parse", "--verify", base)
    if r.returncode != 0:
        errors.append(f"base ref not found: {base} ({r.stderr.strip()})")
        changed: list[str] = []
    else:
        try:
            changed = changed_files_in_range(base)
        except RuntimeError as exc:
            errors.append(str(exc))
            changed = []

    eprint(f"release_preflight: range {base}..HEAD ({len(changed)} files)")

    for path in changed:
        if classify_path(path, manifest) == "NEVER":
            errors.append(f"NEVER COMMIT path in range: {path}")

    protected = [p for p in changed if classify_path(p, manifest) == "PROTECTED"]
    if protected:
        if os.environ.get("TRUCKERP_PROTECTED_APPROVED", "").strip() not in ("1", "yes", "true"):
            errors.append(
                f"PROTECTED changes in range ({len(protected)} files) — set TRUCKERP_PROTECTED_APPROVED=1 after review"
            )
        else:
            warnings.append(f"PROTECTED changes acknowledged: {len(protected)} files")

    compose = _require_file("docker-compose.yml", errors)
    if compose:
        env = parse_compose_auth_env(compose)
        req = manifest["ec2_compose_requirements"]
        if env.get("BASE_DOMAIN") != req["BASE_DOMAIN"]:
            errors.append(
                f"docker-compose.yml BASE_DOMAIN={env.get('BASE_DOMAIN')!r} expected {req['BASE_DOMAIN']!r}"
            )
        if env.get("COOKIE_DOMAIN") != req["COOKIE_DOMAIN"]:
            errors.append(
                f"docker-compose.yml COOKIE_DOMAIN={env.get('COOKIE_DOMAIN')!r} expected {req['COOKIE_DOMAIN']!r}"
            )
        if req.get("PUBLIC_APP_PORT_must_be_absent") and env.get("PUBLIC_APP_PORT"):
            errors.append(f"docker-compose.yml must not set PUBLIC_APP_PORT (found {env.get('PUBLIC_APP_PORT')!r})")

    # Secret patterns in full diff text (names only in output)
    diff = run_git("diff", f"{base}...HEAD")
    if diff.returncode == 0 and diff.stdout:
        for pat in manifest.get("never_commit_content_regex", []):
            if re.search(pat, diff.stdout):
                errors.append(f"Outgoing diff matches secret pattern: {pat}")
                break

    migrations = _migration_files(changed)
    if migrations:
        warnings.append(
            f"Migration files in range ({len(migrations)}) — require separate production approval before tenant_upgrade_head on EC2"
        )
        for m in migrations[:10]:
            warnings.append(f"  migration: {m}")
        if len(migrations) > 10:
            warnings.append(f"  ... and {len(migrations) - 10} more")

    # Tests (best effort on dev laptop)
    if os.environ.get("TRUCKERP_PREFLIGHT_SKIP_TESTS") == "1":
        warnings.append("TRUCKERP_PREFLIGHT_SKIP_TESTS=1 — pytest/npm not run")
    else:
        py_env = os.environ.copy()
        py_env.setdefault("TRUCKERP_DEV_PLAYGROUND", "1")
        py = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "tests/test_git_safety_phase1.py",
                "-q",
                "--confcutdir=scripts/git_safety",
            ],
            cwd=REPO_ROOT,
            env=py_env,
            capture_output=True,
            text=True,
        )
        if py.returncode != 0:
            errors.append("tests/test_git_safety_phase1.py failed")
            eprint(py.stdout)
            eprint(py.stderr)
        npm = subprocess.run(
            ["npm", "run", "build"],
            cwd=REPO_ROOT / "apps" / "web",
            capture_output=True,
            text=True,
            shell=True,
        )
        if npm.returncode != 0:
            errors.append("apps/web npm run build failed (set TRUCKERP_PREFLIGHT_SKIP_TESTS=1 to skip)")
            eprint(npm.stderr[-2000:] if npm.stderr else npm.stdout[-2000:])

    docker = subprocess.run(
        ["docker", "compose", "-f", "docker-compose.yml", "config"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    if docker.returncode != 0:
        warnings.append("docker compose config failed (Docker not available?) — cannot verify image build readiness")
    else:
        eprint("docker compose config: OK")

    for w in warnings:
        eprint(f"WARNING: {w}")

    if errors:
        eprint("release_preflight: FAIL")
        for e in errors:
            eprint(f"  ERROR: {e}")
        return 1

    eprint("release_preflight: PASS (does not deploy)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
