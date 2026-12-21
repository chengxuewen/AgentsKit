"""RenderPlan application helpers (write path guarded, skeleton)."""

from __future__ import annotations

import difflib
import os
from typing import Callable, List, Optional

from .guard import check_write_target
from .model import PlannedFile, RenderPlan


def plan_diff(repo: str, plan: RenderPlan) -> str:
    """Unified diff for planned files against current files on disk (read-only)."""
    chunks: List[str] = []
    for item in plan.files:
        target = os.path.join(repo, item.path)
        try:
            with open(target, encoding="utf-8") as handle:
                old = handle.read()
        except OSError:
            old = ""
        if old == item.content:
            continue
        diff = difflib.unified_diff(
            old.splitlines(True),
            item.content.splitlines(True),
            fromfile="a/" + item.path,
            tofile="b/" + item.path,
        )
        chunks.extend(diff)
    return "".join(chunks)


def apply_plan(
    repo: str,
    plan: RenderPlan,
    forbidden_paths: Optional[List[str]] = None,
    dry_run: bool = False,
    emit: Optional[Callable[[str], None]] = None,
) -> List[str]:
    """Apply a RenderPlan after guard checks; returns written relative paths.

    All targets are guard-checked before the first write so a refused write
    never leaves a partially applied plan behind.
    """
    forbidden = list(forbidden_paths or [])
    targets = []
    for item in plan.files:
        target = check_write_target(repo, item.path, forbidden)
        targets.append((item, target))
    written: List[str] = []
    for item, target in targets:
        written.append(item.path)
        if dry_run:
            continue
        parent = os.path.dirname(target)
        if parent:
            os.makedirs(parent, exist_ok=True)
        tmp = target + ".agents-kit.tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(item.content)
        os.replace(tmp, target)
        if emit:
            emit("wrote %s" % item.path)
    return written
