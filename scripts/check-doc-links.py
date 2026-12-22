#!/usr/bin/env python3
"""Check relative Markdown links in this repository using stdlib only."""

from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "__pycache__", "dist", "build", ".venv", "venv", ".cache"}
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def main() -> int:
    bad = []
    checked = 0
    files = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name.endswith(".md"):
                files.append(os.path.join(dirpath, name))
    for path in files:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        text = re.sub(r"```.*?```", "", text, flags=re.S)
        for match in LINK_RE.finditer(text):
            raw = match.group(1).strip()
            if raw.startswith("<") and raw.endswith(">"):
                raw = raw[1:-1]
            target = raw.split("#", 1)[0].strip()
            if not target or target.startswith(("http://", "https://", "mailto:")):
                continue
            checked += 1
            dest = os.path.normpath(os.path.join(os.path.dirname(path), target))
            if not os.path.exists(dest):
                bad.append((os.path.relpath(path, ROOT), raw))
    print("checked_links=%d files=%d" % (checked, len(files)))
    if bad:
        for path, target in bad:
            sys.stderr.write("BROKEN %s -> %s\n" % (path, target))
        return 1
    print("RELATIVE_LINKS_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
