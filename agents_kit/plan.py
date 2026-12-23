"""RenderPlan application helpers (write path guarded, skeleton)."""

from __future__ import annotations

import difflib
import os
from typing import Callable, List, Optional

from .guard import GuardError, check_link_target, check_write_target
from .model import RenderPlan
from .transaction import ApplyTransaction


def _read_text_or_empty(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError):
        return ""


def _read_bytes_or_none(path: str):
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError:
        return None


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
        if isinstance(item.content, bytes):
            old_bytes = _read_bytes_or_none(target)
            if old_bytes == item.content:
                continue
            chunks.append("--- a/%s\n+++ b/%s\n" % (item.path, item.path))
            try:
                new_text = item.content.decode("utf-8")
                old_text = old_bytes.decode("utf-8") if old_bytes is not None else ""
            except UnicodeDecodeError:
                if old_bytes is None:
                    chunks.append("+binary file (%d bytes)\n" % len(item.content))
                else:
                    chunks.append("Binary files a/%s and b/%s differ\n" % (item.path, item.path))
                continue
            chunks.extend(
                difflib.unified_diff(
                    old_text.splitlines(True),
                    new_text.splitlines(True),
                    fromfile="a/" + item.path,
                    tofile="b/" + item.path,
                )
            )
            continue
        old_bytes = _read_bytes_or_none(target)
        if old_bytes is not None and old_bytes == item.content.encode("utf-8"):
            continue
        old = _read_text_or_empty(target)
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
    transaction: Optional[ApplyTransaction] = None,
) -> List[str]:
    """Apply a RenderPlan after guard checks; returns written relative paths.

    All targets are guard-checked before the first write so a refused write
    never leaves a partially applied plan behind. Non-dry-run writes are
    transactional: originals are snapshotted and restored if an IO/guard
    failure interrupts the plan. Callers may pass a shared transaction to span
    writes plus follow-up deletes and commit/rollback the whole operation.
    """
    forbidden = list(forbidden_paths or [])
    targets = []
    for item in plan.files:
        if item.policy == "symlink":
            target = check_link_target(repo, item.path, forbidden)
        else:
            target = check_write_target(repo, item.path, forbidden)
        if os.path.isdir(target) and not os.path.islink(target):
            kind = "symlink" if item.policy == "symlink" else "file"
            raise GuardError("refusing to replace directory with %s: %s" % (kind, item.path))
        targets.append((item, target))
    own_transaction = transaction is None
    txn = None if dry_run else (transaction if transaction is not None else ApplyTransaction(repo))
    written: List[str] = []
    try:
        for item, target in targets:
            if item.policy == "symlink":
                if os.path.islink(target) and os.readlink(target) == item.content:
                    continue
                if dry_run:
                    written.append(item.path)
                    continue
                assert txn is not None
                txn.write_symlink(item.path, item.content)
                written.append(item.path)
                if emit:
                    emit("linked %s" % item.path)
                continue
            expected = item.content if isinstance(item.content, bytes) else item.content.encode("utf-8")
            if not os.path.islink(target) and _read_bytes_or_none(target) == expected:
                if item.mode is None:
                    continue
                try:
                    if (os.stat(target).st_mode & 0o777) == (item.mode & 0o777):
                        continue
                except OSError:
                    pass
            if dry_run:
                written.append(item.path)
                continue
            assert txn is not None
            txn.write_bytes(item.path, expected, mode=item.mode)
            written.append(item.path)
            if emit:
                emit("wrote %s" % item.path)
    except BaseException as exc:
        if own_transaction and txn is not None:
            errors = txn.rollback()
            if errors:
                raise OSError(
                    "apply failed: %s; rollback incomplete: %s" % (exc, "; ".join(errors))
                )
        raise
    if own_transaction and txn is not None:
        txn.commit()
    return written
