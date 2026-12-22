#!/bin/sh
# Local verification helper: governance check, doc links and full unittest suite.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"
PYTHON=${AGENTS_KIT_PYTHON:-}
if [ -z "$PYTHON" ]; then
  if command -v python3 >/dev/null 2>&1; then
    PYTHON=python3
  elif command -v python >/dev/null 2>&1; then
    PYTHON=python
  else
    echo "agents-kit verify: no Python interpreter found (set AGENTS_KIT_PYTHON)" >&2
    exit 2
  fi
fi
if ! "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
  echo "agents-kit verify: Python 3.8+ is required (set AGENTS_KIT_PYTHON)" >&2
  exit 2
fi
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
"$PYTHON" -m agents_kit --repo "$ROOT" check --json
"$PYTHON" "$ROOT/scripts/check-doc-links.py"
"$PYTHON" -m unittest discover -s tests
