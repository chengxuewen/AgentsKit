"""RenderPlan application helpers (write path guarded, skeleton)."""

from __future__ import annotations

import difflib
import os
import tempfile
from typing import Callable, List, Optional

from .guard import GuardError, check_link_target, check_write_target
from .model import PlannedFile, RenderPlan


def _read_text_or_empty(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return ""


def plan_diff(repo: str, plan: RenderPlan) -> str:
    """Unified diff for planned files against current files on disk (read-only)."""
    chunks: List[str] = []
    for item in plan.files:
        target = os.path.join(repo, item.path)
        if item.policy == "symlink":
            current = os.readlink(target) if os.path.islink(target) else None
            if current == item.content:
                continue
            chunks.append("--- a/%s\n+++ b/%s\n" % (item.path, item.path))
            chunks.append("-%s\n" % ("symlink -> " + current if current is not None else "missing"))
            chunks.append("+symlink -> %s\n" % item.content)
            continue
        old = _read_text_or_empty(target)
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
        if item.policy == "symlink":
            target = check_link_target(repo, item.path, forbidden)
        else:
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
        if item.policy == "symlink":
            if os.path.islink(target) and os.readlink(target) == item.content:
                continue
            if os.path.isdir(target) and not os.path.islink(target):
                raise GuardError("refusing to replace directory with symlink: %s" % item.path)
            if os.path.lexists(target):
                os.unlink(target)
            try:
                os.symlink(item.content, target)
            except (OSError, NotImplementedError) as exc:
                raise GuardError("cannot create symlink %s: %s" % (item.path, exc))
            if emit:
                emit("linked %s" % item.path)
            continue
        fd, tmp = tempfile.mkstemp(prefix=".agents-kit-", suffix=".tmp", dir=parent or ".")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(item.content)
            mode = 0o644
            if os.path.exists(target):
                try:
                    mode = os.stat(target).st_mode & 0o777
                except OSError:
                    pass
            os.chmod(tmp, mode)
            os.replace(tmp, target)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        if emit:
            emit("wrote %s" % item.path)
    return written
