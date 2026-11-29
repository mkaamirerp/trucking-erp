"""Hard isolation rules for DB-mutating integration tests.

Production runtime does not import these checks into normal request paths except
when TEST_BYPASS_AUTH is active (already restricted to safe ENVIRONMENT).

Do not weaken these rules to “skip” on misconfiguration — fail loudly.
"""

from __future__ import annotations

import os
from urllib.parse import parse_qs, urlparse

# Live shared demo workspace: refused in throwaway mode. In demo mode (TRUCKERP_TEST_TARGET=demo, the default of
# tools/run_tests.sh) demo is the ONLY allowed tenant, with the destructive-SQL guard in tests/conftest.py.
FORBIDDEN_INTEGRATION_TENANT_SLUGS = frozenset({"demo"})
FORBIDDEN_INTEGRATION_TENANT_DB_NAMES = frozenset({"tenant_demo"})

# Production platform catalog and the Postgres service that hosts it.
# These identities are refused. They are not an allowlist.
PRODUCTION_PLATFORM_DB_NAMES = frozenset({"trucking_erp"})
PRODUCTION_PLATFORM_HOSTS = frozenset({"truckerp-postgres", "172.29.0.4"})

# Pytest may use only these platform connections. Any other host, alias,
# hostaddr, or dbname is refused, including a production database reached
# through a hostname that is not listed above.
ALLOWED_TEST_PLATFORM_CONNECTIONS = frozenset({
    ("db.example.invalid", "test"),
    # tools/run_tests.sh: throwaway Postgres on a private docker network (no real database reachable).
    ("truckerp-test-db", "platform_test"),
    ("truckerp-test-db", "postgres"),
    ("172.24.0.2", "platform_phase4c"),
    ("172.24.0.2", "postgres"),
    ("truckerp-phase4c-postgres", "platform_phase4c"),
    ("truckerp-phase4c-postgres", "postgres"),
})

# Pytest runs only inside the isolated environment started by tools/run_tests.sh
# (TRUCKERP_TEST_ISOLATED=1, throwaway Postgres host truckerp-test-db) — see the pytest session gate.
DEFAULT_INTEGRATION_TENANT_SLUG = "pytest"
DEFAULT_INTEGRATION_TENANT_DB_NAME = "tenant_pytest"

# Ephemeral DBs for isolated checks (CREATE/DROP inside temporary_check_database only).
TMP_CHECK_DB_PREFIX = "tmp_check_"

ENV_INTEGRATION_SLUG = "TRUCKERP_INTEGRATION_TENANT_SLUG"
ENV_INTEGRATION_DB = "TRUCKERP_INTEGRATION_TENANT_DB"
ENV_ALLOWED_DB_NAMES = "TRUCKERP_INTEGRATION_ALLOWED_DB_NAMES"
ENV_TEST_ISOLATED = "TRUCKERP_TEST_ISOLATED"
# Owner rule (2026-11-19): tests run on the demo company with the dev admin account. tools/run_tests.sh sets this to
# "demo" (default mode). The throwaway database is kept only for the schema tests that step migrations back and forth.
ENV_TEST_TARGET = "TRUCKERP_TEST_TARGET"
DEMO_TARGET = "demo"
DEMO_TENANT_SLUG = "demo"
DEMO_TENANT_DB = "tenant_demo"
DEMO_PLATFORM_DB = "trucking_erp"
DEMO_DB_HOST = "truckerp-postgres"
# Legacy name kept for the many tests that read it; it no longer means "use the live demo".
ENV_DEV_PLAYGROUND = ENV_TEST_ISOLATED

# The throwaway integration tenant that exists only inside the isolated test Postgres.
PLAYGROUND_DEFAULT_SLUG = "pytest"
PLAYGROUND_DEFAULT_DB = "tenant_pytest"
ISOLATED_TEST_DB_HOST = "truckerp-test-db"
ISOLATED_TEST_PLATFORM_DB = "platform_test"

# Every database-related env var the app/tests could connect through.
DB_ENV_VARS = (
    "DATABASE_URL",
    "POSTGRES_ADMIN_URL",
    "TENANT_DATABASE_URL",
    "ALEMBIC_TENANT_DATABASE_URL",
    "ASYNC_DATABASE_URL",
    "SQLALCHEMY_DATABASE_URI",
)


