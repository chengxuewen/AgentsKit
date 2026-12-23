"""Workspace CLI operations: list, validate, check and root-layer sync."""

from __future__ import annotations

import os
import re
import tempfile
from collections import OrderedDict
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from ..adapters.render import expected_adapter_plan, prune_stale_entries, stale_adapter_outputs
from ..config import ConfigError, find_targets_path, load_targets_from_path
from ..gates.base import GateContext
from ..gates.drift import (
    adapter_output_findings,
    lock_findings,
    marker_findings,
    pack_declaration_findings,
)
from ..gates.mcp import mcp_output_findings, mcp_resolution_findings
from ..gates.memory import MemoryGate
from ..gates.rules import RulesGate
from ..gates.skills import SkillsGate
from ..i18n import Translator
from ..mcp import (
    MCP_PROJECT_REL,
    OPENCODE_CONFIG_REL,
    apply_memory_config,
    dump_json,
    load_catalog,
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
    MAX_DEPTH,
    MEMBER_ID_RE,
    SURFACES,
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


def _check_mcp_outputs(root_abs: str, mcp_config, catalog: Dict[str, Any], memory=None) -> List[Finding]:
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
        return [Finding("MEMORY_CONFIG_INVALID", "error", ".agents/targets.json", str(exc))]
    resolved = resolve_servers(catalog, mcp_config, root_abs)
    findings = mcp_resolution_findings(
        root_abs,
        resolved,
        mcp_config.launcher,
        include_provider_detail=False,
        launcher_hint="",
    )
    findings.extend(
        mcp_output_findings(
            root_abs,
            resolved,
            mcp_config.launcher,
            sync_command="agents-kit workspace sync",
            source_label="workspace MCP view",
            source_dir=os.path.join(root_abs, ".agents"),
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


def _root_config_findings(root_member, root_error):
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
    findings: List[Finding] = list(model.findings) + list(aggregate.findings) + list(mcp_findings)
    selected = [model.by_id[node_id]] if node_id else model.members
    resolve_memo: Dict[str, Any] = {}
    for member in selected:
        findings.extend(_member_gate_findings(model, member, resolve_memo))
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


SKIP_MEMBER_DIRS = {
    ".git",
    ".agents",
    ".opencode",
    ".codebuddy",
    ".qoder",
    "node_modules",
    "dist",
    "build",
    "__pycache__",
    ".venv",
    "venv",
    "packs",
    "templates",
    ".cache",
}


def _workspace_root_agents(root_abs: str, tr: Translator) -> str:
    agents_dir = os.path.join(root_abs, ".agents")
    if os.path.islink(agents_dir) or not os.path.isdir(agents_dir):
        raise ConfigError(tr.t("err.workspace_uninitialized", repo=root_abs))
    return agents_dir


def _root_member_id(root_abs: str, tr: Translator, explicit: Optional[str]) -> str:
    if explicit is not None:
        value = str(explicit).strip()
        if not value or not MEMBER_ID_RE.match(value):
            raise ConfigError(tr.t("err.workspace_id_invalid", id=value))
        return value
    base = os.path.basename(os.path.normpath(root_abs))
    if base and MEMBER_ID_RE.match(base):
        return base
    return "root"


def _unique_member_id(raw: str, used: set) -> str:
    candidate = re.sub(r"[^A-Za-z0-9_.-]+", "-", str(raw or "")).lstrip("-._")
    if not candidate or not MEMBER_ID_RE.match(candidate):
        candidate = "member"
    base = candidate
    suffix = 2
    while candidate in used:
        candidate = "%s-%d" % (base, suffix)
        suffix += 1
    used.add(candidate)
    return candidate


def _parse_inherit_surfaces(value: Optional[str], tr: Translator) -> List[str]:
    if value is None:
        return list(SURFACES)
    raw = str(value).strip().lower()
    if raw == "all":
        return list(SURFACES)
    if raw in ("", "none"):
        return []
    selected = set()
    for part in raw.split(","):
        item = part.strip()
        if not item:
            continue
        if item not in SURFACES:
            raise ConfigError(
                tr.t(
                    "err.workspace_inherit_invalid",
                    value=value,
                    known=", ".join(SURFACES),
                )
            )
        selected.add(item)
    if not selected:
        raise ConfigError(
            tr.t("err.workspace_inherit_invalid", value=value, known=", ".join(SURFACES))
        )
    return [surface for surface in SURFACES if surface in selected]


def _root_forbidden_paths(root_abs: str) -> List[str]:
    targets_path = find_targets_path(root_abs)
    if targets_path is None:
        return []
    try:
        config, _, _ = load_targets_from_path(targets_path)
    except ConfigError:
        return []
    return list(config.forbidden_paths or [])


def _discover_workspace_members(root_abs: str):
    discovered: List[str] = []
    skipped: List[Dict[str, str]] = []
    for dirpath, dirnames, _filenames in os.walk(root_abs):
        rel_dir = os.path.relpath(dirpath, root_abs).replace(os.sep, "/")
        if rel_dir != ".":
            agents_dir = os.path.join(dirpath, ".agents")
            if os.path.islink(agents_dir):
                skipped.append(
                    {
                        "path": rel_dir + "/.agents",
                        "reason": "workspace member .agents/ is a symlink",
                    }
                )
            elif os.path.isdir(agents_dir):
                discovered.append(rel_dir)
        next_dirs: List[str] = []
        for name in sorted(dirnames):
            full = os.path.join(dirpath, name)
            if name in SKIP_MEMBER_DIRS or name.startswith(".") or name.startswith("__"):
                continue
            if os.path.islink(full) or not os.path.isdir(full):
                continue
            next_dirs.append(name)
        dirnames[:] = next_dirs
    unique = sorted(set(discovered), key=lambda path: (path.count("/"), path))
    skipped.sort(key=lambda item: item["path"])
    return unique, skipped


def _proposed_workspace_members(
    root_abs: str,
    tr: Translator,
    root_id: Optional[str],
    inherit: Optional[str],
):
    resolved_root_id = _root_member_id(root_abs, tr, root_id)
    surfaces = _parse_inherit_surfaces(inherit, tr)
    discovered, skipped = _discover_workspace_members(root_abs)
    members: List[Dict[str, Any]] = [
        {"id": resolved_root_id, "path": ".", "parent": None, "inherit": []}
    ]
    used = {resolved_root_id}
    path_to_id: Dict[str, str] = {".": resolved_root_id}
    depth_by_path: Dict[str, int] = {".": 0}
    seen_casefold: Dict[str, str] = {".": "."}
    for rel_path in discovered:
        folded = rel_path.casefold()
        if folded in seen_casefold:
            raise ConfigError(
                tr.t(
                    "err.workspace_adopt_invalid",
                    detail="duplicate path (case-insensitive): %s and %s"
                    % (seen_casefold[folded], rel_path),
                )
            )
        parent_path = "."
        for candidate in list(path_to_id.keys()):
            if candidate == ".":
                continue
            if rel_path.startswith(candidate + "/") and len(candidate) > len(parent_path):
                parent_path = candidate
        depth = depth_by_path[parent_path] + 1
        if depth > MAX_DEPTH:
            raise ConfigError(
                tr.t(
                    "err.workspace_adopt_invalid",
                    detail="member depth %d exceeds max %d at %s" % (depth, MAX_DEPTH, rel_path),
                )
            )
        member_id = _unique_member_id(rel_path.rsplit("/", 1)[-1], used)
        path_to_id[rel_path] = member_id
        depth_by_path[rel_path] = depth
        seen_casefold[folded] = rel_path
        members.append(
            {
                "id": member_id,
                "path": rel_path,
                "parent": path_to_id[parent_path],
                "inherit": list(surfaces),
            }
        )
    return resolved_root_id, members, skipped


def _workspace_manifest_text(members: List[Dict[str, Any]]) -> str:
    manifest: "OrderedDict[str, Any]" = OrderedDict()
    manifest["schema"] = WORKSPACE_SCHEMA
    manifest["members"] = members
    return dump_json(manifest)


def workspace_init(
    repo: str,
    tr: Translator,
    root_id: Optional[str] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    _workspace_root_agents(root_abs, tr)
    manifest_abs = os.path.join(root_abs, *WORKSPACE_REL.split("/"))
    if os.path.lexists(manifest_abs):
        raise ConfigError(tr.t("err.workspace_manifest_exists", path=WORKSPACE_REL))
    resolved_id = _root_member_id(root_abs, tr, root_id)
    members = [{"id": resolved_id, "path": ".", "parent": None, "inherit": []}]
    plan = RenderPlan(
        files=[
            PlannedFile(
                WORKSPACE_REL,
                _workspace_manifest_text(members),
                source="workspace-init",
            )
        ]
    )
    written = apply_plan(
        root_abs,
        plan,
        forbidden_paths=_root_forbidden_paths(root_abs),
        dry_run=bool(dry_run),
    )
    return {
        "repo": root_abs,
        "manifest": WORKSPACE_REL,
        "root_id": resolved_id,
        "members": members,
        "dry_run": bool(dry_run),
        "written": written,
    }


def workspace_adopt(
    repo: str,
    tr: Translator,
    check: bool = False,
    write: bool = False,
    root_id: Optional[str] = None,
    inherit: Optional[str] = None,
) -> Dict[str, Any]:
    if check and write:
        raise ConfigError(tr.t("err.workspace_adopt_conflict"))
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    _workspace_root_agents(root_abs, tr)
    manifest_abs = os.path.join(root_abs, *WORKSPACE_REL.split("/"))
    if os.path.lexists(manifest_abs):
        load_manifest(root_abs)
        model = validate_workspace(root_abs)
        findings = [f.to_dict() for f in model.findings]
        return {
            "repo": root_abs,
            "manifest": WORKSPACE_REL,
            "manifest_present": True,
            "migratable": False,
            "valid": not model.has_errors(),
            "members": [
                {
                    "id": member.id,
                    "path": member.path,
                    "parent": member.parent,
                    "inherit": list(member.inherit),
                }
                for member in model.members
            ],
            "findings": findings,
            "skipped": [],
            "would_write": [],
            "written": [],
        }
    resolved_id, members, skipped = _proposed_workspace_members(
        root_abs, tr, root_id, inherit
    )
    plan = RenderPlan(
        files=[
            PlannedFile(
                WORKSPACE_REL,
                _workspace_manifest_text(members),
                source="workspace-adopt",
            )
        ]
    )
    if write:
        written = apply_plan(
            root_abs,
            plan,
            forbidden_paths=_root_forbidden_paths(root_abs),
            dry_run=False,
        )
        return {
            "repo": root_abs,
            "manifest": WORKSPACE_REL,
            "manifest_present": True,
            "migratable": False,
            "valid": True,
            "root_id": resolved_id,
            "members": members,
            "findings": [],
            "skipped": skipped,
            "would_write": [],
            "written": written,
        }
    return {
        "repo": root_abs,
        "manifest": WORKSPACE_REL,
        "manifest_present": False,
        "migratable": True,
        "valid": True,
        "root_id": resolved_id,
        "members": members,
        "findings": [],
        "skipped": skipped,
        "would_write": [WORKSPACE_REL],
        "written": [],
    }
