"""Workspace CLI operations: list, validate, check and root-layer sync."""

from __future__ import annotations

import json
import os
import tempfile
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from ..adapters.render import expected_adapter_plan
from ..config import ConfigError, load_targets_from_path
from ..gates.base import GateContext
from ..gates.memory import MemoryGate
from ..gates.rules import RulesGate
from ..gates.skills import SkillsGate
from ..i18n import Translator
from ..mcp import (
    MCP_PROJECT_REL,
    OPENCODE_CONFIG_REL,
    effective_launcher,
    entry_uses_launcher,
    load_catalog,
    mcap_provider_satisfied,
    read_json_file,
    render_mcp_json,
    render_opencode_config,
    resolve_servers,
)
from ..model import Finding, PlannedFile, ProjectConfig, RenderPlan
from ..plan import apply_plan, plan_diff
from ..workspace import (
    WORKSPACE_REL,
    aggregate_files,
    aggregate_mcp,
    member_memory_summary,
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
def _aggregate_source_dir(files: Dict[str, str]):
    with tempfile.TemporaryDirectory(prefix="agents-kit-ws-") as tmp:
        source_dir = os.path.join(tmp, ".agents")
        os.makedirs(source_dir)
        for rel, content in sorted(files.items()):
            target = os.path.join(source_dir, *rel.split("/"))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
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


def _adapter_plan(root_abs: str, config: ProjectConfig, files: Dict[str, str]):
    _reject_symlink_delivery(config)
    with _aggregate_source_dir(files) as source_dir:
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
            with open(full, encoding="utf-8") as handle:
                actual = handle.read()
        except (OSError, UnicodeDecodeError):
            findings.append(Finding("ADAPTER_DRIFT", "error", item.path, "cannot read generated host file"))
            continue
        if actual != item.content:
            findings.append(
                Finding("ADAPTER_DRIFT", "error", item.path, "generated host file does not match adapter plan; run agents-kit workspace sync")
            )
    return findings


def _check_mcp_outputs(root_abs: str, mcp_config, catalog: Dict[str, Any]) -> List[Finding]:
    findings: List[Finding] = []
    if not mcp_config.found:
        findings.append(
            Finding("MCP_CONFIG_MISSING", "error", ".agents/mcp.json", "no .agents/mcp.json found in workspace members")
        )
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
    return findings


def _member_gate_findings(model, member) -> List[Finding]:
    findings: List[Finding] = []
    agents_dir = os.path.join(member.abs_path, ".agents")
    if not os.path.isdir(agents_dir):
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
    ctx = GateContext(repo=member.abs_path, config=config, options={})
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
        return None, None
    targets_path = os.path.join(root_member.abs_path, ".agents", "targets.json")
    if not os.path.isfile(targets_path):
        if required:
            raise ConfigError(tr.t("err.workspace_root_targets", repo=model.root))
        return root_member, None
    try:
        config, _, _ = load_targets_from_path(targets_path)
    except ConfigError as exc:
        if required:
            raise
        return root_member, None
    return root_member, config


def workspace_list(repo: str, tr: Translator, node_id: Optional[str] = None) -> Dict[str, Any]:
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    model = validate_workspace(root_abs)
    if node_id and node_id not in model.by_id:
        raise ConfigError(tr.t("err.workspace_unknown_node", node=node_id))
    selected = [model.by_id[node_id]] if node_id else model.members
    errors, warnings = _findings_counts(model.findings)
    resolve_memo: Dict[str, Any] = {}
    return {
        "repo": root_abs,
        "manifest": WORKSPACE_REL,
        "root_id": model.root_id,
        "valid": errors == 0,
        "errors": errors,
        "warnings": warnings,
        "findings": [f.to_dict() for f in model.findings],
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
    for member in selected:
        findings.extend(_member_gate_findings(model, member))
    check_root = (node_id is None) or (node_id == model.root_id)
    if check_root and model.root_id:
        root_member, root_config = _root_config(model, tr, required=False)
        if root_config is None:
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
                planned, _ = _adapter_plan(root_abs, root_config, aggregate.files)
            except ConfigError as exc:
                findings.append(Finding("ADAPTER_CONFIG_INVALID", "error", ".agents/targets.json", str(exc)))
            else:
                findings.extend(_check_adapter_outputs(root_abs, planned))
            findings.extend(_check_mcp_outputs(root_abs, mcp_config, load_catalog()))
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
    root_member, root_config = _root_config(model, tr, required=True)
    if root_config is None:
        raise ConfigError(tr.t("err.workspace_root_targets", repo=root_abs))
    catalog = load_catalog()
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
    planned_adapter, adapter_warnings = _adapter_plan(root_abs, root_config, aggregate.files)
    plan = RenderPlan()
    planned_paths = set()
    for rel_path, content in mcp_files.items():
        normalized = rel_path.replace(os.sep, "/")
        plan.files.append(PlannedFile(normalized, content, source="mcp"))
        planned_paths.add(normalized)
    for item in planned_adapter:
        normalized = item.path.replace(os.sep, "/")
        if normalized == ".agents" or normalized.startswith(".agents/"):
            raise ConfigError("workspace sync must not write canonical .agents/ source: %s" % normalized)
        if normalized in planned_paths:
            raise ConfigError("adapter output path collides with MCP generated file: %s" % normalized)
        plan.files.append(PlannedFile(normalized, item.content, policy=item.policy, source=item.source or "adapter"))
        planned_paths.add(normalized)
    diff_text = plan_diff(root_abs, plan) if show_diff else ""
    written = apply_plan(root_abs, plan, forbidden_paths=list(root_config.forbidden_paths), dry_run=bool(dry_run))
    warnings = [f.to_dict() for f in list(model.findings) + list(aggregate.findings) + list(mcp_findings) if f.severity == "warning"]
    warnings.extend(f.to_dict() for f in adapter_warnings)
    return {
        "repo": root_abs,
        "root": root_member.id if root_member else None,
        "members": [m.id for m in model.members],
        "dry_run": bool(dry_run),
        "written": written,
        "planned": [item.path for item in plan.files],
        "diff": diff_text,
        "warnings": warnings,
    }
