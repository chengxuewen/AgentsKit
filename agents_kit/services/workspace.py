"""Workspace CLI operations: list, validate, check and root-layer sync."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from collections import OrderedDict
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from .. import __version__
from ..adapters.render import expected_adapter_plan, prune_stale_entries, stale_adapter_outputs, validate_stale_entries
from ..config import (
    ConfigError,
    find_targets_path,
    load_lock,
    load_targets_from_path,
)
from ..gates.base import GateContext
from ..gates.drift import (
    adapter_output_findings,
    journal_findings,
    lock_findings,
    marker_findings,
    pack_declaration_findings,
)
from ..gates.mcp import mcp_output_findings, mcp_resolution_findings
from ..gates.memory import MemoryGate
from ..gates.rules import RulesGate
from ..gates.skills import SkillsGate
from ..guard import GuardError, check_write_target, is_forbidden
from ..i18n import Translator
from ..mcp import (
    MCP_PROJECT_REL,
    OPENCODE_CONFIG_REL,
    apply_memory_config,
    dump_json,
    load_catalog,
    opencode_config_rel,
    opencode_mcp_format_policy,
    read_json_file,
    read_opencode_config,
    render_mcp_json,
    render_opencode_target,
    resolve_servers,
    unmanaged_mcp_entries,
)
from ..memory import MemoryAssetError, memory_generated_files, prune_memory_cache
from ..model import Finding, PlannedFile, ProjectConfig, RenderPlan
from ..plan import apply_plan, plan_diff
from ..render_docs import (
    memory_entries_from_dir,
    render_root_docs,
    skill_entries_from_files,
)
from ..transaction import ApplyTransaction
from ..workspace import (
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
from .upgrade import (
    ACTION_ORDER,
    VERSION_RE,
    _build_plan,
    _build_reject_plan,
    _prepare_apply,
)


def _member_display(member_path: str, rel: str) -> str:
    if member_path == ".":
        return rel
    return member_path.rstrip("/") + "/" + rel


def _findings_counts(findings: List[Finding]):
    errors = len([f for f in findings if f.severity == "error"])
    warnings = len([f for f in findings if f.severity == "warning"])
    return errors, warnings


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _member_kit_lock_rel(member_path: str) -> str:
    return _member_display(member_path, ".agents/kit.lock")


def _member_lock_entry(member) -> Dict[str, Any]:
    lock_path = _member_kit_lock_rel(member.path)
    lock_abs = os.path.join(member.abs_path, ".agents", "kit.lock")
    entry: "OrderedDict[str, Any]" = OrderedDict()
    entry["id"] = member.id
    entry["path"] = member.path
    entry["lock_path"] = lock_path
    if os.path.islink(lock_abs) or not os.path.isfile(lock_abs):
        entry["lock_present"] = False
        entry["lock_sha256"] = None
        entry["kit_version"] = ""
        return dict(entry)
    with open(lock_abs, "rb") as handle:
        data = handle.read()
    lock = load_lock(member.abs_path)
    entry["lock_present"] = True
    entry["lock_sha256"] = _sha256_bytes(data)
    entry["kit_version"] = str(lock.kit_version or "") if lock is not None else ""
    return dict(entry)


def _workspace_lock_data(root_abs: str, model) -> Dict[str, Any]:
    manifest_abs = os.path.join(root_abs, ".agents", "workspace.json")
    try:
        with open(manifest_abs, "rb") as handle:
            manifest_sha = _sha256_bytes(handle.read())
    except OSError as exc:
        raise ConfigError("cannot read %s: %s" % (WORKSPACE_REL, exc))
    data: "OrderedDict[str, Any]" = OrderedDict()
    data["schema"] = 1
    data["kit_version"] = __version__
    data["manifest_sha256"] = manifest_sha
    data["members"] = [_member_lock_entry(member) for member in model.members]
    return dict(data)


def _workspace_lock_text(root_abs: str, model) -> str:
    return dump_json(_workspace_lock_data(root_abs, model))


def _workspace_lock_invalid(detail: str) -> List[Finding]:
    return [Finding("WORKSPACE_LOCK_INVALID", "error", WORKSPACE_LOCK_REL, detail)]


def _workspace_lock_findings(root_abs: str, model) -> List[Finding]:
    lock_abs = os.path.join(root_abs, *WORKSPACE_LOCK_REL.split("/"))
    if not os.path.lexists(lock_abs):
        return []
    if os.path.islink(lock_abs) or not os.path.isfile(lock_abs):
        return _workspace_lock_invalid("workspace lock must be a regular file")
    try:
        with open(lock_abs, "rb") as handle:
            raw = handle.read()
        data = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        return _workspace_lock_invalid("cannot read workspace lock: %s" % exc)
    if not isinstance(data, dict):
        return _workspace_lock_invalid("workspace lock must contain a JSON object")
    schema = data.get("schema")
    if not isinstance(schema, int) or isinstance(schema, bool) or schema != 1:
        return _workspace_lock_invalid("unsupported workspace lock schema: %r" % (schema,))
    if not isinstance(data.get("kit_version"), str):
        return _workspace_lock_invalid("workspace lock kit_version must be a string")
    manifest_sha = data.get("manifest_sha256")
    if not isinstance(manifest_sha, str) or not SHA256_RE.match(manifest_sha):
        return _workspace_lock_invalid("workspace lock manifest_sha256 must be a sha256 hex string")
    members = data.get("members")
    if not isinstance(members, list) or not members:
        return _workspace_lock_invalid("workspace lock members must be a non-empty list")
    parsed: List[Dict[str, Any]] = []
    seen_ids = set()
    seen_paths = set()
    for index, item in enumerate(members):
        if not isinstance(item, dict):
            return _workspace_lock_invalid("workspace lock member #%d must be an object" % index)
        member_id = item.get("id")
        member_path = item.get("path")
        lock_path = item.get("lock_path")
        lock_present = item.get("lock_present")
        lock_sha = item.get("lock_sha256")
        kit_version = item.get("kit_version")
        if not isinstance(member_id, str) or not member_id:
            return _workspace_lock_invalid("workspace lock member #%d has invalid id" % index)
        if not isinstance(member_path, str) or not member_path:
            return _workspace_lock_invalid("workspace lock member %s has invalid path" % member_id)
        if not isinstance(lock_path, str) or not lock_path:
            return _workspace_lock_invalid("workspace lock member %s has invalid lock_path" % member_id)
        if not isinstance(lock_present, bool):
            return _workspace_lock_invalid("workspace lock member %s lock_present must be a boolean" % member_id)
        if lock_sha is not None and (not isinstance(lock_sha, str) or not SHA256_RE.match(lock_sha)):
            return _workspace_lock_invalid("workspace lock member %s lock_sha256 must be a sha256 hex string or null" % member_id)
        if not isinstance(kit_version, str):
            return _workspace_lock_invalid("workspace lock member %s kit_version must be a string" % member_id)
        if member_id in seen_ids:
            return _workspace_lock_invalid("workspace lock has duplicate member id: %s" % member_id)
        if member_path in seen_paths:
            return _workspace_lock_invalid("workspace lock has duplicate member path: %s" % member_path)
        seen_ids.add(member_id)
        seen_paths.add(member_path)
        parsed.append(item)

    findings: List[Finding] = []
    try:
        with open(os.path.join(root_abs, ".agents", "workspace.json"), "rb") as handle:
            actual_manifest_sha = _sha256_bytes(handle.read())
    except OSError as exc:
        return _workspace_lock_invalid("cannot read %s: %s" % (WORKSPACE_REL, exc))
    if manifest_sha != actual_manifest_sha:
        findings.append(
            Finding(
                "WORKSPACE_LOCK_STALE",
                "error",
                WORKSPACE_LOCK_REL,
                "workspace manifest changed since workspace.lock was recorded; run agents-kit workspace lock --write",
            )
        )
    expected_members = [(member.id, member.path, _member_kit_lock_rel(member.path)) for member in model.members]
    recorded_members = [(item["id"], item["path"], item["lock_path"]) for item in parsed]
    if recorded_members != expected_members:
        findings.append(
            Finding(
                "WORKSPACE_LOCK_STALE",
                "error",
                WORKSPACE_LOCK_REL,
                "workspace members changed since workspace.lock was recorded; run agents-kit workspace lock --write",
            )
        )
        return findings
    for item in parsed:
        member = model.by_id.get(item["id"])
        if member is None:
            continue
        try:
            actual = _member_lock_entry(member)
        except ConfigError:
            # Member lock validity is reported by the workspace member lock check.
            continue
        changed = []
        for key in ("lock_path", "lock_present", "lock_sha256", "kit_version"):
            if item.get(key) != actual.get(key):
                changed.append(key)
        if changed:
            findings.append(
                Finding(
                    "WORKSPACE_LOCK_DRIFT",
                    "error",
                    actual["lock_path"],
                    "member %s kit.lock state differs from workspace.lock (%s); run agents-kit workspace lock --write or workspace upgrade"
                    % (member.id, ", ".join(changed)),
                )
            )
    return findings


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
        return [Finding("MEMORY_CONFIG_INVALID", "error", ".agents/targets.json", str(exc))]
    resolved = resolve_servers(catalog, mcp_config, root_abs)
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
        findings.extend(
            marker_findings(
                root_abs,
                skills,
                memories,
                memory=root_config.memory if root_config is not None else None,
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
    mcp_files = {
        MCP_PROJECT_REL: render_mcp_json(resolved, mcp_config.launcher),
        opencode_rel: render_opencode_target(
            root_abs, opencode_rel, resolved, mcp_config.launcher, mcp_format=mcp_format
        ),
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
    root_forbidden_paths = list(root_config.forbidden_paths)
    if prune and stale_entries:
        validate_stale_entries(root_abs, stale_entries, root_forbidden_paths)
    written = apply_plan(root_abs, plan, forbidden_paths=root_forbidden_paths, dry_run=bool(dry_run))
    pruned: List[str] = []
    if prune and not dry_run:
        pruned = prune_stale_entries(root_abs, stale_entries, root_forbidden_paths)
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


def workspace_lock(
    repo: str,
    tr: Translator,
    write: bool = False,
) -> Dict[str, Any]:
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    model = validate_workspace(root_abs)
    if model.has_errors():
        detail = "; ".join(f.message for f in model.findings if f.severity == "error")
        raise ConfigError(tr.t("err.workspace_invalid", detail=detail))
    try:
        lock_data = _workspace_lock_data(root_abs, model)
    except ConfigError as exc:
        raise ConfigError(tr.t("err.workspace_lock_member_invalid", detail=str(exc)))
    plan = RenderPlan(
        files=[
            PlannedFile(
                WORKSPACE_LOCK_REL,
                dump_json(lock_data),
                source="workspace-lock",
            )
        ]
    )
    forbidden = _root_forbidden_paths(root_abs)
    if write:
        written = apply_plan(root_abs, plan, forbidden_paths=forbidden, dry_run=False)
        would_write: List[str] = []
    else:
        would_write = apply_plan(root_abs, plan, forbidden_paths=forbidden, dry_run=True)
        written = []
    return {
        "repo": root_abs,
        "lock_path": WORKSPACE_LOCK_REL,
        "write": bool(write),
        "kit_version": lock_data["kit_version"],
        "manifest_sha256": lock_data["manifest_sha256"],
        "members": lock_data["members"],
        "would_write": would_write,
        "written": written,
    }


def _workspace_upgrade_validate_version(tr: Translator, to_version: Optional[str]):
    raw_target = "" if to_version is None else str(to_version).strip()
    target_version = raw_target or __version__
    if not VERSION_RE.match(target_version):
        raise ConfigError(tr.t("err.upgrade_version_invalid", version=raw_target or target_version))
    if target_version != __version__:
        raise ConfigError(
            tr.t("err.upgrade_version_mismatch", target=target_version, running=__version__)
        )
    return target_version


def _workspace_upgrade_plan(
    repo: str,
    tr: Translator,
    to_version: Optional[str] = None,
    dev_mode: bool = False,
):
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    target_version = _workspace_upgrade_validate_version(tr, to_version)
    model = validate_workspace(root_abs)
    if model.has_errors():
        detail = "; ".join(f.message for f in model.findings if f.severity == "error")
        raise ConfigError(tr.t("err.workspace_invalid", detail=detail))
    aggregate = aggregate_files(model)
    aggregate_errors = [f for f in aggregate.findings if f.severity == "error"]
    if aggregate_errors:
        raise ConfigError(tr.t("err.workspace_invalid", detail="; ".join(f.message for f in aggregate_errors)))
    _mcp_config, mcp_findings = aggregate_mcp(model)
    mcp_errors = [f for f in mcp_findings if f.severity == "error"]
    if mcp_errors:
        raise ConfigError(tr.t("err.workspace_invalid", detail="; ".join(f.message for f in mcp_errors)))

    members_out: List[Dict[str, Any]] = []
    contexts: List[Any] = []
    actions: List[Dict[str, Any]] = []
    conflicts: List[Dict[str, Any]] = []
    unavailable: List[str] = []
    skipped: List[Dict[str, Any]] = []
    blocked: List[Dict[str, Any]] = []
    counts = {name: 0 for name in ACTION_ORDER}
    ok = True
    sync_after = False
    for member in model.members:
        targets_abs = os.path.join(member.abs_path, ".agents", "targets.json")
        lock_abs = os.path.join(member.abs_path, ".agents", "kit.lock")
        has_targets = os.path.isfile(targets_abs) and not os.path.islink(targets_abs)
        has_lock = os.path.isfile(lock_abs) and not os.path.islink(lock_abs)
        if not has_targets and not has_lock:
            item = {"id": member.id, "path": member.path, "reason": "not initialized for kit upgrade (no targets.json/kit.lock)"}
            skipped.append(item)
            members_out.append(
                {
                    "id": member.id,
                    "path": member.path,
                    "status": "skipped",
                    "ok": True,
                    "reason": item["reason"],
                    "actions": [],
                    "counts": {name: 0 for name in ACTION_ORDER},
                    "conflicts": [],
                    "unavailable_packs": [],
                    "sync_after_apply": False,
                }
            )
            continue
        if has_targets != has_lock:
            reason = (
                "member kit.lock is missing; run agents-kit packs install to record a baseline"
                if has_targets
                else "member targets.json is missing but kit.lock exists"
            )
            item = {"id": member.id, "path": member.path, "reason": reason}
            blocked.append(item)
            ok = False
            members_out.append(
                {
                    "id": member.id,
                    "path": member.path,
                    "status": "blocked",
                    "ok": False,
                    "reason": reason,
                    "actions": [],
                    "counts": {name: 0 for name in ACTION_ORDER},
                    "conflicts": [],
                    "unavailable_packs": [],
                    "sync_after_apply": False,
                }
            )
            continue
        member_plan, member_ctx = _build_plan(
            member.abs_path,
            tr,
            to_version=target_version,
            dev_mode=dev_mode,
        )
        contexts.append((member, member_plan, member_ctx))
        member_out = dict(member_plan)
        member_out["id"] = member.id
        member_out["path"] = member.path
        member_out["status"] = "planned"
        members_out.append(member_out)
        if not member_plan["ok"]:
            ok = False
        if member_plan.get("sync_after_apply"):
            sync_after = True
        for name in ACTION_ORDER:
            counts[name] = counts.get(name, 0) + int(member_plan["counts"].get(name, 0))
        for action in member_plan["actions"]:
            item = dict(action)
            item["member"] = member.id
            item["member_path"] = member.path
            item["member_relative_path"] = action["path"]
            item["path"] = _member_display(member.path, action["path"])
            actions.append(item)
        for conflict in member_plan["conflicts"]:
            item = dict(conflict)
            item["member"] = member.id
            item["member_path"] = member.path
            item["member_relative_path"] = conflict["path"]
            item["path"] = _member_display(member.path, conflict["path"])
            conflicts.append(item)
        for pack_id in member_plan.get("unavailable_packs") or []:
            if pack_id not in unavailable:
                unavailable.append(pack_id)
    actions.sort(key=lambda item: (item["path"], item["action"]))
    conflicts.sort(key=lambda item: item["path"])
    unavailable.sort()
    result = {
        "schema": 1,
        "dry_run": True,
        "repo": root_abs,
        "manifest": WORKSPACE_REL,
        "workspace_lock_path": WORKSPACE_LOCK_REL,
        "tool_version": __version__,
        "target_version": target_version,
        "dev_mode": bool(dev_mode),
        "ok": ok,
        "members": members_out,
        "skipped": skipped,
        "blocked": blocked,
        "actions": actions,
        "counts": counts,
        "conflicts": conflicts,
        "unavailable_packs": unavailable,
        "sync_after_apply": sync_after,
    }
    return result, contexts, model


def plan_workspace_upgrade(
    repo: str,
    tr: Translator,
    to_version: Optional[str] = None,
    dev_mode: bool = False,
) -> Dict[str, Any]:
    plan, _contexts, _model = _workspace_upgrade_plan(
        repo, tr, to_version=to_version, dev_mode=dev_mode
    )
    return plan


def _workspace_upgrade_result_base(plan: Dict[str, Any], mode: str) -> Dict[str, Any]:
    result = dict(plan)
    result["mode"] = mode
    result["dry_run"] = False
    result["applied"] = False
    result["written"] = []
    result["deleted"] = []
    result["workspace_lock_updated"] = False
    result["members"] = [
        dict(item, dry_run=False) if isinstance(item, dict) else item
        for item in result.get("members") or []
    ]
    return result


def apply_workspace_upgrade(
    repo: str,
    tr: Translator,
    to_version: Optional[str] = None,
    dev_mode: bool = False,
) -> Dict[str, Any]:
    if dev_mode:
        raise ConfigError(tr.t("err.upgrade_dev_refused"))
    plan, contexts, model = _workspace_upgrade_plan(
        repo, tr, to_version=to_version, dev_mode=False
    )
    result = _workspace_upgrade_result_base(plan, "apply")
    for member_out in result["members"]:
        if member_out.get("status") == "planned":
            member_out["applied"] = False
            member_out["written"] = []
            member_out["deleted"] = []
            member_out["lock_updated"] = False
            member_out["targets_updated"] = False
    if not plan["ok"]:
        return result
    repo_abs = plan["repo"]
    root_forbidden = _root_forbidden_paths(repo_abs)
    global_plan = RenderPlan()
    delete_entries: List[tuple] = []
    prepared_by_member: Dict[str, Dict[str, Any]] = {}
    for member, member_plan, member_ctx in contexts:
        prepared = _prepare_apply(member_plan, member_ctx)
        prepared_by_member[member.id] = prepared
        member_forbidden = prepared["forbidden"]
        for item in prepared["write_plan"].files:
            check_write_target(member.abs_path, item.path, member_forbidden)
            global_plan.files.append(
                PlannedFile(
                    _member_display(member.path, item.path),
                    item.content,
                    policy=item.policy,
                    source=item.source,
                    mode=item.mode,
                )
            )
        for dest in prepared["delete_paths"]:
            check_write_target(member.abs_path, dest, member_forbidden)
            delete_entries.append((member, _member_display(member.path, dest)))
    delete_entries.sort(key=lambda pair: pair[1])
    for _member, ws_dest in delete_entries:
        check_write_target(repo_abs, ws_dest, root_forbidden)
    check_write_target(repo_abs, WORKSPACE_LOCK_REL, root_forbidden)

    txn = ApplyTransaction(repo_abs)
    try:
        txn.prepare(
            [item.path for item in global_plan.files]
            + [ws_dest for _member, ws_dest in delete_entries]
            + [WORKSPACE_LOCK_REL]
        )
        written = apply_plan(
            repo_abs, global_plan, forbidden_paths=root_forbidden, dry_run=False, transaction=txn
        )
        deleted: List[str] = []
        for _member, ws_dest in delete_entries:
            target = check_write_target(repo_abs, ws_dest, root_forbidden)
            if os.path.islink(target) or not os.path.isfile(target):
                raise GuardError("refusing to delete non-regular file: %s" % ws_dest)
            try:
                txn.delete(ws_dest)
            except OSError as exc:
                raise ConfigError("cannot delete %s: %s" % (ws_dest, exc))
            deleted.append(ws_dest)
        lock_text = _workspace_lock_text(repo_abs, model)
        lock_plan = RenderPlan(
            files=[
                PlannedFile(WORKSPACE_LOCK_REL, lock_text, source="workspace-lock")
            ]
        )
        lock_written = apply_plan(
            repo_abs, lock_plan, forbidden_paths=root_forbidden, dry_run=False, transaction=txn
        )
    except BaseException as exc:
        errors = txn.rollback()
        if errors:
            raise OSError(
                "workspace upgrade apply failed: %s; rollback incomplete: %s"
                % (exc, "; ".join(errors))
            )
        raise
    txn.commit()
    result["applied"] = True
    result["written"] = list(written) + list(lock_written)
    result["deleted"] = deleted
    result["workspace_lock_updated"] = WORKSPACE_LOCK_REL in lock_written
    written_set = set(result["written"])
    deleted_set = set(result["deleted"])
    for member_out in result["members"]:
        if member_out.get("status") != "planned":
            continue
        member = model.by_id[member_out["id"]]
        prepared = prepared_by_member[member.id]
        planned_written = [
            (item.path, _member_display(member.path, item.path))
            for item in prepared["write_plan"].files
        ]
        planned_deleted = [
            (dest, _member_display(member.path, dest))
            for dest in prepared["delete_paths"]
        ]
        member_out["applied"] = True
        member_out["written"] = [
            member_rel for member_rel, ws_path in planned_written if ws_path in written_set
        ]
        member_out["deleted"] = [
            member_rel for member_rel, ws_path in planned_deleted if ws_path in deleted_set
        ]
        member_out["lock_updated"] = (
            _member_display(member.path, prepared["lock_rel"]) in written_set
        )
        member_out["targets_updated"] = (
            _member_display(member.path, prepared["targets_rel"]) in written_set
        )
    return result


def write_workspace_upgrade_rejects(
    repo: str,
    tr: Translator,
    to_version: Optional[str] = None,
    dev_mode: bool = False,
) -> Dict[str, Any]:
    if dev_mode:
        raise ConfigError(tr.t("err.upgrade_dev_refused"))
    plan, contexts, _model = _workspace_upgrade_plan(
        repo, tr, to_version=to_version, dev_mode=False
    )
    result = _workspace_upgrade_result_base(plan, "write-rejects")
    result["rejects"] = []
    result["rejects_skipped"] = []
    repo_abs = plan["repo"]
    global_plan = RenderPlan()
    rejects: List[Dict[str, str]] = []
    skipped: List[Dict[str, str]] = []
    for member, member_plan, member_ctx in contexts:
        reject_plan, reject_map, reject_skipped = _build_reject_plan(
            member.abs_path, member_plan, member_ctx
        )
        member_forbidden = list(member_ctx["targets_cfg"].forbidden_paths or [])
        for item in reject_plan.files:
            check_write_target(member.abs_path, item.path, member_forbidden)
            global_plan.files.append(
                PlannedFile(
                    _member_display(member.path, item.path),
                    item.content,
                    policy=item.policy,
                    source=item.source,
                    mode=item.mode,
                )
            )
        for item in reject_map:
            rejects.append(
                {
                    "member": member.id,
                    "member_path": member.path,
                    "path": _member_display(member.path, item["path"]),
                    "reject_path": _member_display(member.path, item["reject_path"]),
                }
            )
        for item in reject_skipped:
            skipped.append(
                {
                    "member": member.id,
                    "member_path": member.path,
                    "path": _member_display(member.path, item["path"]),
                    "reason": item["reason"],
                }
            )
    written = apply_plan(
        repo_abs,
        global_plan,
        forbidden_paths=_root_forbidden_paths(repo_abs),
        dry_run=False,
    )
    result["written"] = written
    result["rejects"] = rejects
    result["rejects_skipped"] = skipped
    return result


def _parse_memory_file_names(value: Optional[str], tr: Translator) -> List[str]:
    if value is None or not str(value).strip():
        raise ConfigError(tr.t("err.workspace_memory_files_required"))
    names: List[str] = []
    for part in str(value).split(","):
        item = part.strip()
        if not item:
            continue
        if "/" in item or "\\" in item or ":" in item or item in (".", ".."):
            raise ConfigError(tr.t("err.workspace_memory_file_invalid", value=item))
        if not item.endswith(".md"):
            item += ".md"
        if item == ".md" or item.startswith(".") or not re.match(r"^[A-Za-z0-9][A-Za-z0-9_.-]*\.md$", item):
            raise ConfigError(tr.t("err.workspace_memory_file_invalid", value=item))
        if item not in names:
            names.append(item)
    if not names:
        raise ConfigError(tr.t("err.workspace_memory_files_required"))
    return names


def _member_memory_rel(member, name: str) -> str:
    prefix = "" if member.path == "." else member.path.rstrip("/") + "/"
    return prefix + ".agents/memorys/" + name


def _merge_memory_text(existing: str, source: str) -> str:
    if source in existing:
        return existing
    if not existing:
        return source
    if existing.endswith("\n\n"):
        separator = ""
    elif existing.endswith("\n"):
        separator = "\n"
    else:
        separator = "\n\n"
    merged = existing + separator + source
    if not merged.endswith("\n"):
        merged += "\n"
    return merged


def workspace_promote_memory(
    repo: str,
    tr: Translator,
    source_member: Optional[str],
    target_member: Optional[str],
    files: Optional[str],
    mode: str = "merge",
    force: bool = False,
    write: bool = False,
    show_diff: bool = False,
) -> Dict[str, Any]:
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    if not source_member or not target_member:
        raise ConfigError(tr.t("err.workspace_memory_members_required"))
    mode_value = str(mode or "merge").strip().lower()
    if mode_value not in ("merge", "copy"):
        raise ConfigError(tr.t("err.workspace_memory_mode_invalid", value=mode))
    model = validate_workspace(root_abs)
    if model.has_errors():
        detail = "; ".join(f.message for f in model.findings if f.severity == "error")
        raise ConfigError(tr.t("err.workspace_invalid", detail=detail))
    source = model.by_id.get(str(source_member))
    if source is None:
        raise ConfigError(tr.t("err.workspace_unknown_node", node=source_member))
    target = model.by_id.get(str(target_member))
    if target is None:
        raise ConfigError(tr.t("err.workspace_unknown_node", node=target_member))
    if source.id == target.id:
        raise ConfigError(tr.t("err.workspace_memory_same_member", node=source.id))
    names = _parse_memory_file_names(files, tr)
    root_forbidden = _root_forbidden_paths(root_abs)
    target_forbidden: List[str] = []
    target_targets = os.path.join(target.abs_path, ".agents", "targets.json")
    if os.path.isfile(target_targets):
        target_config, _, _ = load_targets_from_path(target_targets)
        target_forbidden = list(target_config.forbidden_paths or [])
    entries: List[Dict[str, Any]] = []
    conflicts: List[Dict[str, Any]] = []
    plan_files: List[PlannedFile] = []
    counts = {"create": 0, "update": 0, "unchanged": 0, "conflict": 0}
    for name in names:
        member_memory_rel = ".agents/memorys/" + name
        source_rel = _member_memory_rel(source, name)
        target_rel = _member_memory_rel(target, name)
        source_abs = os.path.join(source.abs_path, ".agents", "memorys", name)
        if os.path.islink(source_abs) or not os.path.isfile(source_abs):
            raise ConfigError(tr.t("err.workspace_memory_source_missing", path=source_rel))
        try:
            with open(source_abs, "rb") as handle:
                source_text = handle.read().decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise ConfigError(
                tr.t("err.workspace_memory_source_read", path=source_rel, detail=str(exc))
            )
        if not source_text.strip():
            raise ConfigError(tr.t("err.workspace_memory_source_empty", path=source_rel))
        if is_forbidden(member_memory_rel, target_forbidden):
            raise ConfigError(tr.t("err.workspace_memory_forbidden", path=target_rel))
        check_write_target(root_abs, target_rel, root_forbidden)
        target_abs = os.path.join(target.abs_path, ".agents", "memorys", name)
        if os.path.islink(target_abs) or (os.path.lexists(target_abs) and not os.path.isfile(target_abs)):
            entry = {
                "name": name,
                "source_path": source_rel,
                "target_path": target_rel,
                "action": "conflict",
                "reason": "target memory path is not a regular file",
            }
            entries.append(entry)
            conflicts.append(
                {"name": name, "path": target_rel, "reason": entry["reason"]}
            )
            counts["conflict"] += 1
            continue
        existing_text: Optional[str] = None
        if os.path.isfile(target_abs):
            try:
                with open(target_abs, "rb") as handle:
                    existing_text = handle.read().decode("utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                entry = {
                    "name": name,
                    "source_path": source_rel,
                    "target_path": target_rel,
                    "action": "conflict",
                    "reason": "target memory file is not readable UTF-8 text: %s" % exc,
                }
                entries.append(entry)
                conflicts.append(
                    {"name": name, "path": target_rel, "reason": entry["reason"]}
                )
                counts["conflict"] += 1
                continue
        action = "unchanged"
        new_text = existing_text
        reason = ""
        if mode_value == "copy":
            if existing_text is None:
                action = "create"
                new_text = source_text
            elif existing_text == source_text:
                action = "unchanged"
                new_text = existing_text
            elif force:
                action = "update"
                new_text = source_text
            else:
                action = "conflict"
                reason = "target memory file differs; use --force to overwrite in copy mode"
        else:
            if existing_text is None:
                action = "create"
                new_text = source_text
            elif source_text in existing_text:
                action = "unchanged"
                new_text = existing_text
            else:
                action = "update"
                new_text = _merge_memory_text(existing_text, source_text)
        entry: Dict[str, Any] = {
            "name": name,
            "source_path": source_rel,
            "target_path": target_rel,
            "action": action,
        }
        if reason:
            entry["reason"] = reason
        entries.append(entry)
        counts[action] = counts.get(action, 0) + 1
        if action == "conflict":
            conflicts.append({"name": name, "path": target_rel, "reason": reason})
        elif action in ("create", "update") and new_text is not None:
            plan_files.append(
                PlannedFile(target_rel, new_text, source="workspace-memory-promote")
            )
    ok = not conflicts
    plan = RenderPlan(files=plan_files if ok else [])
    diff_text = plan_diff(root_abs, plan) if show_diff and ok and plan.files else ""
    would_write: List[str] = []
    written: List[str] = []
    if ok:
        would_write = [item.path for item in plan.files]
        if write and plan.files:
            written = apply_plan(
                root_abs,
                plan,
                forbidden_paths=root_forbidden,
                dry_run=False,
            )
            would_write = []
    return {
        "repo": root_abs,
        "from": source.id,
        "to": target.id,
        "mode": mode_value,
        "force": bool(force),
        "write": bool(write),
        "ok": ok,
        "applied": bool(write and ok),
        "files": entries,
        "counts": counts,
        "conflicts": conflicts,
        "diff": diff_text,
        "would_write": would_write,
        "written": written,
    }
