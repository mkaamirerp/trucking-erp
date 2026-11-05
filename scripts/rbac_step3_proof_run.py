"""Run RBAC Step 3 real proof: disposable DBs, vite preview, Playwright (no API mocks)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
WEB = REPO / "apps" / "web"
PROOF_ENV = REPO / "docs" / "mockups" / "rbac_step3_proof" / "proof_env.json"


def _run(cmd: list[str], *, cwd: Path | None = None, env: dict | None = None) -> None:
    print("+", " ".join(cmd), file=sys.stderr)
    subprocess.run(cmd, cwd=cwd or REPO, env=env, check=True)


def main() -> int:
    os.environ.setdefault("TRUCKERP_DEV_PLAYGROUND", "1")
    os.environ.setdefault("TRUCKERP_REPO_ROOT", str(REPO))
    api_proxy = os.environ.get("API_PROXY_TARGET", "http://127.0.0.1:8000")

    with ExitStack() as stack:
        sys.path.insert(0, str(REPO))
        from tests.support.rbac_proof_bootstrap import bootstrap_proof_world, write_proof_env

        meta = bootstrap_proof_world(stack)
        write_proof_env(PROOF_ENV, meta)

        dev_env = os.environ.copy()
        dev_env["API_PROXY_TARGET"] = api_proxy
        dev_env.setdefault("VITE_PROXY_PRESERVE_HOST", "1")
        dev_env.setdefault("VITE_PROXY_CHANGE_ORIGIN", "0")
        dev_env.setdefault("VITE_DEV_PORT", "4173")
        preview = subprocess.Popen(
            [
                "npx",
                "vite",
                "--config",
                "vite.rbac-proof.config.ts",
                "--host",
                "0.0.0.0",
                "--port",
                "4173",
                "--strictPort",
            ],
            cwd=WEB,
            env=dev_env,
        )
        stack.callback(lambda: preview.kill())

        time.sleep(2)
        proof_env = os.environ.copy()
        proof_env["RBAC_PROOF_BASE_URL"] = os.environ.get(
            "RBAC_PROOF_BASE_URL", "http://rbacapi.truckerp.me:4173"
        )
        _run(
            [
                "npx",
                "playwright",
                "test",
                "rbac_step3_roles_proof.integration.spec.ts",
                "--config=rbac_step3_proof.playwright.config.ts",
                "--workers=1",
            ],
            cwd=REPO / "tests" / "e2e",
            env=proof_env,
        )
        print("Proof complete. Disposable DBs dropped.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
