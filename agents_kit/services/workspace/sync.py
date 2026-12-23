"""Workspace root generated-layer sync."""

from __future__ import annotations

from __future__ import annotations

import json
import os
import re
import tempfile
from collections import OrderedDict
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from ...fsutil import sha256_bytes
from ... import __version__
from ...adapters.render import expected_adapter_plan, stale_adapter_outputs
from ...config import (
    ConfigError,
    find_targets_path,
    load_lock,
    load_targets_from_path,
)
from ...desired import apply_desired_state, build_desired_state
from ...gates.base import GateContext
from ...gates.drift import (
    adapter_output_findings,
    journal_findings,
    lock_findings,
    marker_findings,
    pack_declaration_findings,
)
from ...gates.mcp import mcp_output_findings, mcp_resolution_findings
from ...gates.memory import MemoryGate
from ...gates.rules import RulesGate
from ...gates.skills import SkillsGate
from ...guard import GuardError, check_write_target, is_forbidden
from ...i18n import Translator
from ...mcp import (
    OPENCODE_CONFIG_REL,
    apply_memory_config,
    dump_json,
    load_catalog,
    opencode_config_rel,
    opencode_mcp_format_policy,
    read_json_file,
    read_opencode_config,
    resolve_servers,
    unmanaged_mcp_entries,
)
from ...model import Finding, PlannedFile, ProjectConfig, RenderPlan
from ...plan import apply_plan, plan_diff
from ...render_docs import (
    memory_entries_from_dir,
    skill_entries_from_files,
)
from ...transaction import ApplyTransaction
from ...workspace import (
    MAX_DEPTH,
    MEMBER_ID_RE,
    SURFACES,
    WORKSPACE_LOCK_REL,
    WORKSPACE_REL,
    WORKSPACE_SCHEMA,
    aggregate_files,
    aggregate_mcp,
    load_manifest,
    member_memory_summary,
    member_resolved_files,
    member_resolved_summary,
    validate_workspace,
)
from ..upgrade import (
    ACTION_ORDER,
    build_upgrade_plan,
    build_upgrade_reject_plan,
    prepare_upgrade_apply,
    validate_upgrade_version,
)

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
        detail = "; ".join(f.message for f in model.findings if f.severity == "error")
        raise ConfigError(tr.t("err.workspace_invalid", detail=detail))
    aggregate = aggregate_files(model)
    aggregate_errors = [f for f in aggregate.findings if f.severity == "error"]
    if aggregate_errors:
        raise ConfigError(tr.t("err.workspace_invalid", detail="; ".join(f.message for f in aggregate_errors)))
    mcp_config, mcp_findings = aggregate_mcp(model)
    mcp_errors = [f for f in mcp_findings if f.severity == "error"]
    if mcp_errors:
        raise ConfigError(tr.t("err.workspace_invalid", detail="; ".join(f.message for f in mcp_errors)))
    if not mcp_config.found:
        raise ConfigError(tr.t("err.mcp_config_missing", path=os.path.join(root_abs, ".agents", "mcp.json")))
    root_member, root_config, _ = _root_config(model, tr, required=True)
    if root_config is None:
        raise ConfigError(tr.t("err.workspace_root_targets", repo=root_abs))
    catalog = load_catalog()
    mcp_config = apply_memory_config(mcp_config, root_config.memory)
    resolved = resolve_servers(catalog, mcp_config, root_abs)
    invalid = [entry for entry in resolved if entry.get("error")]
    if invalid:
        names = ", ".join("%s: %s" % (entry["name"], entry.get("error")) for entry in invalid)
        raise ConfigError("invalid MCP selection: %s" % names)
    opencode_rel = opencode_config_rel(root_config, root_abs)
    mcp_format = opencode_mcp_format_policy(root_config)
    existing_opencode, _opencode_special = read_opencode_config(
        os.path.join(root_abs, *opencode_rel.split("/"))
    )
    if not force:
        managed_names = [str(entry.get("name") or "") for entry in resolved]
        if getattr(root_config.memory, "configured", False):
            managed_names.append(str(getattr(root_config.memory, "mcp_server", "memory") or "memory"))
            managed_names.append("memory")
        unmanaged = unmanaged_mcp_entries(
            root_abs,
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
    planned_adapter, adapter_warnings = _adapter_plan(root_abs, root_config, aggregate.files, aggregate.modes)

    def _ensure_root_only(normalized: str) -> None:
        folded = normalized.casefold()
        if folded == ".agents" or folded.startswith(".agents/"):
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
    applied = apply_desired_state(
        root_abs,
        state,
        memory_spec=root_config.memory,
        forbidden_paths=root_forbidden_paths,
        dry_run=bool(dry_run),
        show_diff=bool(show_diff),
        prune=bool(prune),
    )
    warning_findings = [
        f.to_dict()
        for f in list(model.findings) + list(aggregate.findings) + list(mcp_findings)
        if f.severity == "warning"
    ]
    warning_findings.extend(f.to_dict() for f in state.adapter_warnings)
    warning_findings.extend(state.memory_warnings)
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

