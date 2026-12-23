"""Render Generated Layer (minimum MCP-complete sync)."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from ..adapters.render import expected_adapter_plan, prune_stale_entries, stale_adapter_outputs, validate_stale_entries
from ..config import ConfigError, find_targets_path, load_targets_from_path
from ..gitutil import GitError, worktree_project_roots
from ..guard import GuardError
from ..i18n import Translator
from ..mcp import (
    OPENCODE_CONFIG_REL,
    apply_memory_config,
    expected_generated_files,
    load_catalog,
    load_effective_mcp,
    opencode_config_rel,
    opencode_mcp_format_policy,
    read_json_file,
    read_opencode_config,
    resolve_path_context,
    resolve_servers,
    unmanaged_mcp_entries,
)
from ..memory import MemoryAssetError, memory_generated_files, prune_memory_cache
from ..model import PlannedFile, RenderPlan
from ..plan import apply_plan, plan_diff
from ..render_docs import memory_entries_from_dir, render_root_docs, skill_entries_from_source


def _load_targets_for_sync(repo_abs: str, targets_path: Optional[str], tr: Translator):
    if targets_path:
        return load_targets_from_path(targets_path)
    path = find_targets_path(repo_abs)
    if path is None:
        raise ConfigError(tr.t("err.sync_uninitialized", repo=repo_abs))
    return load_targets_from_path(path)


def _run_sync_at(
    repo: str,
    tr: Translator,
    dry_run: bool = False,
    show_diff: bool = False,
    source: Optional[str] = None,
    target_root: Optional[str] = None,
    targets: Optional[str] = None,
    prune: bool = False,
    force: bool = False,
) -> Dict[str, Any]:
    pathctx = resolve_path_context(repo, source=source, target_root=target_root, targets=targets)
    repo_abs = pathctx["repo_abs"]
    target_root_abs = pathctx["target_root"]
    if not os.path.isdir(target_root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=target_root_abs))
    targets_cfg, targets_file, legacy_targets = _load_targets_for_sync(repo_abs, pathctx["targets_path"], tr)
    catalog = load_catalog()
    mcp_config = load_effective_mcp(pathctx)
    if not mcp_config.found:
        raise ConfigError(tr.t("err.mcp_config_missing", path=pathctx["primary_config_path"]))
    mcp_config = apply_memory_config(mcp_config, targets_cfg.memory)
    resolved = resolve_servers(catalog, mcp_config, target_root_abs)
    invalid = [entry for entry in resolved if entry.get("error")]
    if invalid:
        names = ", ".join("%s: %s" % (entry["name"], entry.get("error")) for entry in invalid)
        raise ConfigError("invalid MCP selection: %s" % names)
    opencode_rel = opencode_config_rel(targets_cfg, target_root_abs)
    mcp_format = opencode_mcp_format_policy(targets_cfg)
    existing_opencode, _opencode_special = read_opencode_config(
        os.path.join(target_root_abs, *opencode_rel.split("/"))
    )
    if not force:
        managed_names = [str(entry.get("name") or "") for entry in resolved]
        if getattr(targets_cfg.memory, "configured", False):
            managed_names.append(str(getattr(targets_cfg.memory, "mcp_server", "memory") or "memory"))
            managed_names.append("memory")
        unmanaged = unmanaged_mcp_entries(
            target_root_abs,
            opencode_rel,
            managed_names,
            existing_opencode=existing_opencode,
        )
        if unmanaged:
            details = "; ".join(
                "%s: %s" % (path, ", ".join(names))
                for path, names in sorted(unmanaged.items())
            )
            raise ConfigError(tr.t("err.mcp_unmanaged_entries", details=details))
    files = expected_generated_files(
        target_root_abs,
        mcp_config,
        resolved,
        opencode_rel=opencode_rel,
        mcp_format=mcp_format,
    )
    plan = RenderPlan()
    planned_paths = set()
    for rel_path, content in files.items():
        normalized = rel_path.replace(os.sep, "/")
        if normalized == ".agents" or normalized.startswith(".agents/"):
            raise GuardError("sync must not write canonical source: %s" % normalized)
        plan.files.append(PlannedFile(normalized, content, source="mcp"))
        planned_paths.add(normalized)
    memory_warnings: List[Any] = []
    try:
        memory_files = memory_generated_files(
            target_root_abs, pathctx["source_dir"], targets_cfg.memory, warnings=memory_warnings
        )
    except MemoryAssetError as exc:
        raise ConfigError(tr.t("err.memory_asset_missing", detail=str(exc)))
    for item in memory_files:
        normalized = item.path.replace(os.sep, "/")
        if normalized == ".agents" or normalized.startswith(".agents/"):
            raise GuardError("sync must not write canonical source: %s" % normalized)
        if normalized in planned_paths:
            raise ConfigError("memory generated file collides with generated output: %s" % normalized)
        plan.files.append(
            PlannedFile(
                normalized,
                item.content,
                policy=item.policy,
                source=item.source or "memory",
                mode=item.mode,
            )
        )
        planned_paths.add(normalized)
    adapter_files, adapter_warnings = expected_adapter_plan(
        target_root_abs, targets_cfg, pathctx["source_dir"]
    )
    stale_findings, stale_entries = stale_adapter_outputs(target_root_abs, targets_cfg, adapter_files)
    for item in adapter_files:
        normalized = item.path.replace(os.sep, "/")
        if normalized == ".agents" or normalized.startswith(".agents/"):
            raise GuardError("sync must not write canonical source: %s" % normalized)
        if normalized in planned_paths:
            raise ConfigError("adapter output path collides with MCP generated file: %s" % normalized)
        plan.files.append(
            PlannedFile(
                normalized,
                item.content,
                policy=item.policy,
                source=item.source or "adapter",
                mode=getattr(item, "mode", None),
            )
        )
        planned_paths.add(normalized)
    skills = skill_entries_from_source(pathctx["source_dir"])
    memories = memory_entries_from_dir(os.path.join(pathctx["source_dir"], "memorys"))
    docs = render_root_docs(target_root_abs, skills, memories, memory=targets_cfg.memory)
    for filename, (content, _) in docs.items():
        normalized = filename.replace(os.sep, "/")
        if normalized == ".agents" or normalized.startswith(".agents/"):
            raise GuardError("sync must not write canonical source: %s" % normalized)
        if normalized in planned_paths:
            raise ConfigError("root document collides with generated output: %s" % normalized)
        plan.files.append(PlannedFile(normalized, content, source="docs"))
        planned_paths.add(normalized)
    diff_text = plan_diff(target_root_abs, plan) if show_diff else ""
    forbidden_paths = list(targets_cfg.forbidden_paths)
    if prune and stale_entries:
        validate_stale_entries(target_root_abs, stale_entries, forbidden_paths)
    written = apply_plan(
        target_root_abs,
        plan,
        forbidden_paths=forbidden_paths,
        dry_run=dry_run,
    )
    pruned: List[str] = []
    if prune and not dry_run:
        pruned = prune_stale_entries(target_root_abs, stale_entries, forbidden_paths)
    cache_pruned = prune_memory_cache(
        target_root_abs, targets_cfg.memory, [item.path for item in plan.files], dry_run=bool(dry_run)
    )
    return {
        "repo": repo_abs,
        "target_root": target_root_abs,
        "dry_run": bool(dry_run),
        "written": written,
        "pruned": pruned,
        "cache_pruned": [] if dry_run else cache_pruned,
        "cache_would_prune": cache_pruned if dry_run else [],
        "would_prune": [rel for rel, _ in stale_entries] if prune and dry_run else [],
        "stale": [f.to_dict() for f in stale_findings],
        "diff": diff_text,
        "legacy_targets": bool(legacy_targets),
        "targets_path": targets_file,
        "planned": [item.path for item in plan.files],
        "warnings": [f.to_dict() for f in adapter_warnings] + list(memory_warnings),
    }


def run_sync(
    repo: str,
    tr: Translator,
    dry_run: bool = False,
    show_diff: bool = False,
    source: Optional[str] = None,
    target_root: Optional[str] = None,
    targets: Optional[str] = None,
    prune: bool = False,
    worktrees: bool = False,
    force: bool = False,
) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
    if not worktrees:
        return _run_sync_at(
            repo_abs,
            tr,
            dry_run=dry_run,
            show_diff=show_diff,
            source=source,
            target_root=target_root,
            targets=targets,
            prune=prune,
            force=force,
        )
    try:
        roots = worktree_project_roots(repo_abs)
    except GitError as exc:
        raise ConfigError(tr.t("err.worktrees_unavailable", detail=str(exc)))
    results: List[Dict[str, Any]] = []
    for root in roots:
        result = _run_sync_at(
            root,
            tr,
            dry_run=dry_run,
            show_diff=show_diff,
            source=source,
            target_root=target_root,
            targets=targets,
            prune=prune,
            force=force,
        )
        result["worktree"] = root
        results.append(result)
    return {"repo": repo_abs, "worktrees": results, "dry_run": bool(dry_run)}
