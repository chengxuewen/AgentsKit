"""Workspace CLI operations: list, validate, check and root-layer sync."""

from __future__ import annotations

import json
import os
import tempfile
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from ..adapters.render import expected_adapter_plan, prune_stale_entries, stale_adapter_outputs
from ..config import ConfigError, load_targets_from_path
from ..gates.base import GateContext
from ..gates.drift import lock_findings, marker_findings, pack_declaration_findings
from ..gates.mcp import generated_secret_leak_findings
from ..gates.memory import MemoryGate
from ..gates.rules import RulesGate
from ..gates.skills import SkillsGate
from ..i18n import Translator
from ..mcp import (
    MCP_PROJECT_REL,
    OPENCODE_CONFIG_REL,
    apply_memory_config,
    effective_launcher,
    entry_uses_launcher,
    load_catalog,
    mcap_provider_satisfied,
    read_json_file,
    render_mcp_json,
    render_opencode_config,
    resolve_servers,
)
from ..memory import MemoryAssetError, memory_generated_files, prune_memory_cache
from ..model import Finding, PlannedFile, ProjectConfig, RenderPlan
from ..plan import apply_plan, plan_diff
from ..render_docs import (
    memory_entries_from_dir,
    render_root_docs,
    skill_entries_from_files,
)
from ..workspace import (
    WORKSPACE_REL,
    aggregate_files,
    aggregate_mcp,
    member_memory_summary,
    member_resolved_files,
    member_resolved_summary,
    validate_workspace,
)


def _member_display(member_path: str, rel: str) -> str:
    if member_path == ".":
        return rel
    return member_path.rstrip("/") + "/" + rel


def _findings_counts(findings: List[Finding]):
    errors = len([f for f in findings if f.severity == "error"])
    warnings = len([f for f in findings if f.severity == "warning"])
    return errors, warnings


@contextmanager
def _aggregate_source_dir(files: Dict[str, Any], modes: Optional[Dict[str, int]] = None):
    modes = modes or {}
    with tempfile.TemporaryDirectory(prefix="agents-kit-ws-") as tmp:
        source_dir = os.path.join(tmp, ".agents")
        os.makedirs(source_dir)
        for rel, content in sorted(files.items()):
            target = os.path.join(source_dir, *rel.split("/"))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            data = content if isinstance(content, bytes) else str(content).encode("utf-8")
            with open(target, "wb") as handle:
                handle.write(data)
            if rel in modes:
                try:
                    os.chmod(target, modes[rel])
                except OSError:
                    pass
        yield source_dir


def _reject_symlink_delivery(config: ProjectConfig) -> None:
    for host in config.enabled_hosts():
        delivery = host.extra.get("delivery")
        if isinstance(delivery, dict):
            for surface, mode in delivery.items():
                if str(mode).strip().lower() == "symlink":
                    raise ConfigError(
                        "workspace aggregated source does not support symlink delivery (host %s surface %s)"
                        % (host.label, surface)
                    )
        for key, value in host.extra.items():
            if key.endswith("_delivery") and str(value).strip().lower() == "symlink":
                raise ConfigError(
                    "workspace aggregated source does not support symlink delivery (host %s %s)" % (host.label, key)
                )


def _adapter_plan(root_abs: str, config: ProjectConfig, files: Dict[str, Any], modes: Optional[Dict[str, int]] = None):
    _reject_symlink_delivery(config)
    with _aggregate_source_dir(files, modes) as source_dir:
        return expected_adapter_plan(root_abs, config, source_dir)


