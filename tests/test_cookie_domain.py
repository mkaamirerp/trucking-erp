from __future__ import annotations

from unittest.mock import patch

from app.core.config import Settings
from app.utils.cookie_domain import effective_cookie_domain


def test_effective_cookie_domain_ec2():
    cfg = Settings(
        database_url="postgresql://u:p@db.example.com:5432/app",
        jwt_secret="x" * 32,
        cookie_domain=".truckerp.me",
        base_domain="truckerp.me",
    )
    with patch("app.utils.cookie_domain.settings", cfg):
        assert effective_cookie_domain() == ".truckerp.me"


def test_effective_cookie_domain_unset_is_host_only():
    cfg = Settings(
        database_url="postgresql://u:p@db.example.com:5432/app",
        jwt_secret="x" * 32,
        cookie_domain=None,
        base_domain="localhost",
    )
    with patch("app.utils.cookie_domain.settings", cfg):
        assert effective_cookie_domain() is None
