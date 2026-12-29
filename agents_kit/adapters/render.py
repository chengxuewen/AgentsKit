"""Collect host-adapter plans for sync and check, and detect stale outputs."""

from __future__ import annotations

import os
import shutil
from collections import OrderedDict
from typing import List, Optional, Tuple

from ..config import ConfigError
from ..guard import check_link_target, check_write_target
from ..model import Finding, PlannedFile, ProjectConfig
from . import get_adapter
from .base import AdapterContext
from .common import (
    DEFAULT_SURFACES,
    GENERATED_MARKER,
    HEADER_COMMENT,
    SUPPORTED_SURFACES,
    host_delivery,
    host_surface_target_rel,
    host_surfaces,
)


def expected_adapter_plan(
    target_root: str,
    config: ProjectConfig,
    source_dir: str,
) -> Tuple[List[PlannedFile], List[Finding]]:
    files: "OrderedDict[str, PlannedFile]" = OrderedDict()
    warnings: List[Finding] = []
    for host in config.enabled_hosts():
        if host.kind in ("project", "mcp"):
            continue
        adapter = get_adapter(host.kind)
        if adapter is None:
            if host.kind in DEFAULT_SURFACES:
                continue
            warnings.append(
                Finding(
                    "ADAPTER_UNKNOWN_HOST",
                    "warning",
                    ".agents/targets.json",
                    "enabled host %s has unknown kind %r; skipped" % (host.label, host.kind),
                )
            )
            continue
        ctx = AdapterContext(
            repo=target_root,
            config=config,
            target=host,
            source_dir=source_dir,
            stage="worktree",
            extra={"warnings": warnings},
        )
        try:
            planned = adapter.plan(ctx)
        except ConfigError as exc:
            raise ConfigError("host %s adapter: %s" % (host.label, exc))
        for item in planned:
            existing = files.get(item.path)
            if existing is not None and (existing.content != item.content or existing.policy != item.policy):
                raise ConfigError("adapter output path collision: %s" % item.path)
            files[item.path] = item
    return sorted(files.values(), key=lambda item: item.path), warnings


def _has_generated_header(path: str) -> bool:
    try:
        with open(path, "rb") as handle:
            data = handle.read(4096)
    except OSError:
        return False
    return HEADER_COMMENT.encode("utf-8") in data


def _is_kit_managed_link(full: str) -> bool:
    if not os.path.islink(full):
        return False
    try:
        raw = os.readlink(full)
    except OSError:
        return False
    target = raw if os.path.isabs(raw) else os.path.normpath(os.path.join(os.path.dirname(full), raw))
    parts = target.replace("\\", "/").split("/")
    return ".agents" in parts


def _walk_regular_files(root: str, base_rel: str) -> List[Tuple[str, bool]]:
    """Return (rel_path, is_symlink) under root; never follow directory symlinks."""
    found: List[Tuple[str, bool]] = []
    for dirpath, dirnames, filenames in os.walk(root):
        for dirname in list(dirnames):
            full_dir = os.path.join(dirpath, dirname)
            if os.path.islink(full_dir):
                rel = os.path.relpath(full_dir, root).replace(os.sep, "/")
                found.append((base_rel + "/" + rel, True))
        dirnames[:] = sorted(d for d in dirnames if not os.path.islink(os.path.join(dirpath, d)))
        for filename in sorted(filenames):
            full = os.path.join(dirpath, filename)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            found.append((base_rel + "/" + rel, os.path.islink(full)))
    return found


