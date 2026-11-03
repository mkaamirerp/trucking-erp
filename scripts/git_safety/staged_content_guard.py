#!/usr/bin/env python3
"""Pre-commit / manual staged-content guard. Exit 1 = block commit."""

from __future__ import annotations

import os
import sys
from pathlib import Path

_GIT_SAFETY = Path(__file__).resolve().parent
sys.path.insert(0, str(_GIT_SAFETY))

from lib import (
    classify_path,
    eprint,
    load_manifest,
    scan_staged_secrets,
    staged_files,
)


def main() -> int:
    manifest = load_manifest()
    paths = staged_files()
    if not paths:
        return 0

    never: list[str] = []
    protected: list[str] = []
    for p in paths:
        kind = classify_path(p, manifest)
        if kind == "NEVER":
            never.append(p)
        elif kind == "PROTECTED":
            protected.append(p)

    secret_hits = scan_staged_secrets(manifest)
    if secret_hits:
        eprint("BLOCK — staged content looks like secrets:")
        for s in secret_hits:
            eprint(f"  - {s}")
        return 1

    if never:
        eprint("BLOCK — NEVER COMMIT paths staged:")
        for p in never:
            eprint(f"  - {p}")
        eprint("Remove from index or add to .gitignore; rotate any exposed secrets.")
        return 1

    if protected:
        approved = os.environ.get("TRUCKERP_PROTECTED_APPROVED", "").strip()
        if approved not in ("1", "yes", "true"):
            eprint("BLOCK — PROTECTED paths require explicit approval before commit:")
            for p in protected:
                eprint(f"  - {p}")
            eprint(
                "Re-run with TRUCKERP_PROTECTED_APPROVED=1 after owner review, "
                "or unstage protected files."
            )
            return 1
        eprint("WARNING — PROTECTED paths committed with TRUCKERP_PROTECTED_APPROVED:")
        for p in protected:
            eprint(f"  - {p}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
