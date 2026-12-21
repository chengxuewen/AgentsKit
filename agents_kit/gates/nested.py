"""Read-only nested project detection report gate."""

from __future__ import annotations

import os
from typing import List

from ..frontmatter import rel_path
from ..model import Finding
from .base import Gate, GateContext

SKIP_DIRS = {".git", ".agents", ".opencode", "node_modules", "dist", "build", "__pycache__", ".venv", "venv", "packs", "templates"}


def _is_nested_project(directory: str) -> bool:
    return (
        os.path.isfile(os.path.join(directory, ".agents", "targets.json"))
        or os.path.isfile(os.path.join(directory, ".opencode", "opencode.json"))
    )


class NestedGate(Gate):
    name = "nested"

    def validate(self, ctx: GateContext) -> List[Finding]:
        findings: List[Finding] = []
        root = os.path.abspath(ctx.repo)
        base_depth = root.rstrip(os.sep).count(os.sep)
        for dirpath, dirnames, filenames in os.walk(root):
            depth = dirpath.rstrip(os.sep).count(os.sep) - base_depth
            if depth >= 4:
                dirnames[:] = []
                continue
            dirnames[:] = sorted(
                d for d in dirnames
                if d not in SKIP_DIRS and not d.startswith(".") and not d.startswith("__")
            )
            prune = []
            for name in dirnames:
                child = os.path.join(dirpath, name)
                if _is_nested_project(child):
                    rel = rel_path(child, root)
                    findings.append(
                        Finding(
                            "NESTED_PROJECT_FOUND",
                            "warning",
                            rel,
                            "nested project with its own .agents/.opencode detected; ownership is independent (read-only report)",
                        )
                    )
                    prune.append(name)
            for name in prune:
                dirnames.remove(name)
        return findings
