"""Workspace lock ledger and workspace-wide upgrade commands."""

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

from .common import _member_display, _root_forbidden_paths


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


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
    entry["lock_sha256"] = sha256_bytes(data)
    entry["kit_version"] = str(lock.kit_version or "") if lock is not None else ""
    return dict(entry)


def _workspace_lock_data(root_abs: str, model) -> Dict[str, Any]:
    manifest_abs = os.path.join(root_abs, ".agents", "workspace.json")
    try:
        with open(manifest_abs, "rb") as handle:
            manifest_sha = sha256_bytes(handle.read())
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
            actual_manifest_sha = sha256_bytes(handle.read())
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


def _workspace_upgrade_plan(
    repo: str,
    tr: Translator,
    to_version: Optional[str] = None,
    dev_mode: bool = False,
):
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    target_version = validate_upgrade_version(tr, to_version)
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
        member_plan, member_ctx = build_upgrade_plan(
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
        prepared = prepare_upgrade_apply(member_plan, member_ctx)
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
        reject_plan, reject_map, reject_skipped = build_upgrade_reject_plan(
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

