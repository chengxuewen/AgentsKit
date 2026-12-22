#!/bin/sh
# One-click external ecosystem scan wrapper (stdlib Python core).
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PYTHON=${AGENTS_KIT_PYTHON:-}
if [ -z "$PYTHON" ]; then
  if command -v python3 >/dev/null 2>&1; then
    PYTHON=python3
  elif command -v python >/dev/null 2>&1; then
    PYTHON=python
  else
    echo "agents-kit ecosystem-scan: no Python interpreter found (set AGENTS_KIT_PYTHON)" >&2
    exit 2
  fi
fi
if ! "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
  echo "agents-kit ecosystem-scan: Python 3.8+ is required (set AGENTS_KIT_PYTHON)" >&2
  exit 2
fi
exec "$PYTHON" "$ROOT/scripts/ecosystem_scan.py" --project-root "$ROOT" "$@"
