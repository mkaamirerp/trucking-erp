#!/usr/bin/env bash
# Install pre-commit hook pointing at staged_content_guard.py (local only, not required on EC2).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
HOOK="$ROOT/.git/hooks/pre-commit"
GUARD="$ROOT/scripts/git_safety/staged_content_guard.py"
cat > "$HOOK" <<EOF
#!/usr/bin/env bash
exec python "$GUARD"
EOF
chmod +x "$HOOK"
echo "Installed pre-commit hook -> staged_content_guard.py"
