"""Workspace read-only list/validate/check operations."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from ...adapters.render import stale_adapter_outputs
from ...config import ConfigError, load_targets_from_path
from ...gates.base import GateContext
from ...gates.drift import (
    adapter_output_findings,
    journal_findings,
    lock_findings,
    marker_findings,
    pack_declaration_findings,
)
from ...gates.governance import GovernanceGate
from ...gates.mcp import mcp_output_findings, mcp_resolution_findings
from ...gates.memory import MemoryGate
from ...gates.rules import RulesGate
from ...gates.skills import SkillsGate
from ...i18n import Translator
from ...mcp import (
    OPENCODE_CONFIG_REL,
    apply_memory_config,
    load_catalog,
    opencode_config_rel,
    opencode_mcp_format_policy,
    resolve_servers,
)
from ...model import Finding, ProjectConfig
from ...mcp.eligibility import annotate_eligibility
from ...mcp.sanitize import sanitize_text
from ...render_docs import (
    memory_entries_from_dir,
    skill_entries_from_files,
)
from ...workspace import (
    WORKSPACE_REL,
    aggregate_files,
    aggregate_mcp,
    member_memory_summary,
    member_resolved_files,
    member_resolved_summary,
    validate_workspace,
)

from .common import (
    _adapter_plan,
    _findings_counts,
    _member_display,
    _root_config,
    _root_config_findings,
)
from .upgrade import _workspace_lock_findings


def _check_mcp_outputs(root_abs: str, mcp_config, catalog: Dict[str, Any], memory=None, root_config=None) -> List[Finding]:
    if not mcp_config.found:
        return [
            Finding(
                "MCP_CONFIG_MISSING",
                "error",
                ".agents/mcp.json",
                "no .agents/mcp.json found in workspace members",
            )
        ]
    try:
        mcp_config = apply_memory_config(mcp_config, memory)
    except ConfigError as exc:
        raise ConfigError("invalid MCP config: %s" % sanitize_text(exc))
    resolved = resolve_servers(catalog, mcp_config, root_abs)
    invalid = [entry for entry in resolved if entry.get("error")]
    if invalid:
        details = "; ".join(sorted(set(sanitize_text(entry.get("error")) for entry in invalid)))
        raise ConfigError("invalid MCP selection: %s" % details)
    resolved = annotate_eligibility(resolved, root_abs, mcp_config.launcher)
    findings = mcp_resolution_findings(
        root_abs,
        resolved,
        mcp_config.launcher,
        include_provider_detail=False,
        launcher_hint="",
    )
    opencode_rel = opencode_config_rel(root_config, root_abs) if root_config is not None else OPENCODE_CONFIG_REL
    findings.extend(
        mcp_output_findings(
            root_abs,
            resolved,
            mcp_config.launcher,
            sync_command="agents-kit workspace sync",
            source_label="workspace MCP view",
            source_dir=os.path.join(root_abs, ".agents"),
            opencode_rel=opencode_rel,
            mcp_format=opencode_mcp_format_policy(root_config) if root_config is not None else "auto",
        )
    )
    return findings


def _member_gate_findings(model, member, resolve_memo=None) -> List[Finding]:
    findings: List[Finding] = []
    agents_dir = os.path.join(member.abs_path, ".agents")
    if os.path.islink(agents_dir) or not os.path.isdir(agents_dir):
        return findings
    config = ProjectConfig(source=".agents")
    if member.has_targets:
        targets_path = os.path.join(agents_dir, "targets.json")
        try:
            config, _, _ = load_targets_from_path(targets_path)
        except ConfigError as exc:
            findings.append(
                Finding(
                    "WORKSPACE_TARGETS_INVALID",
                    "error",
                    _member_display(member.path, ".agents/targets.json"),
                    "cannot load member targets.json: %s" % exc,
                )
            )
            config = ProjectConfig(source=".agents")
    resolved = member_resolved_files(model, member, resolve_memo)
    extra_skills = sorted(
        rel.split("/")[1]
        for rel in resolved.get("skills", {})
        if rel.startswith("skills/") and len(rel.split("/")) >= 2
    )
    ctx = GateContext(repo=member.abs_path, config=config, options={"extra_skills": extra_skills})
    for gate_cls in (SkillsGate, RulesGate, MemoryGate, GovernanceGate):
        for finding in gate_cls().validate(ctx):
            findings.append(
                Finding(
                    finding.code,
                    finding.severity,
                    _member_display(member.path, finding.path),
                    finding.message,
                )
            )
    return findings


def workspace_list(repo: str, tr: Translator, node_id: Optional[str] = None) -> Dict[str, Any]:
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    model = validate_workspace(root_abs)
    if node_id and node_id not in model.by_id:
        raise ConfigError(tr.t("err.workspace_unknown_node", node=node_id))
    selected = [model.by_id[node_id]] if node_id else model.members
    aggregate = aggregate_files(model)
    mcp_config, mcp_findings = aggregate_mcp(model)
    findings = list(model.findings) + list(aggregate.findings) + list(mcp_findings)
    root_member, root_config, root_error = _root_config(model, tr, required=False)
    findings.extend(_root_config_findings(root_member, root_error))
    if root_config is not None:
        try:
            apply_memory_config(mcp_config, root_config.memory)
        except ConfigError as exc:
            findings.append(Finding("MEMORY_CONFIG_INVALID", "error", ".agents/targets.json", str(exc)))
    errors, warnings = _findings_counts(findings)
    resolve_memo: Dict[str, Any] = {}
    return {
        "repo": root_abs,
        "manifest": WORKSPACE_REL,
        "root_id": model.root_id,
        "valid": errors == 0,
        "errors": errors,
        "warnings": warnings,
        "findings": [f.to_dict() for f in findings],
        "members": [
            {
                "id": member.id,
                "path": member.path,
                "parent": member.parent,
                "depth": member.depth,
                "inherit": list(member.inherit),
                "ancestors": list(member.ancestors),
                "children": list(member.children),
                "has_targets": member.has_targets,
                "has_mcp": member.has_mcp,
                "resolved": member_resolved_summary(model, member, resolve_memo),
                "memory": member_memory_summary(model, member),
            }
            for member in selected
        ],
    }


def workspace_validate(repo: str, tr: Translator) -> Dict[str, Any]:
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    model = validate_workspace(root_abs)
    aggregate = aggregate_files(model)
    mcp_config, mcp_findings = aggregate_mcp(model)
    findings = list(model.findings) + list(aggregate.findings) + list(mcp_findings)
    root_member, root_config, root_error = _root_config(model, tr, required=False)
    findings.extend(_root_config_findings(root_member, root_error))
    if root_config is not None:
        try:
            mcp_config = apply_memory_config(mcp_config, root_config.memory)
        except ConfigError as exc:
            findings.append(Finding("MEMORY_CONFIG_INVALID", "error", ".agents/targets.json", str(exc)))
    errors, warnings = _findings_counts(findings)
    return {
        "repo": root_abs,
        "manifest": WORKSPACE_REL,
        "root_id": model.root_id,
        "valid": errors == 0,
        "errors": errors,
        "warnings": warnings,
        "findings": [f.to_dict() for f in findings],
        "files": sorted(aggregate.files.keys()),
        "origins": dict(aggregate.origins),
        "mcp_servers": sorted((mcp_config.servers or {}).keys()),
    }


def workspace_check(
    repo: str,
    tr: Translator,
    node_id: Optional[str] = None,
) -> Dict[str, Any]:
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    model = validate_workspace(root_abs)
    if node_id and node_id not in model.by_id:
        raise ConfigError(tr.t("err.workspace_unknown_node", node=node_id))
    aggregate = aggregate_files(model)
    mcp_config, mcp_findings = aggregate_mcp(model)
    mcp_config_errors = [
        finding
        for finding in mcp_findings
        if finding.severity == "error" and finding.code in ("WORKSPACE_MCP_INVALID", "MCP_CONFIG_INVALID")
    ]
    if mcp_config_errors:
        raise ConfigError(
            "invalid MCP config: %s" % "; ".join(sanitize_text(f.message) for f in mcp_config_errors)
        )
    findings: List[Finding] = list(model.findings) + list(aggregate.findings) + list(mcp_findings)
    selected = [model.by_id[node_id]] if node_id else model.members
    resolve_memo: Dict[str, Any] = {}
    for member in selected:
        findings.extend(_member_gate_findings(model, member, resolve_memo))
        if member.id != model.root_id:
            for finding in lock_findings(member.abs_path) + journal_findings(member.abs_path):
                findings.append(
                    Finding(
                        finding.code,
                        finding.severity,
                        _member_display(member.path, finding.path),
                        finding.message,
                    )
                )
            if member.has_targets:
                try:
                    member_config, _, _ = load_targets_from_path(
                        os.path.join(member.abs_path, ".agents", "targets.json")
                    )
                except ConfigError:
                    pass
                else:
                    for finding in pack_declaration_findings(
                        member.abs_path, list(member_config.packs or [])
                    ):
                        findings.append(
                            Finding(
                                finding.code,
                                finding.severity,
                                _member_display(member.path, finding.path),
                                finding.message,
                            )
                        )
    check_root = (node_id is None) or (node_id == model.root_id)
    if check_root and model.root_id:
        root_member, root_config, root_error = _root_config(model, tr, required=False)
        findings.extend(_root_config_findings(root_member, root_error))
        if root_config is None:
            if root_error is None:
                findings.append(
                    Finding(
                        "WORKSPACE_ROOT_TARGETS_MISSING",
                        "error",
                        _member_display(root_member.path if root_member else ".", ".agents/targets.json"),
                        "workspace root requires .agents/targets.json for generated-layer checks",
                    )
                )
        else:
            try:
                planned, adapter_warnings = _adapter_plan(root_abs, root_config, aggregate.files, aggregate.modes)
            except ConfigError as exc:
                findings.append(Finding("ADAPTER_CONFIG_INVALID", "error", ".agents/targets.json", str(exc)))
            else:
                findings.extend(adapter_warnings)
                stale_findings, _ = stale_adapter_outputs(root_abs, root_config, planned)
                findings.extend(stale_findings)
                findings.extend(adapter_output_findings(root_abs, planned, sync_command="agents-kit workspace sync"))
            findings.extend(
                _check_mcp_outputs(
                    root_abs,
                    mcp_config,
                    load_catalog(),
                    memory=root_config.memory if root_config is not None else None,
                    root_config=root_config,
                )
            )
        skills = skill_entries_from_files(aggregate.files)
        memories = memory_entries_from_dir(
            os.path.join(root_member.abs_path, ".agents", "memorys") if root_member else os.path.join(root_abs, ".agents", "memorys")
        )
        marker_entries = []
        if mcp_config.found:
            try:
                marker_entries = apply_memory_config(
                    mcp_config, root_config.memory if root_config is not None else None
                )
                marker_entries = resolve_servers(load_catalog(), marker_entries, root_abs)
                marker_entries = annotate_eligibility(marker_entries, root_abs, mcp_config.launcher)
            except ConfigError:
                marker_entries = []
        findings.extend(
            marker_findings(
                root_abs,
                skills,
                memories,
                memory=root_config.memory if root_config is not None else None,
                mcp_entries=marker_entries,
                root_docs=root_config.root_docs if root_config is not None else None,
            )
        )
        findings.extend(lock_findings(root_abs))
        findings.extend(journal_findings(root_abs))
        if root_config is not None:
            findings.extend(pack_declaration_findings(root_abs, list(root_config.packs or [])))
        findings.extend(_workspace_lock_findings(root_abs, model))
    errors, warnings = _findings_counts(findings)
    memory = {member.id: member_memory_summary(model, member) for member in selected}
    return {
        "repo": root_abs,
        "manifest": WORKSPACE_REL,
        "root_id": model.root_id,
        "node": node_id,
        "ok": errors == 0,
        "errors": errors,
        "warnings": warnings,
        "findings": [f.to_dict() for f in findings],
        "memory": memory,
    }

