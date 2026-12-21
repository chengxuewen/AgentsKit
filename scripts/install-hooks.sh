#!/bin/sh
# Enable repository-managed Git hooks for this checkout.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"
git config core.hooksPath .githooks
for hook in .githooks/commit-msg .githooks/pre-commit; do
  if [ -f "$hook" ]; then
    chmod +x "$hook" 2>/dev/null || true
  fi
done
chmod +x scripts/commit-lint.py scripts/check-doc-links.py 2>/dev/null || true
echo "installed git hooks: core.hooksPath=.githooks"