def demo_target_enabled() -> bool:
    """True when pytest runs against the live demo company (tools/run_tests.sh default mode)."""
    return (os.environ.get(ENV_TEST_TARGET) or "").strip().lower() == DEMO_TARGET


def dev_playground_enabled() -> bool:
    """True inside a test environment started by tools/run_tests.sh: the throwaway database
    (TRUCKERP_TEST_ISOLATED=1) or demo mode (TRUCKERP_TEST_TARGET=demo)."""
    if demo_target_enabled():
        return True
    return (os.environ.get(ENV_TEST_ISOLATED) or "").strip().lower() in {"1", "true", "yes"}


class IntegrationIsolationError(RuntimeError):
    """Raised when an integration test would touch demo/production shared tenant data."""


def is_tmp_check_database_name(db_name: str | None) -> bool:
    """True for tmp_check_<suffix> names created by temporary_check_database."""
    name = (db_name or "").strip().lower()
    if not name.startswith(TMP_CHECK_DB_PREFIX):
        return False
    suffix = name[len(TMP_CHECK_DB_PREFIX) :]
    return bool(suffix) and suffix.isalnum()


def integration_tenant_slug() -> str:
    if demo_target_enabled():
        return DEMO_TENANT_SLUG
    if dev_playground_enabled():
        return PLAYGROUND_DEFAULT_SLUG
    if os.environ.get(ENV_INTEGRATION_SLUG):
        return os.environ.get(ENV_INTEGRATION_SLUG, "").strip().lower()
    return ""


def integration_tenant_db_name() -> str:
    if demo_target_enabled():
        return DEMO_TENANT_DB
    if dev_playground_enabled():
        return PLAYGROUND_DEFAULT_DB
    if os.environ.get(ENV_INTEGRATION_DB):
        return os.environ.get(ENV_INTEGRATION_DB, "").strip().lower()
    return ""


def allowed_integration_db_names() -> frozenset[str]:
    if demo_target_enabled():
        return frozenset({DEMO_TENANT_DB})
    if dev_playground_enabled():
        return frozenset({PLAYGROUND_DEFAULT_DB})
    name = integration_tenant_db_name()
    names: set[str] = set()
    if name:
        names.add(name)
    extra = os.environ.get(ENV_ALLOWED_DB_NAMES) or ""
    for part in extra.split(","):
        p = part.strip().lower()
        if p:
            names.add(p)
    return frozenset(names)


def allowed_integration_slugs() -> frozenset[str]:
    slug = integration_tenant_slug()
    if not slug:
        return frozenset()
    return frozenset({slug})


def database_host_from_url(url: str) -> str:
    """Return the hostname from a PostgreSQL URL (no credentials returned)."""
    if not url or not str(url).strip():
        return ""
    return (urlparse(str(url).strip()).hostname or "").strip().lower()


def _test_platform_connection_identity(url: str) -> tuple[list[str], list[str]]:
    """Return every host and database name encoded in a PostgreSQL URL.

    Query parameters ``host``, ``hostaddr``, and ``dbname`` are included so an
    allowlisted path cannot hide a production target.
    """
    parsed = urlparse(url)
    scheme = (parsed.scheme or "").lower()
    if not scheme.startswith("postgres"):
        raise IntegrationIsolationError(
            "Integration isolation: refusing production platform connection. "
            "Unrecognized platform URL. Use the isolated platform database platform_phase4c."
        )
    if "," in (parsed.netloc or ""):
        raise IntegrationIsolationError(
            "Integration isolation: refusing production platform connection. "
            "Multiple hosts are not an allowed test platform identity."
        )
    hosts: list[str] = []
    if parsed.hostname:
        hosts.append(parsed.hostname.strip().lower())
    names: list[str] = []
    path_name = database_name_from_url(url)
    if path_name:
        names.append(path_name)
    for key, values in parse_qs(parsed.query, keep_blank_values=False).items():
        lowered = key.strip().lower()
        for value in values:
            item = value.strip().lower()
            if not item:
                continue
            if lowered in {"host", "hostaddr"}:
                hosts.append(item)
            elif lowered == "dbname":
                names.append(item)
    return hosts, names


