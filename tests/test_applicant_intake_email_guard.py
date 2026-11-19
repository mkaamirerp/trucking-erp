"""Applicant intake email must be unique before approve (caught on save)."""

from __future__ import annotations

import ast
from pathlib import Path


def _applicant_intake_email_in_use_message() -> str:
    tree = ast.parse(Path("app/services/people_directory/approval.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "APPLICANT_INTAKE_EMAIL_IN_USE_MESSAGE":
                    return ast.literal_eval(node.value)
    raise AssertionError("APPLICANT_INTAKE_EMAIL_IN_USE_MESSAGE not found")


def test_applicant_email_in_use_message_copy() -> None:
    msg = _applicant_intake_email_in_use_message()
    lower = msg.lower()
    assert "already in use" in lower
    assert "applied" in lower
    assert "contact us" in lower
