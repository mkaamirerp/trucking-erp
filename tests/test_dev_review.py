"""TEMPORARY review page: Demo tenant admin only. Remove with app/routers/dev_review.py."""
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.routers.dev_review import _demo_admin, _file


def _request(slug):
    return SimpleNamespace(state=SimpleNamespace(tenant_slug=slug))


def test_demo_admin_is_allowed():
    _demo_admin(_request("demo"), SimpleNamespace(role="TENANT_ADMIN"))


@pytest.mark.parametrize("slug,role,status", [("demo", "TENANT_MEMBER", 403), ("demo", None, 403), ("other", "TENANT_ADMIN", 404)])
def test_everyone_else_is_refused(slug, role, status):
    with pytest.raises(HTTPException) as err:
        _demo_admin(_request(slug), SimpleNamespace(role=role))
    assert err.value.status_code == status


@pytest.mark.parametrize("name", ["..", "../_devlab/.code", "/etc/passwd"])
def test_only_files_in_the_review_folder(name):
    with pytest.raises(HTTPException):
        _file(name)
