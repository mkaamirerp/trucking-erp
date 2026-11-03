"""Shared helpers for TruckERP git / DB safety guards (Phase 1)."""

from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = Path(__file__).resolve().parent / "manifest.json"
FINGERPRINTS_PATH = Path(__file__).resolve().parent / "production_db_fingerprints.txt"


def git_cwd() -> Path:
    """Git operations run in TRUCKERP_GIT_ROOT, else cwd when it is a repo, else script repo root."""
    explicit = os.environ.get("TRUCKERP_GIT_ROOT", "").strip()
    if explicit:
        return Path(explicit)
    cwd = Path.cwd()
    if (cwd / ".git").exists():
        return cwd
    return REPO_ROOT


def load_manifest() -> dict:
    with MANIFEST_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def run_git(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd or git_cwd(),
        capture_output=True,
        text=True,
        check=False,
    )


def staged_files() -> list[str]:
    r = run_git("diff", "--cached", "--name-only", "--diff-filter=ACMR")
    if r.returncode != 0:
        raise RuntimeError(r.stderr or "git diff --cached failed")
    return [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]


def file_text_at_index(path: str, cached: bool = True) -> str | None:
    flag = ":0" if cached else ""
    r = run_git("show", f":{flag}{path}")
    if r.returncode != 0:
        return None
    return r.stdout


def changed_files_in_range(rev_range: str) -> list[str]:
    r = run_git("diff", "--name-only", f"{rev_range}...HEAD")
    if r.returncode != 0:
        r = run_git("diff", "--name-only", rev_range, "HEAD")
    if r.returncode != 0:
        raise RuntimeError(f"git diff failed for range {rev_range!r}: {r.stderr}")
    return [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]


def matches_any_glob(path: str, globs: Iterable[str]) -> bool:
    norm = path.replace("\\", "/")
    for g in globs:
        if fnmatch.fnmatch(norm, g) or fnmatch.fnmatch(norm, f"**/{g}"):
            return True
        if fnmatch.fnmatch(os.path.basename(norm), g):
            return True
    return False


def matches_any_regex(path: str, patterns: Iterable[str]) -> bool:
    norm = path.replace("\\", "/")
    for pat in patterns:
        if re.search(pat, norm):
            return True
    return False


def classify_path(path: str, manifest: dict) -> str:
    if matches_any_glob(path, manifest["never_commit_globs"]) or matches_any_regex(
        path, manifest["never_commit_path_regex"]
    ):
        return "NEVER"
    if matches_any_glob(path, manifest["protected_globs"]):
        return "PROTECTED"
    return "NORMAL"


def scan_staged_secrets(manifest: dict) -> list[str]:
    issues: list[str] = []
    for path in staged_files():
        blob = file_text_at_index(path)
        if blob is None:
            continue
        for pat in manifest.get("never_commit_content_regex", []):
            if re.search(pat, blob):
                issues.append(f"{path}: staged content matches secret pattern")
                break
    return issues


def load_db_fingerprints() -> list[str]:
    if not FINGERPRINTS_PATH.is_file():
        return []
    out: list[str] = []
    for line in FINGERPRINTS_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line.lower())
    return out


def db_url_host(url: str) -> str:
    try:
        parsed = urlparse(url.replace("postgresql+asyncpg", "postgresql", 1))
        return (parsed.hostname or "").lower()
    except Exception:
        return ""


def is_authoritative_api_container() -> bool:
    return Path("/app/alembic_tenant.ini").is_file() and Path("/app/alembic_platform.ini").is_file()


def local_laptop_host_context() -> bool:
    if is_authoritative_api_container():
        return False
    if os.environ.get("TRUCKERP_AUTHORITATIVE_CONTAINER") == "1":
        return False
    return True


def check_local_db_urls(env: dict[str, str]) -> list[str]:
    """Block laptop-side migration commands from targeting prod-like DB hosts."""
    if not local_laptop_host_context():
        return []
    if env.get("TRUCKERP_LOCAL_DB_GUARD") == "0":
        return ["TRUCKERP_LOCAL_DB_GUARD=0 is forbidden outside disposable test runs"]

    allow = env.get("TRUCKERP_LOCAL_DB_ALLOW_HOSTS", "127.0.0.1,localhost,truckerp-postgres")
    allow_hosts = {h.strip().lower() for h in allow.split(",") if h.strip()}
    fingerprints = load_db_fingerprints()
    keys = (
        "DATABASE_URL",
        "TENANT_DATABASE_URL",
        "ALEMBIC_TENANT_DATABASE_URL",
        "POSTGRES_ADMIN_URL",
        "ASYNC_DATABASE_URL",
    )
    issues: list[str] = []
    for key in keys:
        val = (env.get(key) or "").strip()
        if not val:
            continue
        host = db_url_host(val)
        if not host:
            issues.append(f"{key}: could not parse host")
            continue
        for frag in fingerprints:
            if frag in host or frag in val.lower():
                issues.append(f"{key}: host matches production fingerprint ({frag})")
        if host not in allow_hosts:
            issues.append(
                f"{key}: host {host!r} not in TRUCKERP_LOCAL_DB_ALLOW_HOSTS ({allow})"
            )
    return issues


def parse_compose_auth_env(compose_text: str) -> dict[str, str | None]:
    """Extract truckerp-api environment keys from compose YAML (line-based, no PyYAML dep)."""
    found: dict[str, str | None] = {}
    in_api = False
    in_env = False
    for line in compose_text.splitlines():
        if re.match(r"^\s*truckerp-api:\s*$", line):
            in_api = True
            in_env = False
            continue
        if in_api and re.match(r"^\S", line) and not line.startswith(" "):
            if not line.strip().startswith("#"):
                break
        if in_api and re.match(r"^\s+environment:\s*$", line):
            in_env = True
            continue
        if in_api and in_env:
            m = re.match(r"^\s+([A-Z_]+):\s*(.+)$", line)
            if m:
                key, raw = m.group(1), m.group(2).strip().strip('"').strip("'")
                found[key] = raw
            elif re.match(r"^\s+\S", line) and not line.startswith(" " * 6):
                in_env = False
    return found


def eprint(*args: object) -> None:
    print(*args, file=sys.stderr)
