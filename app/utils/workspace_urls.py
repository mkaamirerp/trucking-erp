"""Workspace URLs for login redirects and signup (BASE_DOMAIN + optional PUBLIC_APP_PORT)."""

from __future__ import annotations

from starlette.requests import Request

from app.core.config import settings


def _base_domain(request: Request) -> str:
    return (settings.base_domain or request.url.hostname or "localhost").strip()


def _scheme(request: Request) -> str:
    return request.url.scheme or "https"


def _tenant_host(slug: str, base_domain: str) -> str:
    host = f"{slug}.{base_domain}"
    port = (settings.public_app_port or "").strip()
    if port:
        return f"{host}:{port}"
    return host


def build_workspace_url(request: Request, slug: str, path_suffix: str = "/dashboard") -> str:
    """
    Build https://{slug}.{base_domain}{path} or http://{slug}.localhost:5173{path} when configured.
    EC2: BASE_DOMAIN=truckerp.me, PUBLIC_APP_PORT unset → unchanged from historical behavior.
    """
    base_domain = _base_domain(request)
    scheme = _scheme(request)
    suffix = path_suffix if path_suffix.startswith("/") else f"/{path_suffix}"
    return f"{scheme}://{_tenant_host(slug, base_domain)}{suffix}"
