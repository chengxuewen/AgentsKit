"""Filesystem write guards for canonical tree, symlinks and forbidden paths."""

from __future__ import annotations

import os
from typing import Iterable


class GuardError(RuntimeError):
    """A write violates the AgentsKit protocol guard."""


def _norm_rel(path: str) -> str:
    rel = path.replace(os.sep, "/")
    while rel.startswith("./"):
        rel = rel[2:]
    return rel


def is_forbidden(rel_path: str, forbidden: Iterable[str]) -> bool:
    rel = _norm_rel(rel_path).casefold()
    for item in forbidden or []:
        rule = _norm_rel(item).casefold()
        if not rule:
            continue
        if rel == rule or rel.startswith(rule.rstrip("/") + "/"):
            return True
    return False


def is_canonical_agents_path(rel_path: str) -> bool:
    rel = _norm_rel(rel_path).casefold()
    return rel == ".agents" or rel.startswith(".agents/")


def has_symlink_component(root: str, rel_path: str) -> bool:
    """True if target path or any existing parent under root is a symlink."""
    rel = _norm_rel(rel_path)
    parts = [p for p in rel.split("/") if p]
    current = root
    for idx, part in enumerate(parts):
        current = os.path.join(current, part)
        if os.path.islink(current):
            return True
        if idx < len(parts) - 1 and os.path.exists(current) and not os.path.isdir(current):
            return True
    return False


def _validate_relative(root: str, rel_path: str, label: str) -> str:
    if os.path.isabs(rel_path):
        raise GuardError("%s must be relative: %s" % (label, rel_path))
    rel = _norm_rel(rel_path)
    parts = rel.split("/") if rel else []
    if (
        not rel
        or rel == "."
        or ".." in parts
        or any(part in ("", ".") for part in parts)
        or ":" in parts[0]
    ):
        raise GuardError("invalid %s: %s" % (label, rel_path))
    root_abs = os.path.abspath(root)
    target_abs = os.path.abspath(os.path.join(root_abs, *parts))
    try:
        contained = os.path.commonpath([root_abs, target_abs]) == root_abs
    except ValueError:
        contained = False
    if not contained:
        raise GuardError("%s escapes root: %s" % (label, rel_path))
    return rel


def check_write_target(root: str, rel_path: str, forbidden: Iterable[str]) -> str:
    """Validate a planned write and return the absolute target path.

    Raises GuardError on absolute path, traversal, forbidden path or symlink.
    """
    rel = _validate_relative(root, rel_path, "planned path")
    if is_forbidden(rel, forbidden):
        raise GuardError("path is forbidden by targets.forbidden_paths: %s" % rel)
    if has_symlink_component(root, rel):
        raise GuardError("refusing to write through symlink: %s" % rel)
    return os.path.join(root, rel)


def check_link_target(root: str, rel_path: str, forbidden: Iterable[str]) -> str:
    """Validate a planned symlink target (final component may be an existing symlink)."""
    rel = _validate_relative(root, rel_path, "planned link path")
    if is_forbidden(rel, forbidden):
        raise GuardError("path is forbidden by targets.forbidden_paths: %s" % rel)
    parts = [p for p in rel.split("/") if p]
    current = root
    for idx, part in enumerate(parts[:-1]):
        current = os.path.join(current, part)
        if os.path.islink(current):
            raise GuardError("refusing to create link through symlink: %s" % rel)
        if os.path.exists(current) and not os.path.isdir(current):
            raise GuardError("refusing to create link under file: %s" % rel)
    return os.path.join(root, rel)
