#!/usr/bin/env python3
"""Scan external skill/agent repositories and produce an adoption report.

Thin executable entrypoint; implementation lives in scripts/ecosystem_scanner/
(stdlib only). It never executes fetched repository code. Network access happens
only when a git URL source is cloned/fetched; use --offline for cached/local-only
scans.

Usage:
  python3 scripts/ecosystem_scan.py
  python3 scripts/ecosystem_scan.py --source ../some-skills-repo --offline
  python3 scripts/ecosystem_scan.py --source https://github.com/org/repo --strict
  python3 scripts/ecosystem_scan.py --config .agents/ecosystem-sources.json
"""

from __future__ import annotations

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
for path in (REPO_ROOT, SCRIPT_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from ecosystem_scanner.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
