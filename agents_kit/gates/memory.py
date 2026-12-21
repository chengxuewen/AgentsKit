"""Memory template presence/emptiness gate (no storage engine)."""

from __future__ import annotations

import os
from typing import List

from ..frontmatter import rel_path
from ..mcp import resolve_path_context
from ..model import Finding
from .base import Gate, GateContext

REQUIRED_MEMORY_FILES = ("status.md", "conventions.md", "decisions.md", "pitfalls.md", "backlog.md")


class MemoryGate(Gate):
    name = "memory"

    def validate(self, ctx: GateContext) -> List[Finding]:
        options = ctx.options or {}
        pathctx = resolve_path_context(
            ctx.repo,
            source=options.get("source"),
            target_root=options.get("target_root"),
            targets=options.get("targets"),
        )
        source_dir = pathctx["source_dir"]
        target_root = pathctx["target_root"]
        memory_dir = os.path.join(source_dir, "memorys")
        findings: List[Finding] = []
        if not os.path.isdir(memory_dir):
            return findings
        for name in REQUIRED_MEMORY_FILES:
            path = os.path.join(memory_dir, name)
            display = rel_path(path, target_root)
            if not os.path.isfile(path):
                findings.append(Finding("MEMORY_FILE_MISSING", "error", display, "required memory file is missing"))
                continue
            try:
                with open(path, encoding="utf-8") as handle:
                    content = handle.read()
            except (OSError, UnicodeDecodeError):
                findings.append(Finding("MEMORY_FILE_UNREADABLE", "error", display, "cannot read memory file"))
                continue
            if not content.strip():
                findings.append(Finding("MEMORY_FILE_EMPTY", "error", display, "memory file is empty"))
        return findings
