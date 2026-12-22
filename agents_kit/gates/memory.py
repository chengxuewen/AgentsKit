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
        memory = getattr(ctx.config, "memory", None) if ctx.config is not None else None
        memory_active = bool(
            memory is not None
            and getattr(memory, "configured", False)
            and getattr(memory, "backend", "none") not in ("none", "", None)
        )
        if not os.path.isdir(memory_dir):
            if memory_active:
                findings.append(
                    Finding(
                        "MEMORY_DIR_MISSING",
                        "error",
                        rel_path(memory_dir, target_root),
                        "configured memory backend requires canonical memory templates; run agents-kit packs install "
                        "memorys/status memorys/conventions memorys/decisions memorys/pitfalls memorys/backlog",
                    )
                )
            return findings
        if os.path.islink(memory_dir):
            findings.append(
                Finding("MEMORY_DIR_SYMLINK", "error", rel_path(memory_dir, target_root), "memory directory must not be a symlink")
            )
            return findings
        for name in REQUIRED_MEMORY_FILES:
            path = os.path.join(memory_dir, name)
            display = rel_path(path, target_root)
            if os.path.islink(path):
                findings.append(
                    Finding("MEMORY_FILE_SYMLINK", "error", display, "memory file must not be a symlink")
                )
                continue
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