def _check_adapter_outputs(root_abs: str, planned) -> List[Finding]:
    findings: List[Finding] = []
    for item in planned:
        full = os.path.join(root_abs, *item.path.split("/"))
        if item.policy == "symlink":
            if not os.path.lexists(full):
                findings.append(
                    Finding("ADAPTER_GENERATED_MISSING", "error", item.path, "generated host link is missing; run agents-kit workspace sync")
                )
            elif not os.path.islink(full) or os.readlink(full) != item.content:
                findings.append(
                    Finding("ADAPTER_DRIFT", "error", item.path, "generated host link does not match adapter plan; run agents-kit workspace sync")
                )
            continue
        if not os.path.isfile(full):
            findings.append(
                Finding("ADAPTER_GENERATED_MISSING", "error", item.path, "generated host file is missing; run agents-kit workspace sync")
            )
            continue
        try:
            with open(full, "rb") as handle:
                actual_bytes = handle.read()
        except OSError:
            findings.append(Finding("ADAPTER_DRIFT", "error", item.path, "cannot read generated host file"))
            continue
        expected_bytes = item.content if isinstance(item.content, bytes) else item.content.encode("utf-8")
        if actual_bytes != expected_bytes:
            findings.append(
                Finding("ADAPTER_DRIFT", "error", item.path, "generated host file does not match adapter plan; run agents-kit workspace sync")
            )
    return findings


def _check_mcp_outputs(root_abs: str, mcp_config, catalog: Dict[str, Any], memory=None) -> List[Finding]:
    findings: List[Finding] = []
    if not mcp_config.found:
        findings.append(
            Finding("MCP_CONFIG_MISSING", "error", ".agents/mcp.json", "no .agents/mcp.json found in workspace members")
        )
        return findings
    try:
        mcp_config = apply_memory_config(mcp_config, memory)
    except ConfigError as exc:
        findings.append(Finding("MEMORY_CONFIG_INVALID", "error", ".agents/targets.json", str(exc)))
        return findings
    resolved = resolve_servers(catalog, mcp_config, root_abs)
    for entry in resolved:
        if entry.get("error"):
            findings.append(Finding("MCP_UNKNOWN_SERVER", "error", ".agents/mcp.json", str(entry.get("error"))))
        if entry.get("name") == "local-mcap" and entry.get("enabled") and not mcap_provider_satisfied(entry):
            findings.append(
                Finding(
                    "MCP_PROVIDER_MISSING",
                    "error",
                    ".agents/mcp.json",
                    "local-mcap is enabled but has no provider implementation and no explicit command",
                )
            )
    launcher = mcp_config.launcher
    launcher_effective = effective_launcher(launcher)
    launcher_abs = launcher_effective if os.path.isabs(launcher_effective) else os.path.join(root_abs, launcher_effective)
    if any(entry.get("enabled") and entry_uses_launcher(entry) for entry in resolved) and not os.path.isfile(launcher_abs):
        findings.append(
            Finding(
                "MCP_LAUNCHER_MISSING",
                "error",
                launcher_effective.replace(os.sep, "/"),
                "enabled built-in MCP servers require launcher %s" % launcher_effective.replace(os.sep, "/"),
            )
        )
    expected_mcp = json.loads(render_mcp_json(resolved, launcher))
    mcp_path = os.path.join(root_abs, MCP_PROJECT_REL)
    if not os.path.isfile(mcp_path):
        findings.append(Finding("MCP_GENERATED_MISSING", "error", MCP_PROJECT_REL, "generated .mcp.json is missing; run agents-kit workspace sync"))
    else:
        try:
            with open(mcp_path, encoding="utf-8") as handle:
                actual_mcp = json.load(handle)
        except (OSError, ValueError) as exc:
            findings.append(Finding("MCP_DRIFT", "error", MCP_PROJECT_REL, "generated .mcp.json is invalid: %s" % exc))
            actual_mcp = None
        if isinstance(actual_mcp, dict):
            if actual_mcp.get("mcpServers") != expected_mcp.get("mcpServers"):
                findings.append(
                    Finding("MCP_DRIFT", "error", MCP_PROJECT_REL, "generated .mcp.json does not match workspace MCP view; run agents-kit workspace sync")
                )
            for entry in resolved:
                if not entry.get("enabled") and entry.get("name") in (actual_mcp.get("mcpServers") or {}):
                    findings.append(
                        Finding(
                            "MCP_DISABLED_RESIDUE",
                            "error",
                            MCP_PROJECT_REL,
                            "disabled MCP server %r is still present in generated .mcp.json" % entry.get("name"),
                        )
                    )
    opencode_path = os.path.join(root_abs, OPENCODE_CONFIG_REL)
    if not os.path.isfile(opencode_path):
        findings.append(Finding("MCP_GENERATED_MISSING", "error", OPENCODE_CONFIG_REL, "generated .opencode/opencode.json is missing; run agents-kit workspace sync"))
    else:
        try:
            existing_opencode = read_json_file(opencode_path)
            expected_opencode = json.loads(render_opencode_config(existing_opencode, resolved, launcher))
        except (ConfigError, ValueError) as exc:
            findings.append(Finding("MCP_DRIFT", "error", OPENCODE_CONFIG_REL, "cannot validate generated opencode config: %s" % exc))
        else:
            actual_mcp = (existing_opencode or {}).get("mcp") if isinstance(existing_opencode, dict) else None
            if (actual_mcp if isinstance(actual_mcp, dict) else {}) != (expected_opencode.get("mcp") or {}):
                findings.append(
                    Finding(
                        "MCP_DRIFT",
                        "error",
                        OPENCODE_CONFIG_REL,
                        "generated opencode mcp block does not match workspace MCP view; run agents-kit workspace sync",
                    )
                )
            for entry in resolved:
                if not entry.get("enabled") and entry.get("name") in (actual_mcp if isinstance(actual_mcp, dict) else {}):
                    findings.append(
                        Finding(
                            "MCP_DISABLED_RESIDUE",
                            "error",
                            OPENCODE_CONFIG_REL,
                            "disabled MCP server %r is still present in opencode mcp block" % entry.get("name"),
                        )
                    )
    findings.extend(generated_secret_leak_findings(root_abs, os.path.join(root_abs, ".agents")))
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
    for gate_cls in (SkillsGate, RulesGate, MemoryGate):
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


