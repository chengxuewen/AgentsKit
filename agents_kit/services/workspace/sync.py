"""Workspace root generated-layer sync."""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

from ...config import ConfigError
from ...desired import apply_desired_state, build_desired_state
from ...guard import is_canonical_agents_path
from ...i18n import Translator
from ...mcp.sanitize import sanitize_path, sanitize_text
from ...mcp.stamp import (
    build_sync_stamp,
    check_usage_report_template,
    materialize_usage_report,
    write_sync_stamp,
)
from ...layout import PathContext
from ...render_docs import (
    memory_entries_from_dir,
    skill_entries_from_files,
)
from ...workspace import aggregate_files, aggregate_mcp, validate_workspace

from ..sync import prepare_sync_mcp

from .common import _adapter_plan, _root_config


def workspace_sync(
    repo: str,
    tr: Translator,
    dry_run: bool = False,
    show_diff: bool = False,
    node_id: Optional[str] = None,
    prune: bool = False,
    force: bool = False,
) -> Dict[str, Any]:
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    model = validate_workspace(root_abs)
    if node_id and node_id != model.root_id:
        raise ConfigError(tr.t("err.workspace_sync_node", node=node_id))
    if model.has_errors():
        detail = "; ".join(sanitize_text(f.message) for f in model.findings if f.severity == "error")
        raise ConfigError(tr.t("err.workspace_invalid", detail=detail))
    aggregate = aggregate_files(model)
    aggregate_errors = [f for f in aggregate.findings if f.severity == "error"]
    if aggregate_errors:
        raise ConfigError(tr.t("err.workspace_invalid", detail="; ".join(sanitize_text(f.message) for f in aggregate_errors)))
    mcp_config, mcp_findings = aggregate_mcp(model)
    mcp_errors = [f for f in mcp_findings if f.severity == "error"]
    if mcp_errors:
        raise ConfigError(
            tr.t("err.workspace_invalid", detail="; ".join(sanitize_text(f.message) for f in mcp_errors))
        )
    if not mcp_config.found:
        raise ConfigError(tr.t("err.mcp_config_missing", path=sanitize_path(os.path.join(root_abs, ".agents", "mcp.json"))))
    root_member, root_config, _ = _root_config(model, tr, required=True)
    if root_config is None:
        raise ConfigError(tr.t("err.workspace_root_targets", repo=sanitize_path(root_abs)))
    mcp_ready = prepare_sync_mcp(root_abs, root_config, tr, mcp_config, force=force)
    mcp_config = mcp_ready["mcp_config"]
    resolved = mcp_ready["resolved"]
    opencode_rel = mcp_ready["opencode_rel"]
    mcp_format = mcp_ready["mcp_format"]
    planned_adapter, adapter_warnings = _adapter_plan(root_abs, root_config, aggregate.files, aggregate.modes)

    def _ensure_root_only(normalized: str) -> None:
        folded = normalized.casefold()
        if is_canonical_agents_path(normalized):
            raise ConfigError("workspace sync must not write canonical .agents/ source: %s" % normalized)
        for member in model.members:
            if member.path == ".":
                continue
            member_folded = member.path.casefold()
            prefix = member_folded.rstrip("/") + "/"
            if folded == member_folded or folded.startswith(prefix):
                raise ConfigError(
                    "workspace sync must not write into member %s (%s): %s"
                    % (member.id, member.path, normalized)
                )

    root_memory_dir = os.path.join(root_member.abs_path if root_member else root_abs, ".agents")
    root_memory_source = root_memory_dir
    skills = skill_entries_from_files(aggregate.files)
    memories = memory_entries_from_dir(os.path.join(root_memory_dir, "memorys"))
    enabled_count = sum(1 for entry in resolved if entry.get("enabled"))
    if enabled_count > 0:
        check_usage_report_template()
    state = build_desired_state(
        root_abs,
        tr,
        targets_cfg=root_config,
        mcp_config=mcp_config,
        resolved=resolved,
        opencode_rel=opencode_rel,
        mcp_format=mcp_format,
        memory_source_dir=root_memory_source,
        adapter_files=planned_adapter,
        adapter_warnings=adapter_warnings,
        skills=skills,
        memories=memories,
        ensure_path=_ensure_root_only,
    )
    root_forbidden_paths = list(root_config.forbidden_paths)

    def _write_stamp(txn):
        extra_sources = []
        workspace_manifest = os.path.join(root_abs, ".agents", "workspace.json")
        if os.path.isfile(workspace_manifest):
            extra_sources.append(workspace_manifest)
        for member in model.members:
            for rel in (".agents/mcp.json", ".agents/targets.json"):
                candidate = os.path.join(member.abs_path, *rel.split("/"))
                if os.path.isfile(candidate):
                    extra_sources.append(candidate)
        targets_file = os.path.join(root_abs, ".agents", "targets.json")
        pathctx = PathContext(
            repo_abs=root_abs,
            source_explicit=False,
            source_dir=os.path.join(root_abs, ".agents"),
            target_root=root_abs,
            targets_path=targets_file if os.path.isfile(targets_file) else None,
            primary_config_path=os.path.join(root_abs, ".agents", "mcp.json"),
            parent_config_path=None,
        )
        mcp_text = ""
        for item in state.plan.files:
            if item.path == ".mcp.json":
                mcp_text = item.content if isinstance(item.content, str) else item.content.decode("utf-8")
                break
        stamp = build_sync_stamp(
            pathctx,
            root_config,
            pathctx.targets_path,
            resolved,
            mcp_config.launcher,
            mcp_text,
            extra_sources=extra_sources,
        )
        write_sync_stamp(
            root_abs,
            stamp,
            forbidden_paths=root_forbidden_paths,
            transaction=txn,
        )

    def _write_report(txn):
        materialize_usage_report(
            root_abs,
            enabled_count,
            forbidden_paths=root_forbidden_paths,
            transaction=txn,
        )

    applied = apply_desired_state(
        root_abs,
        state,
        memory_spec=root_config.memory,
        forbidden_paths=root_forbidden_paths,
        dry_run=bool(dry_run),
        show_diff=bool(show_diff),
        prune=bool(prune),
        stamp_callback=None if dry_run else _write_stamp,
        report_callback=None if dry_run else _write_report,
    )
    warning_findings = [
        f.to_dict()
        for f in list(model.findings) + list(aggregate.findings) + list(mcp_findings)
        if f.severity == "warning"
    ]
    warning_findings.extend(f.to_dict() for f in state.adapter_warnings)
    warning_findings.extend(state.memory_warnings)
    warning_findings.extend(f.to_dict() for f in state.mcp_warnings)
    return {
        "repo": root_abs,
        "root": root_member.id if root_member else None,
        "members": [m.id for m in model.members],
        "dry_run": bool(dry_run),
        "written": applied["written"],
        "planned": [item.path for item in state.plan.files],
        "pruned": applied["pruned"],
        "cache_pruned": applied["cache_pruned"],
        "cache_would_prune": applied["cache_would_prune"],
        "stale": [f.to_dict() for f in state.stale_findings],
        "would_prune": applied["would_prune"],
        "diff": applied["diff"],
        "warnings": len(warning_findings),
        "warning_findings": warning_findings,
    }

