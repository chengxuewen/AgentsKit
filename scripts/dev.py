#!/usr/bin/env python3
"""Developer helper: run this checkout's CLI against a project or fixtures.

Examples:
  python3 scripts/dev.py --repo ../project check
  python3 scripts/dev.py --repo ../project sync --dry-run --diff
"""

from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    env = dict(os.environ)
    env["PYTHONPATH"] = ROOT + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    cmd = [sys.executable, "-m", "agents_kit"] + args
    return subprocess.call(cmd, env=env)


if __name__ == "__main__":
    sys.exit(main())