def stale_adapter_outputs(
    target_root: str,
    config: ProjectConfig,
    expected: List[PlannedFile],
) -> Tuple[List[Finding], List[Tuple[str, str]]]:
    """Find generated adapter outputs that no longer correspond to a source item.

    Returns (findings, stale_entries) where each stale entry is (rel_path, kind)
    with kind in {"file", "dir", "symlink"}. Detection is deliberately conservative:
    regular files need the generated header, copied skill dirs need the kit marker
    file, symlinks in managed skill/rules target dirs are treated as generated.
    """
    expected_paths = {item.path.replace(os.sep, "/") for item in expected}
    findings: List[Finding] = []
    stale: List[Tuple[str, str]] = []
    seen = set()

    def _add(rel: str, kind: str) -> None:
        if rel in seen or rel in expected_paths:
            return
        seen.add(rel)
        stale.append((rel, kind))
        findings.append(
            Finding(
                "ADAPTER_STALE",
                "error",
                rel,
                "stale generated host output remains after source removal; run agents-kit sync --prune",
            )
        )

    for host in config.enabled_hosts():
        if host.kind in ("project", "mcp") or host.kind not in DEFAULT_SURFACES:
            continue
        surfaces = host_surfaces(host)
        for surface in ("rules", "skills", "agents"):
            if surface not in surfaces or surface not in SUPPORTED_SURFACES.get(host.kind, set()):
                continue
            delivery = host_delivery(host, surface)
            if delivery == "native":
                continue
            target_rel = host_surface_target_rel(host, target_root, surface)
            if not target_rel:
                continue
            target_abs = os.path.join(target_root, *target_rel.split("/"))
            if not os.path.isdir(target_abs) or os.path.islink(target_abs):
                continue
            if surface == "skills":
                expected_names = set()
                for path in expected_paths:
                    if path.startswith(target_rel + "/"):
                        expected_names.add(path[len(target_rel) + 1:].split("/", 1)[0])
                try:
                    target_entries = sorted(os.listdir(target_abs))
                except OSError:
                    continue
                for entry in target_entries:
                    if entry.startswith(".") and entry != GENERATED_MARKER:
                        continue
                    full = os.path.join(target_abs, entry)
                    rel = target_rel + "/" + entry
                    if os.path.islink(full):
                        if rel not in expected_paths and entry not in expected_names and _is_kit_managed_link(full):
                            _add(rel, "symlink")
                        continue
                    if os.path.isdir(full):
                        marker = os.path.join(full, GENERATED_MARKER)
                        if os.path.isfile(marker) and not os.path.islink(marker):
                            if entry not in expected_names:
                                _add(rel, "dir")
                            else:
                                for file_rel, is_link in _walk_regular_files(full, rel):
                                    if file_rel in expected_paths:
                                        continue
                                    if is_link:
                                        _add(file_rel, "symlink")
                                    else:
                                        _add(file_rel, "file")
                continue
            for file_rel, is_link in _walk_regular_files(target_abs, target_rel):
                if file_rel in expected_paths:
                    continue
                full = os.path.join(target_root, *file_rel.split("/"))
                if is_link:
                    if _is_kit_managed_link(full):
                        _add(file_rel, "symlink")
                elif _has_generated_header(full):
                    _add(file_rel, "file")
    return findings, sorted(stale)


def _validate_tree_entry(root: str, rel: str, full: str, forbidden: List[str]) -> None:
    if os.path.islink(full):
        check_link_target(root, rel, forbidden)
        return
    check_write_target(root, rel, forbidden)
    if not os.path.isdir(full):
        return
    try:
        entries = sorted(os.scandir(full), key=lambda item: item.name)
    except OSError:
        return
    for entry in entries:
        _validate_tree_entry(root, rel + "/" + entry.name, entry.path, forbidden)


def validate_stale_entries(
    target_root: str,
    stale: List[Tuple[str, str]],
    forbidden_paths: Optional[List[str]] = None,
) -> None:
    """Preflight prune deletion targets through the same write/link guards."""
    forbidden = list(forbidden_paths or [])
    for rel, kind in stale:
        if kind == "symlink":
            check_link_target(target_root, rel, forbidden)
        else:
            target = check_write_target(target_root, rel, forbidden)
            if kind == "dir" and os.path.isdir(target) and not os.path.islink(target):
                _validate_tree_entry(target_root, rel, target, forbidden)


def prune_stale_entries(
    target_root: str,
    stale: List[Tuple[str, str]],
    forbidden_paths: Optional[List[str]] = None,
    transaction: Optional[object] = None,
) -> List[str]:
    validate_stale_entries(target_root, stale, forbidden_paths)
    pruned: List[str] = []
    root_abs = os.path.abspath(target_root)
    for rel, kind in stale:
        full = os.path.abspath(os.path.join(root_abs, *rel.split("/")))
        if full != root_abs and not full.startswith(root_abs + os.sep):
            continue
        if kind == "symlink":
            if os.path.islink(full):
                if transaction is not None:
                    transaction.delete(rel)
                else:
                    os.unlink(full)
                pruned.append(rel)
        elif kind == "dir":
            if os.path.isdir(full) and not os.path.islink(full):
                if transaction is not None:
                    transaction.delete_tree(rel)
                else:
                    shutil.rmtree(full)
                pruned.append(rel)
        else:
            if os.path.isfile(full) or os.path.islink(full):
                if transaction is not None:
                    transaction.delete(rel)
                else:
                    os.unlink(full)
                pruned.append(rel)
    return sorted(pruned)
