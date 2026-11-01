"""Hard isolation rules for DB-mutating integration tests.

Production runtime does not import these checks into normal request paths except
when TEST_BYPASS_AUTH is active (already restricted to safe ENVIRONMENT).

Do not weaken these rules to “skip” on misconfiguration — fail loudly.
"""

from __future__ import annotations

import os
from urllib.parse import parse_qs, urlparse

# Live shared demo workspace — never a mutation target for integration tests.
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
    ("172.24.0.2", "platform_phase4c"),
    ("172.24.0.2", "postgres"),
    ("truckerp-phase4c-postgres", "platform_phase4c"),
    ("truckerp-phase4c-postgres", "postgres"),
})

# Legacy explicit env only (no pytest default). Pytest on the dev playground host
# requires TRUCKERP_DEV_PLAYGROUND=1 and tenant_demo — see pytest session gate.
DEFAULT_INTEGRATION_TENANT_SLUG = "pytest"
DEFAULT_INTEGRATION_TENANT_DB_NAME = "tenant_pytest"

# Ephemeral DBs for isolated checks (CREATE/DROP inside temporary_check_database only).
TMP_CHECK_DB_PREFIX = "tmp_check_"

ENV_INTEGRATION_SLUG = "TRUCKERP_INTEGRATION_TENANT_SLUG"
ENV_INTEGRATION_DB = "TRUCKERP_INTEGRATION_TENANT_DB"
ENV_ALLOWED_DB_NAMES = "TRUCKERP_INTEGRATION_ALLOWED_DB_NAMES"
ENV_DEV_PLAYGROUND = "TRUCKERP_DEV_PLAYGROUND"

PLAYGROUND_DEFAULT_SLUG = "demo"
PLAYGROUND_DEFAULT_DB = "tenant_demo"


def dev_playground_enabled() -> bool:
    """Owner dev host: mutate demo tenant/DB and use main platform DB in pytest."""
    return (os.environ.get(ENV_DEV_PLAYGROUND) or "").strip().lower() in {
        "1",
        "true",
        "yes",
    }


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
    if dev_playground_enabled():
        return PLAYGROUND_DEFAULT_SLUG
    if os.environ.get(ENV_INTEGRATION_SLUG):
        return os.environ.get(ENV_INTEGRATION_SLUG, "").strip().lower()
    return ""


def integration_tenant_db_name() -> str:
    if dev_playground_enabled():
        return PLAYGROUND_DEFAULT_DB
    if os.environ.get(ENV_INTEGRATION_DB):
        return os.environ.get(ENV_INTEGRATION_DB, "").strip().lower()
    return ""


def allowed_integration_db_names() -> frozenset[str]:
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

    When ``TRUCKERP_DEV_PLAYGROUND=1``, the shared playground platform DB
    ``trucking_erp`` on ``truckerp-postgres`` is allowed for pytest.
    """
    if dev_playground_enabled():
        if not url or not str(url).strip():
            return
        hosts, names = _test_platform_connection_identity(str(url).strip())
        for host in hosts:
            for name in names:
                if host in PRODUCTION_PLATFORM_HOSTS and name in PRODUCTION_PLATFORM_DB_NAMES:
                    return
                if host in PRODUCTION_PLATFORM_HOSTS and name == "postgres":
                    return
        # Fall through to strict checks if URL is not the known playground platform.

    if not url or not str(url).strip():
        raise IntegrationIsolationError(
            f"Integration isolation: platform database URL missing ({context})."
        )
    raw = str(url).strip()
    hosts, names = _test_platform_connection_identity(raw)
    if not hosts or not names:
        raise IntegrationIsolationError(
            f"Integration isolation: refusing production platform connection "
            f"({context}). The URL has no allowlisted host and database. "
            f"Use the isolated platform database platform_phase4c."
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
            f"Set {ENV_DEV_PLAYGROUND}=1 and TENANT_DATABASE_URL to "
            f"{PLAYGROUND_DEFAULT_DB!r}, or set {ENV_INTEGRATION_DB} explicitly."
        )
    if name in FORBIDDEN_INTEGRATION_TENANT_DB_NAMES and not dev_playground_enabled():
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
    if s in FORBIDDEN_INTEGRATION_TENANT_SLUGS and not dev_playground_enabled():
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
    if (h == "demo.truckerp.me" or h.startswith("demo.")) and not dev_playground_enabled():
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