def assert_test_platform_database_url_allowed(url: str | None, *, context: str) -> None:
    """Refuse every platform URL except the explicit isolated-test allowlist.

    The placeholder ``db.example.invalid/test`` and the phase4c platform
    database are allowed. Any other host, alias, or database name fails closed.

    The production platform DB (trucking_erp on truckerp-postgres) is never allowed, in any mode.
    """
    if not url or not str(url).strip():
        raise IntegrationIsolationError(
            f"Integration isolation: platform database URL missing ({context})."
        )
    raw = str(url).strip()
    hosts, names = _test_platform_connection_identity(raw)
    if demo_target_enabled():
        # Demo mode: the one real platform catalog on the real Postgres host, nothing else.
        if not hosts or not names or any(h != DEMO_DB_HOST for h in hosts) or any(n != DEMO_PLATFORM_DB for n in names):
            raise IntegrationIsolationError(
                f"Integration isolation: demo mode allows only {DEMO_DB_HOST}/{DEMO_PLATFORM_DB} ({context})."
            )
        return
    if not hosts or not names:
        raise IntegrationIsolationError(
            f"Integration isolation: refusing production platform connection "
            f"({context}). The URL has no allowlisted host and database. "
            f"Use the isolated platform database platform_test."
        )
    for host in hosts:
        for name in names:
            if (
                host in PRODUCTION_PLATFORM_HOSTS
                or name in PRODUCTION_PLATFORM_DB_NAMES
                or (host, name) not in ALLOWED_TEST_PLATFORM_CONNECTIONS
            ):
                raise IntegrationIsolationError(
                    f"Integration isolation: refusing production platform connection "
                    f"host={host} database={name} ({context}). "
                    f"Tests must not insert or delete platform_tenants on the production "
                    f"platform database. Use the isolated platform database platform_phase4c."
                )


def database_name_from_url(url: str) -> str:
    """Return PostgreSQL database name from a URL (no credentials returned)."""
    if not url or not str(url).strip():
        return ""
    parsed = urlparse(str(url).strip())
    path = (parsed.path or "").lstrip("/")
    # path may be "dbname" or "dbname?params" depending on parser
    return path.split("?", 1)[0].strip().lower()


def assert_integration_db_name_allowed(db_name: str | None, *, context: str) -> None:
    name = (db_name or "").strip().lower()
    if not name:
        raise IntegrationIsolationError(
            f"Integration isolation: empty tenant database name ({context}). "
            f"Run tests through tools/run_tests.sh (TENANT_DATABASE_URL must be "
            f"{PLAYGROUND_DEFAULT_DB!r} on the isolated test database)."
        )
    if name in FORBIDDEN_INTEGRATION_TENANT_DB_NAMES and not demo_target_enabled():
        raise IntegrationIsolationError(
            f"Integration isolation: refusing tenant DB {name!r} ({context}). "
            f"Mutating {sorted(FORBIDDEN_INTEGRATION_TENANT_DB_NAMES)} is forbidden. "
            f"Point TENANT_DATABASE_URL / ALEMBIC_TENANT_DATABASE_URL at "
            f"{integration_tenant_db_name()!r}."
        )
    allowed = allowed_integration_db_names()
    if name not in allowed:
        raise IntegrationIsolationError(
            f"Integration isolation: tenant DB {name!r} is not an allowed integration "
            f"database ({context}). Allowed: {sorted(allowed)}. "
            f"Refusing non-dedicated / production tenant DBs."
        )


def assert_integration_tenant_slug_allowed(slug: str | None, *, context: str) -> None:
    s = (slug or "").strip().lower()
    if not s:
        raise IntegrationIsolationError(
            f"Integration isolation: empty tenant slug ({context}). "
            f"Use Host {integration_tenant_slug()}.truckerp.me."
        )
    if s in FORBIDDEN_INTEGRATION_TENANT_SLUGS and not demo_target_enabled():
        raise IntegrationIsolationError(
            f"Integration isolation: refusing tenant slug {s!r} ({context}). "
            f"Host must not resolve to the live demo tenant. "
            f"Use slug {integration_tenant_slug()!r}."
        )
    if s not in allowed_integration_slugs():
        raise IntegrationIsolationError(
            f"Integration isolation: tenant slug {s!r} is not the dedicated "
            f"integration tenant ({context}). Allowed: {sorted(allowed_integration_slugs())}."
        )


