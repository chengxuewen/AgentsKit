#!/usr/bin/env python3
"""Extract release notes for a version from CHANGELOG.md (stdlib only)."""

from __future__ import annotations

import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def extract_section(text: str, version: str) -> str:
    pattern = re.compile(r"^## \[%s\](?: - [^\r\n]+)?\r?\n" % re.escape(version), re.M)
    match = pattern.search(text)
    if match is None:
        raise ValueError("CHANGELOG has no section for version %s" % version)
    rest = text[match.end():]
    next_heading = re.search(r"^## \[", rest, re.M)
    end = match.end() + next_heading.start() if next_heading else len(text)
    section = text[match.start():end].strip() + "\n"
    if not section.strip() or section.strip() == match.group(0).strip():
        raise ValueError("CHANGELOG section for version %s is empty" % version)
    return section


def _default_version() -> str:
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    import agents_kit

    return str(agents_kit.__version__)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Extract CHANGELOG release notes for one version.")
    parser.add_argument("--version", default=None, help="version heading, e.g. 0.1.0 (default: package version)")
    parser.add_argument("--file", default=os.path.join(ROOT, "CHANGELOG.md"), help="CHANGELOG path")
    parser.add_argument("--output", default=None, help="write notes to this file instead of stdout")
    args = parser.parse_args(argv)
    version = args.version or _default_version()
    try:
        with open(args.file, encoding="utf-8") as handle:
            text = handle.read()
        section = extract_section(text, version)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        sys.stderr.write("release-notes: %s\n" % exc)
        return 2
    if args.output:
        parent = os.path.dirname(os.path.abspath(args.output))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(args.output, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(section)
    else:
        sys.stdout.write(section)
    return 0


if __name__ == "__main__":
    sys.exit(main())
