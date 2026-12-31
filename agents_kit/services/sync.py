"""Render Generated Layer (minimum MCP-complete sync)."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from ..adapters.render import expected_adapter_plan
from ..config import ConfigError, find_targets_path, load_targets_from_path
from ..desired import apply_desired_state, build_desired_state
from ..gitutil import GitError, worktree_project_roots
from ..guard import GuardError, is_canonical_agents_path
from ..i18n import Translator
from ..layout import resolve_path_context
from ..mcp import (
    apply_memory_config,
    load_catalog,
    load_effective_mcp,
    opencode_config_rel,
    opencode_mcp_format_policy,
    read_opencode_config,
    resolve_servers,
    unmanaged_mcp_entries,
)
from ..mcp.eligibility import annotate_eligibility
from ..mcp.sanitize import sanitize_path, sanitize_text
from ..mcp.stamp import (
    build_sync_stamp,
    check_usage_report_template,
    materialize_usage_report,
    write_sync_stamp,
)
from ..memory import derived_mcp_server_names
from ..model import PlannedFile
from ..render_docs import memory_entries_from_dir, skill_entries_from_source
from ..kit_templates import launcher_mode
from ..mcp import render_launchers


def _load_targets_for_sync(repo_abs: str, targets_path: Optional[str], tr: Translator):
    if targets_path:
        return load_targets_from_path(targets_path)
    path = find_targets_path(repo_abs)
    if path is None:
        raise ConfigError(tr.t("err.sync_uninitialized", repo=repo_abs))
    return load_targets_from_path(path)


def prepare_sync_mcp(
    target_root_abs: str,
    targets_cfg,
    tr: Translator,
    mcp_config,
    force: bool = False,
    planned_paths: Optional[set] = None,
) -> Dict[str, Any]:
    """Resolve MCP entries and guard unmanaged generated entries for sync."""
    catalog = load_catalog()
    mcp_config = apply_memory_config(mcp_config, targets_cfg.memory)
    resolved = resolve_servers(catalog, mcp_config, target_root_abs)
    resolved = annotate_eligibility(
        resolved, target_root_abs, mcp_config.launcher, planned_paths=planned_paths
    )
    invalid = [entry for entry in resolved if entry.get("error")]
    if invalid:
        details = "; ".join(sorted(set(sanitize_text(entry.get("error")) for entry in invalid)))
        raise ConfigError("invalid MCP selection: %s" % details)
    opencode_rel = opencode_config_rel(targets_cfg, target_root_abs)
    mcp_format = opencode_mcp_format_policy(targets_cfg)
    existing_opencode, _opencode_special = read_opencode_config(
        os.path.join(target_root_abs, *opencode_rel.split("/"))
    )
    if not force:
        managed_names = [str(entry.get("name") or "") for entry in resolved]
        if getattr(targets_cfg.memory, "configured", False):
            managed_names.append(str(getattr(targets_cfg.memory, "mcp_server", "memory") or "memory"))
            managed_names.extend(derived_mcp_server_names())
        unmanaged = unmanaged_mcp_entries(
            target_root_abs,
            opencode_rel,
            managed_names,
            existing_opencode=existing_opencode,
        )
        if unmanaged:
            details = "; ".join(
                "%s: %s" % (sanitize_path(path), sanitize_text(", ".join(names)))
                for path, names in sorted(unmanaged.items())
            )
            raise ConfigError(tr.t("err.mcp_unmanaged_entries", details=details))
    return {
        "mcp_config": mcp_config,
        "resolved": resolved,
        "opencode_rel": opencode_rel,
        "mcp_format": mcp_format,
    }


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
    launchers: bool = False,
) -> Dict[str, Any]:
    pathctx = resolve_path_context(repo, source=source, target_root=target_root, targets=targets)
    repo_abs = pathctx.repo_abs
    target_root_abs = pathctx.target_root
    if not os.path.isdir(target_root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=target_root_abs))
    targets_cfg, targets_file, legacy_targets = _load_targets_for_sync(repo_abs, pathctx.targets_path, tr)
    mcp_config = load_effective_mcp(pathctx)
    if not mcp_config.found:
        raise ConfigError(tr.t("err.mcp_config_missing", path=sanitize_path(pathctx.primary_config_path)))
    launcher_files = render_launchers(load_catalog()) if launchers else {}
    mcp_ready = prepare_sync_mcp(
        target_root_abs, targets_cfg, tr, mcp_config, force=force,
        planned_paths=set(launcher_files) if launchers else None,
    )
    mcp_config = mcp_ready["mcp_config"]
    resolved = mcp_ready["resolved"]
    opencode_rel = mcp_ready["opencode_rel"]
    mcp_format = mcp_ready["mcp_format"]
    def _ensure_target(normalized: str) -> None:
        if is_canonical_agents_path(normalized):
            raise GuardError("sync must not write canonical source: %s" % normalized)

    adapter_files, adapter_warnings = expected_adapter_plan(
        target_root_abs, targets_cfg, pathctx.source_dir
    )
    skills = skill_entries_from_source(pathctx.source_dir)
    memories = memory_entries_from_dir(os.path.join(pathctx.source_dir, "memorys"))
    enabled_count = sum(1 for entry in resolved if entry.get("enabled"))
    if enabled_count > 0:
        check_usage_report_template()
    state = build_desired_state(
        target_root_abs,
        tr,
        targets_cfg=targets_cfg,
        mcp_config=mcp_config,
        resolved=resolved,
        opencode_rel=opencode_rel,
        mcp_format=mcp_format,
        memory_source_dir=pathctx.source_dir,
        adapter_files=adapter_files,
        adapter_warnings=adapter_warnings,
        skills=skills,
        memories=memories,
        ensure_path=_ensure_target,
    )
    if launchers:
        for rel_path, content in launcher_files.items():
            normalized = rel_path.replace(os.sep, "/")
            _ensure_target(normalized)
            existing = os.path.join(target_root_abs, *normalized.split("/"))
            if os.path.lexists(existing):
                if os.path.islink(existing) or not os.path.isfile(existing):
                    raise ConfigError(
                        "cannot materialize launcher %s: existing target is not a regular file; "
                        "resolve the collision before sync --launchers" % normalized
                    )
                try:
                    with open(existing, encoding="utf-8", errors="replace") as handle:
                        head = handle.read(500)
                except OSError as exc:
                    raise ConfigError("cannot read existing launcher %s: %s" % (normalized, exc))
                if "Generated by agents-kit" not in head and head != content[: len(head)]:
                    raise ConfigError(
                        "cannot materialize launcher %s: existing non-kit file collision; "
                        "retire or move the existing file before sync --launchers" % normalized
                    )
            state.plan.files.append(
                PlannedFile(normalized, content, source="mcp", mode=launcher_mode(normalized))
            )
    forbidden_paths = list(targets_cfg.forbidden_paths)

    def _write_stamp(txn):
        mcp_text = ""
        for item in state.plan.files:
            if item.path == ".mcp.json":
                mcp_text = item.content if isinstance(item.content, str) else item.content.decode("utf-8")
                break
        stamp = build_sync_stamp(
            pathctx,
            targets_cfg,
            targets_file,
            resolved,
            mcp_config.launcher,
            mcp_text,
        )
        write_sync_stamp(
            target_root_abs,
            stamp,
            forbidden_paths=forbidden_paths,
            transaction=txn,
        )

    def _write_report(txn):
        materialize_usage_report(
            target_root_abs,
            enabled_count,
            forbidden_paths=forbidden_paths,
            transaction=txn,
        )

    applied = apply_desired_state(
        target_root_abs,
        state,
        memory_spec=targets_cfg.memory,
        forbidden_paths=forbidden_paths,
        dry_run=bool(dry_run),
        show_diff=bool(show_diff),
        prune=bool(prune),
        stamp_callback=None if dry_run else _write_stamp,
        report_callback=None if dry_run else _write_report,
    )
    return {
        "repo": repo_abs,
        "target_root": target_root_abs,
        "dry_run": bool(dry_run),
        "written": applied["written"],
        "pruned": applied["pruned"],
        "cache_pruned": applied["cache_pruned"],
        "cache_would_prune": applied["cache_would_prune"],
        "would_prune": applied["would_prune"],
        "stale": [f.to_dict() for f in state.stale_findings],
        "diff": applied["diff"],
        "legacy_targets": bool(legacy_targets),
        "targets_path": targets_file,
        "planned": [item.path for item in state.plan.files],
        "warnings": [f.to_dict() for f in state.adapter_warnings] + list(state.memory_warnings) + [f.to_dict() for f in state.mcp_warnings],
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
    launchers: bool = False,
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
            launchers=launchers,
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
            launchers=launchers,
        )
        result["worktree"] = root
        results.append(result)
    return {"repo": repo_abs, "worktrees": results, "dry_run": bool(dry_run)}
