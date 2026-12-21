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
    rel = _norm_rel(rel_path)
    for item in forbidden or []:
        rule = _norm_rel(item)
        if not rule:
            continue
        if rel == rule or rel.startswith(rule.rstrip("/") + "/"):
            return True
    return False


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


def check_write_target(root: str, rel_path: str, forbidden: Iterable[str]) -> str:
    """Validate a planned write and return the absolute target path.

    Raises GuardError on absolute path, traversal, forbidden path or symlink.
    """
    if os.path.isabs(rel_path):
        raise GuardError("planned path must be relative: %s" % rel_path)
    rel = _norm_rel(rel_path)
    if not rel or rel == "." or ".." in rel.split("/"):
        raise GuardError("invalid planned path: %s" % rel_path)
    if is_forbidden(rel, forbidden):
        raise GuardError("path is forbidden by targets.forbidden_paths: %s" % rel)
    if has_symlink_component(root, rel):
        raise GuardError("refusing to write through symlink: %s" % rel)
    return os.path.join(root, rel)


def check_link_target(root: str, rel_path: str, forbidden: Iterable[str]) -> str:
    """Validate a planned symlink target (final component may be an existing symlink)."""
    if os.path.isabs(rel_path):
        raise GuardError("planned link path must be relative: %s" % rel_path)
    rel = _norm_rel(rel_path)
    if not rel or rel == "." or ".." in rel.split("/"):
        raise GuardError("invalid planned link path: %s" % rel_path)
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
