"""Resolved project path context and path containment helpers.

This module is a shared foundation layer: gates, adapters and services may
depend on it, but it must not import from services or higher layers.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class PathContext:
    repo_abs: str
    source_explicit: bool
    source_dir: str
    target_root: str
    targets_path: Optional[str]
    primary_config_path: str
    parent_config_path: Optional[str]


def resolve_path_context(
    repo: str,
    source: Optional[str] = None,
    target_root: Optional[str] = None,
    targets: Optional[str] = None,
) -> PathContext:
    """Resolve --repo plus P-mode overrides into absolute paths."""
    repo_abs = os.path.abspath(repo)

    def _resolve(value: str) -> str:
        if os.path.isabs(value):
            return os.path.abspath(value)
        return os.path.abspath(os.path.join(repo_abs, value))

    source_explicit = bool(source)
    source_dir = _resolve(source) if source else os.path.join(repo_abs, ".agents")
    target_root_abs = _resolve(target_root) if target_root else repo_abs
    targets_path = _resolve(targets) if targets else None
    if source_explicit:
        primary = os.path.join(source_dir, "mcp.json")
        parent = os.path.join(target_root_abs, ".agents", "mcp.json")
        if os.path.abspath(primary) == os.path.abspath(parent):
            parent = None
    else:
        primary = os.path.join(target_root_abs, ".agents", "mcp.json")
        parent = None
    return PathContext(
        repo_abs=repo_abs,
        source_explicit=source_explicit,
        source_dir=source_dir,
        target_root=target_root_abs,
        targets_path=targets_path,
        primary_config_path=primary,
        parent_config_path=parent,
    )


def path_within(path: str, root: str) -> bool:
    """True when ``path`` is inside (or equal to) ``root``."""
    try:
        return os.path.commonpath([os.path.abspath(path), os.path.abspath(root)]) == os.path.abspath(root)
    except ValueError:
        return False