def assert_integration_host_allowed(host: str | None, *, context: str) -> None:
    h = (host or "").strip().lower()
    if not h:
        raise IntegrationIsolationError(f"Integration isolation: empty Host ({context}).")
    # Strip port if present
    h = h.split(":", 1)[0]
    if (h == "demo.truckerp.me" or h.startswith("demo.")) and not demo_target_enabled():
        raise IntegrationIsolationError(
            f"Integration isolation: refusing Host {h!r} ({context}). "
            f"demo.truckerp.me maps to the live demo tenant. "
            f"Use {integration_tenant_slug()}.truckerp.me."
        )
    expected = f"{integration_tenant_slug()}.truckerp.me"
    if h != expected and not h.startswith(f"{integration_tenant_slug()}."):
        raise IntegrationIsolationError(
            f"Integration isolation: Host {h!r} is not the dedicated integration "
            f"host ({context}). Expected {expected!r}."
        )


def assert_tenant_database_url_allowed(url: str | None, *, context: str) -> None:
    if not url or not str(url).strip():
        raise IntegrationIsolationError(
            f"Integration isolation: TENANT_DATABASE_URL / ALEMBIC_TENANT_DATABASE_URL "
            f"missing ({context}). Set it to database {integration_tenant_db_name()!r}."
        )
    assert_integration_db_name_allowed(database_name_from_url(url), context=context)


def assert_environment_allows_integration_mutation(*, context: str) -> None:
    """Fail if caller still looks like production shared-demo (beyond URL checks)."""
    env = (os.environ.get("ENVIRONMENT") or "").strip().lower()
    # conftest forces ENVIRONMENT=test for pytest; production runtime must not mutate via these helpers.
    if env in {"production", "prod"}:
        raise IntegrationIsolationError(
            f"Integration isolation: ENVIRONMENT={env!r} ({context}). "
            f"DB-mutating integration helpers refuse production/shared-demo environments."
        )


def _assert_demo_test_environment(e) -> None:
    """Demo mode: the platform catalog and tenant_demo only. No admin URL (no CREATE/DROP DATABASE), no other DB."""
    if (e.get("POSTGRES_ADMIN_URL") or "").strip():
        raise IntegrationIsolationError(
            "Integration isolation: demo mode must not have POSTGRES_ADMIN_URL (no CREATE/DROP DATABASE)."
        )
    for key in DB_ENV_VARS:
        raw = (e.get(key) or "").strip()
        if not raw:
            continue
        hosts, names = _test_platform_connection_identity(raw)
        allowed = {DEMO_PLATFORM_DB, DEMO_TENANT_DB}
        if any(h != DEMO_DB_HOST for h in hosts) or any(n not in allowed for n in names):
            raise IntegrationIsolationError(
                f"Integration isolation: {key} must point at {DEMO_DB_HOST} database "
                f"{DEMO_PLATFORM_DB!r} or {DEMO_TENANT_DB!r} in demo mode."
            )


def assert_isolated_test_environment(env: dict[str, str] | None = None) -> None:
    """Refuse to run tests that could reach a real database.

    Every database env var must be unset, the offline placeholder, or (with TRUCKERP_TEST_ISOLATED=1)
    the throwaway Postgres host. Production hosts and the production platform/demo names are refused
    in every mode. Called from the pytest session gate.
    """
    e = os.environ if env is None else env
    if (e.get(ENV_TEST_TARGET) or "").strip().lower() == DEMO_TARGET:
        _assert_demo_test_environment(e)
        return
    isolated = (e.get(ENV_TEST_ISOLATED) or "").strip().lower() in {"1", "true", "yes"}
    for key in DB_ENV_VARS:
        raw = (e.get(key) or "").strip()
        if not raw:
            continue
        hosts, names = _test_platform_connection_identity(raw)
        for host in hosts:
            if host in PRODUCTION_PLATFORM_HOSTS:
                raise IntegrationIsolationError(
                    f"Integration isolation: {key} points at the production Postgres host {host!r}. "
                    f"Run tests through tools/run_tests.sh (throwaway database)."
                )
            if host == "db.example.invalid":
                continue
            if not isolated or host != ISOLATED_TEST_DB_HOST:
                raise IntegrationIsolationError(
                    f"Integration isolation: {key} host {host!r} is not the isolated test database "
                    f"({ISOLATED_TEST_DB_HOST!r} with {ENV_TEST_ISOLATED}=1). Run tools/run_tests.sh."
                )
        for name in names:
            if name in PRODUCTION_PLATFORM_DB_NAMES or name in FORBIDDEN_INTEGRATION_TENANT_DB_NAMES:
                raise IntegrationIsolationError(
                    f"Integration isolation: {key} database {name!r} is a real database; refusing."
                )