def _root_config(model, tr: Translator, required: bool = True):
    root_member = model.by_id.get(model.root_id) if model.root_id else None
    if root_member is None:
        if required:
            raise ConfigError(tr.t("err.workspace_invalid", detail="workspace root member is missing"))
        return None, None, None
    targets_path = os.path.join(root_member.abs_path, ".agents", "targets.json")
    if os.path.islink(targets_path):
        error = "root targets.json must not be a symlink"
        if required:
            raise ConfigError(error)
        return root_member, None, error
    if not os.path.isfile(targets_path):
        if required:
            raise ConfigError(tr.t("err.workspace_root_targets", repo=model.root))
        return root_member, None, None
    try:
        config, _, _ = load_targets_from_path(targets_path)
    except ConfigError as exc:
        if required:
            raise
        return root_member, None, str(exc)
    return root_member, config, None


def _root_memory_findings(root_member, root_error, root_config, tr):
    findings: List[Finding] = []
    if root_error:
        findings.append(
            Finding(
                "WORKSPACE_TARGETS_INVALID",
                "error",
                _member_display(root_member.path if root_member else ".", ".agents/targets.json"),
                "cannot load root targets.json: %s" % root_error,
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
    findings.extend(_root_memory_findings(root_member, root_error, root_config, tr))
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
    findings.extend(_root_memory_findings(root_member, root_error, root_config, tr))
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
    findings: List[Finding] = list(model.findings) + list(aggregate.findings) + list(mcp_findings)
    selected = [model.by_id[node_id]] if node_id else model.members
    resolve_memo: Dict[str, Any] = {}
    for member in selected:
        findings.extend(_member_gate_findings(model, member, resolve_memo))
    check_root = (node_id is None) or (node_id == model.root_id)
    if check_root and model.root_id:
        root_member, root_config, root_error = _root_config(model, tr, required=False)
        findings.extend(_root_memory_findings(root_member, root_error, root_config, tr))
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
                planned, _ = _adapter_plan(root_abs, root_config, aggregate.files, aggregate.modes)
            except ConfigError as exc:
                findings.append(Finding("ADAPTER_CONFIG_INVALID", "error", ".agents/targets.json", str(exc)))
            else:
                stale_findings, _ = stale_adapter_outputs(root_abs, root_config, planned)
                findings.extend(stale_findings)
                findings.extend(_check_adapter_outputs(root_abs, planned))
            findings.extend(
                _check_mcp_outputs(
                    root_abs,
                    mcp_config,
                    load_catalog(),
                    memory=root_config.memory if root_config is not None else None,
                )
            )
        skills = skill_entries_from_files(aggregate.files)
        memories = memory_entries_from_dir(
            os.path.join(root_member.abs_path, ".agents", "memorys") if root_member else os.path.join(root_abs, ".agents", "memorys")
        )
        findings.extend(
            marker_findings(
                root_abs,
                skills,
                memories,
                memory=root_config.memory if root_config is not None else None,
            )
        )
        findings.extend(lock_findings(root_abs))
        if root_config is not None:
            findings.extend(pack_declaration_findings(root_abs, list(root_config.packs or [])))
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


def workspace_sync(
    repo: str,
    tr: Translator,
    dry_run: bool = False,
    show_diff: bool = False,
    node_id: Optional[str] = None,
    prune: bool = False,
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
    existing_opencode = read_json_file(os.path.join(root_abs, OPENCODE_CONFIG_REL))
    mcp_files = {
        MCP_PROJECT_REL: render_mcp_json(resolved, mcp_config.launcher),
        OPENCODE_CONFIG_REL: render_opencode_config(existing_opencode, resolved, mcp_config.launcher),
    }
    planned_adapter, adapter_warnings = _adapter_plan(root_abs, root_config, aggregate.files, aggregate.modes)
    stale_findings, stale_entries = stale_adapter_outputs(root_abs, root_config, planned_adapter)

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

    plan = RenderPlan()
    planned_paths = set()
    for rel_path, content in mcp_files.items():
        normalized = rel_path.replace(os.sep, "/")
        _ensure_root_only(normalized)
        plan.files.append(PlannedFile(normalized, content, source="mcp"))
        planned_paths.add(normalized)
    root_memory_source = os.path.join(
        root_member.abs_path if root_member else root_abs, ".agents"
    )
    memory_warnings: List[Dict[str, Any]] = []
    try:
        memory_files = memory_generated_files(
            root_abs, root_memory_source, root_config.memory, warnings=memory_warnings
        )
    except MemoryAssetError as exc:
        raise ConfigError(tr.t("err.memory_asset_missing", detail=str(exc)))
    for item in memory_files:
        normalized = item.path.replace(os.sep, "/")
        _ensure_root_only(normalized)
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
    for item in planned_adapter:
        normalized = item.path.replace(os.sep, "/")
        _ensure_root_only(normalized)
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
    skills = skill_entries_from_files(aggregate.files)
    memories = memory_entries_from_dir(
        os.path.join(root_member.abs_path, ".agents", "memorys") if root_member else os.path.join(root_abs, ".agents", "memorys")
    )
    docs = render_root_docs(root_abs, skills, memories, memory=root_config.memory)
    for filename, (content, _) in docs.items():
        normalized = filename.replace(os.sep, "/")
        _ensure_root_only(normalized)
        if normalized in planned_paths:
            raise ConfigError("root document collides with generated output: %s" % normalized)
        plan.files.append(PlannedFile(normalized, content, source="docs"))
        planned_paths.add(normalized)
    diff_text = plan_diff(root_abs, plan) if show_diff else ""
    written = apply_plan(root_abs, plan, forbidden_paths=list(root_config.forbidden_paths), dry_run=bool(dry_run))
    pruned: List[str] = []
    if prune and not dry_run:
        pruned = prune_stale_entries(root_abs, stale_entries)
    cache_pruned = prune_memory_cache(
        root_abs, root_config.memory, [item.path for item in plan.files], dry_run=bool(dry_run)
    )
    warnings = [f.to_dict() for f in list(model.findings) + list(aggregate.findings) + list(mcp_findings) if f.severity == "warning"]
    warnings.extend(f.to_dict() for f in adapter_warnings)
    warnings.extend(memory_warnings)
    return {
        "repo": root_abs,
        "root": root_member.id if root_member else None,
        "members": [m.id for m in model.members],
        "dry_run": bool(dry_run),
        "written": written,
        "planned": [item.path for item in plan.files],
        "pruned": pruned,
        "cache_pruned": [] if dry_run else cache_pruned,
        "cache_would_prune": cache_pruned if dry_run else [],
        "stale": [f.to_dict() for f in stale_findings],
        "would_prune": [rel for rel, _ in stale_entries] if prune and dry_run else [],
        "diff": diff_text,
        "warnings": warnings,
    }
