"""Upgrade planning, apply and opt-in reject candidates for kit-managed files."""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional

from .. import __version__
from ..config import ConfigError, LOCK_REL, find_targets_path, load_lock, load_targets_from_path, validate_pack_lock_path
from ..fsutil import sha256_bytes
from ..guard import GuardError, check_write_target
from ..i18n import Translator
from ..kit_templates import kit_template_targets
from ..layout import path_within
from ..mcp import dump_json
from ..model import PlannedFile, RenderPlan
from ..plan import apply_plan
from ..transaction import ApplyTransaction
from ..pack_catalog import load_pack_source_files

VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")
ACTION_ORDER = ("unchanged", "create", "update", "delete", "preserve_override", "conflict")


def _entry(
    path: str,
    action: str,
    *,
    pack: str = "",
    reason: str = "",
    old_sha: str = "",
    local_sha: str = "",
    new_sha: str = "",
    local_mode: Optional[int] = None,
    new_mode: Optional[int] = None,
    overridden: Optional[bool] = None,
    upstream_changed: Optional[bool] = None,
    source: str = "",
) -> Dict[str, Any]:
    item: Dict[str, Any] = {"path": path, "action": action}
    if pack:
        item["pack"] = pack
    if source:
        item["source"] = source
    if reason:
        item["reason"] = reason
    if old_sha:
        item["old_sha256"] = old_sha
    if local_sha:
        item["local_sha256"] = local_sha
    if new_sha:
        item["new_sha256"] = new_sha
    if local_mode is not None:
        item["local_mode"] = int(local_mode) & 0o777
    if new_mode is not None:
        item["new_mode"] = int(new_mode) & 0o777
    if overridden is not None:
        item["overridden"] = bool(overridden)
    if upstream_changed is not None:
        item["upstream_changed"] = bool(upstream_changed)
    return item


def _local_state(repo_abs: str, rel_path: str) -> Dict[str, Any]:
    full = os.path.join(repo_abs, *rel_path.split("/"))
    if not os.path.lexists(full):
        return {"kind": "missing"}
    if os.path.islink(full):
        return {"kind": "symlink"}
    if os.path.isdir(full):
        return {"kind": "directory"}
    real = os.path.realpath(full)
    if not path_within(real, os.path.realpath(repo_abs)):
        return {"kind": "escape"}
    if not os.path.isfile(full):
        return {"kind": "other"}
    try:
        with open(full, "rb") as handle:
            data = handle.read()
        mode = os.stat(full).st_mode & 0o777
    except OSError as exc:
        return {"kind": "unreadable", "detail": str(exc)}
    return {"kind": "file", "sha256": sha256_bytes(data), "mode": mode}


def _mode_mismatch(local: Dict[str, Any], expected_mode: Optional[int]) -> bool:
    if expected_mode is None or os.name == "nt":
        return False
    return local.get("mode") is not None and int(local.get("mode")) != (int(expected_mode) & 0o777)


def _local_conflict_reason(local: Dict[str, Any]) -> Optional[str]:
    if local["kind"] in ("file", "missing"):
        return None
    return {
        "symlink": "target is a symlink (not overwritable)",
        "directory": "target is a directory (not overwritable)",
        "escape": "target path escapes the repository",
        "unreadable": "target file is unreadable%s"
        % (": " + local.get("detail", "") if local.get("detail") else ""),
    }.get(local["kind"], "target is not a regular file")


def validate_upgrade_version(tr: Translator, to_version: Optional[str] = None) -> str:
    """Validate and return the requested target version (must match the running kit)."""
    raw_target = "" if to_version is None else str(to_version).strip()
    target_version = raw_target or __version__
    if not VERSION_RE.match(target_version):
        raise ConfigError(tr.t("err.upgrade_version_invalid", version=raw_target or target_version))
    if target_version != __version__:
        raise ConfigError(
            tr.t("err.upgrade_version_mismatch", target=target_version, running=__version__)
        )
    return target_version


def _classify_existing_file(
    local: Dict[str, Any],
    old_sha: str,
    new_sha: str,
    new_mode: Optional[int] = None,
):
    if local["kind"] == "missing":
        return "conflict", "file is missing locally; restore it before upgrading"
    local_sha = str(local.get("sha256") or "")
    if local_sha == new_sha:
        if _mode_mismatch(local, new_mode):
            return "update", "local file mode differs from upstream"
        return "unchanged", ""
    if local_sha == old_sha:
        return "update", ""
    if old_sha == new_sha:
        return "unchanged", "local modification kept (upstream unchanged)"
    return "conflict", "local modification and upstream change since lock baseline"


def _plan_template_files(
    repo_abs: str,
    lock_files: Dict[str, Any],
    desired: Dict[str, Dict[str, Any]],
    old_files: Dict[str, Dict[str, Any]],
    actions: List[Dict[str, Any]],
) -> Dict[str, Dict[str, Any]]:
    """Plan generic kit-managed template entries from lock.files (fail-closed)."""
    generic_desired: Dict[str, Dict[str, Any]] = {}
    template_targets = kit_template_targets()
    for rel_path, expected in sorted((lock_files or {}).items()):
        old_sha = str(expected)
        if rel_path in desired or rel_path in old_files:
            actions.append(
                _entry(
                    rel_path,
                    "conflict",
                    source="template",
                    reason="path is managed by both lock.files and the pack ledger",
                    old_sha=old_sha,
                )
            )
            continue
        target = template_targets.get(rel_path)
        if target is None:
            actions.append(
                _entry(
                    rel_path,
                    "conflict",
                    source="template",
                    reason="lock.files entry has no template target mapping in the running kit",
                    old_sha=old_sha,
                )
            )
            continue
        content = target.get("content", "")
        content_bytes = content if isinstance(content, bytes) else str(content).encode("utf-8")
        new_sha = sha256_bytes(content_bytes)
        generic_desired[rel_path] = {
            "sha256": new_sha,
            "content": content_bytes,
            "mode": target.get("mode"),
            "template": str(target.get("template") or rel_path),
        }
        local = _local_state(repo_abs, rel_path)
        conflict_reason = _local_conflict_reason(local)
        if conflict_reason is not None:
            actions.append(
                _entry(
                    rel_path,
                    "conflict",
                    source="template",
                    reason=conflict_reason,
                    old_sha=old_sha,
                    new_sha=new_sha,
                )
            )
            continue
        local_sha = str(local.get("sha256") or "")
        local_mode = local.get("mode") if local["kind"] == "file" else None
        expected_mode = target.get("mode")
        action, reason = _classify_existing_file(local, old_sha, new_sha, expected_mode)
        actions.append(
            _entry(
                rel_path,
                action,
                source="template",
                reason=reason,
                old_sha=old_sha,
                local_sha=local_sha,
                new_sha=new_sha,
                local_mode=local_mode,
                new_mode=expected_mode,
            )
        )
    return generic_desired


def build_upgrade_plan(
    repo: str,
    tr: Translator,
    to_version: Optional[str] = None,
    dev_mode: bool = False,
):
    """Build (plan, context); context carries data needed for apply/rejects."""
    repo_abs = os.path.abspath(repo)
    if not os.path.isdir(repo_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=repo_abs))
    target_version = validate_upgrade_version(tr, to_version)
    targets_path = find_targets_path(repo_abs)
    if targets_path is None:
        raise ConfigError(tr.t("err.upgrade_uninitialized", repo=repo_abs))
    targets_cfg, targets_file, _legacy = load_targets_from_path(targets_path)
    lock = load_lock(repo_abs)
    if lock is None:
        raise ConfigError(tr.t("err.upgrade_lock_missing", repo=repo_abs))

    packs_data = lock.packs or {}
    selected = [str(item) for item in (packs_data.get("selected") or [])]
    old_files = {
        str(path): dict(record)
        for path, record in ((packs_data.get("files") or {}).items())
        if isinstance(record, dict)
    }
    sources = load_pack_source_files(selected)
    unavailable_packs = [pack_id for pack_id in selected if pack_id not in sources]

    desired: Dict[str, Dict[str, Any]] = {}
    collisions: Dict[str, str] = {}
    for pack_id in selected:
        if pack_id not in sources:
            continue
        for dest, info in sources[pack_id].items():
            if dest in desired and desired[dest]["pack"] != pack_id:
                collisions[dest] = "pack file destination collision between %s and %s" % (
                    desired[dest]["pack"],
                    pack_id,
                )
                continue
            desired[dest] = {
                "pack": pack_id,
                "sha256": str(info.get("sha256") or ""),
                "content": info.get("content", b""),
                "mode": info.get("mode"),
                "source": str(info.get("source") or ""),
            }

    template_paths = set(lock.files or {})
    overlap_paths = template_paths & (set(old_files) | set(desired))
    actions: List[Dict[str, Any]] = []
    for dest in sorted(set(old_files) | set(desired)):
        if dest in overlap_paths:
            # _plan_template_files emits the single conflict for mixed ownership.
            continue
        old = old_files.get(dest) or {}
        new = desired.get(dest)
        old_sha = str(old.get("sha256") or "")
        old_pack = str(old.get("pack") or "")
        overridden = old.get("overridden") is True
        new_sha = str(new.get("sha256") or "") if new else ""
        new_pack = str(new.get("pack") or "") if new else ""
        new_mode = new.get("mode") if new else None
        pack_name = new_pack or old_pack
        if dest in collisions:
            actions.append(_entry(dest, "conflict", pack=pack_name, reason=collisions[dest], old_sha=old_sha, new_sha=new_sha, overridden=overridden if old else None))
            continue
        if old_pack and old_pack not in sources:
            actions.append(
                _entry(
                    dest,
                    "conflict",
                    pack=old_pack,
                    reason="pack source unavailable in current kit",
                    old_sha=old_sha,
                    new_sha=new_sha,
                    overridden=overridden,
                )
            )
            continue
        if old_pack and new_pack and old_pack != new_pack:
            actions.append(
                _entry(
                    dest,
                    "conflict",
                    pack=pack_name,
                    reason="pack ownership changed from %s to %s" % (old_pack, new_pack),
                    old_sha=old_sha,
                    new_sha=new_sha,
                    overridden=overridden,
                )
            )
            continue

        local = _local_state(repo_abs, dest)
        conflict_reason = _local_conflict_reason(local)
        if conflict_reason is not None:
            actions.append(
                _entry(
                    dest,
                    "conflict",
                    pack=pack_name,
                    reason=conflict_reason,
                    old_sha=old_sha,
                    new_sha=new_sha,
                    overridden=overridden if old else None,
                )
            )
            continue
        local_sha = str(local.get("sha256") or "")
        local_mode = local.get("mode") if local["kind"] == "file" else None

        if not old:
            if local["kind"] == "missing":
                actions.append(
                    _entry(dest, "create", pack=new_pack, new_sha=new_sha, new_mode=new_mode)
                )
            elif local_sha == new_sha:
                if _mode_mismatch(local, new_mode):
                    actions.append(
                        _entry(
                            dest,
                            "update",
                            pack=new_pack,
                            reason="local file mode differs from upstream",
                            local_sha=local_sha,
                            new_sha=new_sha,
                            local_mode=local_mode,
                            new_mode=new_mode,
                        )
                    )
                else:
                    actions.append(
                        _entry(
                            dest,
                            "unchanged",
                            pack=new_pack,
                            local_sha=local_sha,
                            new_sha=new_sha,
                            local_mode=local_mode,
                            new_mode=new_mode,
                        )
                    )
            else:
                actions.append(
                    _entry(
                        dest,
                        "conflict",
                        pack=new_pack,
                        reason="existing file is not in kit.lock and differs from target pack file",
                        local_sha=local_sha,
                        new_sha=new_sha,
                        local_mode=local_mode,
                        new_mode=new_mode,
                    )
                )
            continue

        if new is None:
            if local["kind"] == "missing":
                actions.append(_entry(dest, "unchanged", pack=old_pack, old_sha=old_sha, overridden=overridden or None))
            elif overridden:
                actions.append(
                    _entry(
                        dest,
                        "preserve_override",
                        pack=old_pack,
                        reason="upstream file removed; local override preserved",
                        old_sha=old_sha,
                        local_sha=local_sha,
                        local_mode=local_mode,
                        overridden=True,
                        upstream_changed=True,
                    )
                )
            elif local_sha == old_sha:
                actions.append(
                    _entry(
                        dest,
                        "delete",
                        pack=old_pack,
                        old_sha=old_sha,
                        local_sha=local_sha,
                        local_mode=local_mode,
                    )
                )
            else:
                actions.append(
                    _entry(
                        dest,
                        "conflict",
                        pack=old_pack,
                        reason="local modification conflicts with upstream removal",
                        old_sha=old_sha,
                        local_sha=local_sha,
                        local_mode=local_mode,
                    )
                )
            continue

        if overridden:
            if local["kind"] == "missing":
                actions.append(
                    _entry(
                        dest,
                        "conflict",
                        pack=old_pack,
                        reason="recorded override file is missing locally",
                        old_sha=old_sha,
                        new_sha=new_sha,
                        new_mode=new_mode,
                        overridden=True,
                    )
                )
            else:
                actions.append(
                    _entry(
                        dest,
                        "preserve_override",
                        pack=old_pack,
                        reason="recorded local override preserved",
                        old_sha=old_sha,
                        local_sha=local_sha,
                        new_sha=new_sha,
                        local_mode=local_mode,
                        new_mode=new_mode,
                        overridden=True,
                        upstream_changed=(old_sha != new_sha),
                    )
                )
            continue

        action, reason = _classify_existing_file(local, old_sha, new_sha, new_mode)
        actions.append(
            _entry(
                dest,
                action,
                pack=old_pack,
                reason=reason,
                old_sha=old_sha,
                local_sha=local_sha,
                new_sha=new_sha,
                local_mode=local_mode,
                new_mode=new_mode,
            )
        )

    # Generic kit-managed template entries in lock.files map to deterministic
    # targets from the running kit; unknown paths stay fail-closed.
    generic_desired = (
        _plan_template_files(repo_abs, lock.files, desired, old_files, actions)
        if lock.files
        else {}
    )

    actions.sort(key=lambda item: (item["path"], item["action"]))
    counts = {name: 0 for name in ACTION_ORDER}
    for item in actions:
        counts[item["action"]] = counts.get(item["action"], 0) + 1
    conflicts = [item for item in actions if item["action"] == "conflict"]
    ok = not conflicts and not unavailable_packs
    current_version = str(lock.kit_version or "")
    targets_version = str(targets_cfg.raw.get("kit_version") or "")
    version_updates = {
        "lock": current_version != target_version,
        "targets": targets_version != target_version,
    }
    sync_after_apply = bool(
        version_updates["lock"]
        or version_updates["targets"]
        or any(item["action"] in ("create", "update", "delete") for item in actions)
    )
    result = {
        "schema": 1,
        "dry_run": True,
        "repo": repo_abs,
        "targets_path": os.path.relpath(targets_file, repo_abs).replace(os.sep, "/"),
        "lock_path": LOCK_REL.replace(os.sep, "/"),
        "tool_version": __version__,
        "current_version": current_version,
        "targets_version": targets_version,
        "target_version": target_version,
        "version_updates": version_updates,
        "dev_mode": bool(dev_mode),
        "actions": actions,
        "counts": counts,
        "conflicts": conflicts,
        "unavailable_packs": unavailable_packs,
        "ok": ok,
        "sync_after_apply": sync_after_apply,
    }
    context = {
        "repo_abs": repo_abs,
        "targets_file": targets_file,
        "targets_rel": os.path.relpath(targets_file, repo_abs).replace(os.sep, "/"),
        "targets_cfg": targets_cfg,
        "lock": lock,
        "selected": selected,
        "sources": sources,
        "desired": desired,
        "generic_desired": generic_desired,
    }
    return result, context


def plan_upgrade(
    repo: str,
    tr: Translator,
    to_version: Optional[str] = None,
    dev_mode: bool = False,
) -> Dict[str, Any]:
    """Compute a fail-closed, read-only upgrade plan (no writes)."""
    plan, _context = build_upgrade_plan(repo, tr, to_version=to_version, dev_mode=dev_mode)
    return plan


def _write_result_base(plan: Dict[str, Any], mode: str) -> Dict[str, Any]:
    result = dict(plan)
    result["mode"] = mode
    result["dry_run"] = False
    result["applied"] = False
    result["written"] = []
    result["deleted"] = []
    return result


def prepare_upgrade_apply(plan: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    """Build the guarded RenderPlan/delete list for a clean upgrade plan."""
    repo_abs = context["repo_abs"]
    targets_cfg = context["targets_cfg"]
    lock = context["lock"]
    desired = context["desired"]
    generic_desired = context["generic_desired"]
    forbidden = list(targets_cfg.forbidden_paths or [])

    write_plan = RenderPlan()
    delete_paths: List[str] = []
    new_pack_files = {
        str(path): dict(record)
        for path, record in ((lock.packs or {}).get("files") or {}).items()
        if isinstance(record, dict)
    }
    new_lock_files = dict(lock.files or {})
    for item in plan["actions"]:
        dest = item["path"]
        action = item["action"]
        if item.get("source") == "template":
            info = generic_desired.get(dest)
            if action == "update" and info is not None:
                write_plan.files.append(
                    PlannedFile(
                        dest,
                        info["content"],
                        source="upgrade-template",
                        policy="replace",
                        mode=info.get("mode"),
                    )
                )
                new_lock_files[dest] = str(info["sha256"])
            elif action == "unchanged" and info is not None:
                new_lock_files[dest] = str(info["sha256"])
            continue
        if action in ("create", "update"):
            info = desired[dest]
            write_plan.files.append(
                PlannedFile(
                    dest,
                    info.get("content", b""),
                    source="upgrade",
                    policy="replace",
                    mode=info.get("mode"),
                )
            )
            new_pack_files[dest] = {
                "sha256": str(info.get("sha256") or ""),
                "pack": str(info.get("pack") or ""),
            }
        elif action == "preserve_override":
            info = desired.get(dest)
            if info is not None:
                new_pack_files[dest] = {
                    "sha256": str(info.get("sha256") or ""),
                    "pack": str(info.get("pack") or ""),
                    "overridden": True,
                }
            else:
                new_pack_files.pop(dest, None)
        elif action == "delete":
            delete_paths.append(dest)
            new_pack_files.pop(dest, None)
        elif action == "unchanged":
            info = desired.get(dest)
            if info is not None:
                existing = new_pack_files.get(dest) or {}
                record = {
                    "sha256": str(info.get("sha256") or ""),
                    "pack": str(info.get("pack") or ""),
                }
                if existing.get("overridden") is True:
                    record["overridden"] = True
                new_pack_files[dest] = record
            else:
                # Upstream removed the file and it is already missing locally:
                # drop the stale ledger entry instead of failing check afterward.
                new_pack_files.pop(dest, None)
    # Guard-check delete targets before any write (writes are guard-checked by apply_plan).
    for dest in sorted(delete_paths):
        validate_pack_lock_path(dest)
        target = check_write_target(repo_abs, dest, forbidden)
        if os.path.islink(target) or not os.path.isfile(target):
            raise GuardError("refusing to delete non-regular file: %s" % dest)

    # Update ledger and version metadata; writes are skipped when content is identical.
    selected_packs = list((lock.packs or {}).get("selected") or [])
    if selected_packs or new_pack_files:
        lock.packs = {
            "selected": selected_packs,
            "files": new_pack_files,
        }
    lock.files = new_lock_files
    if plan["version_updates"]["lock"]:
        lock.kit_version = plan["target_version"]
    lock_text = dump_json(lock.to_dict())
    lock_rel = LOCK_REL.replace(os.sep, "/")
    write_plan.files.append(PlannedFile(lock_rel, lock_text, source="upgrade", policy="replace"))
    targets_rel = context["targets_rel"]
    if plan["version_updates"]["targets"]:
        raw_targets = dict(targets_cfg.raw)
        raw_targets["kit_version"] = plan["target_version"]
        write_plan.files.append(
            PlannedFile(
                targets_rel,
                dump_json(raw_targets),
                source="upgrade",
                policy="replace",
            )
        )
    return {
        "write_plan": write_plan,
        "delete_paths": sorted(delete_paths),
        "lock_rel": lock_rel,
        "targets_rel": targets_rel,
        "forbidden": forbidden,
    }


def apply_upgrade(
    repo: str,
    tr: Translator,
    to_version: Optional[str] = None,
    dev_mode: bool = False,
) -> Dict[str, Any]:
    """Apply a clean upgrade plan atomically (fail closed on conflicts/dev)."""
    if dev_mode:
        raise ConfigError(tr.t("err.upgrade_dev_refused"))
    plan, context = build_upgrade_plan(repo, tr, to_version=to_version, dev_mode=False)
    result = _write_result_base(plan, "apply")
    result["lock_updated"] = False
    result["targets_updated"] = False
    if not plan["ok"]:
        return result
    repo_abs = context["repo_abs"]
    prepared = prepare_upgrade_apply(plan, context)
    write_plan = prepared["write_plan"]
    delete_paths = prepared["delete_paths"]
    forbidden = prepared["forbidden"]

    txn = ApplyTransaction(repo_abs)
    try:
        txn.prepare([item.path for item in write_plan.files] + list(delete_paths))
        written = apply_plan(
            repo_abs, write_plan, forbidden_paths=forbidden, dry_run=False, transaction=txn
        )
        deleted: List[str] = []
        for dest in delete_paths:
            target = check_write_target(repo_abs, dest, forbidden)
            if os.path.islink(target) or not os.path.isfile(target):
                raise GuardError("refusing to delete non-regular file: %s" % dest)
            try:
                txn.delete(dest)
            except OSError as exc:
                raise ConfigError("cannot delete %s: %s" % (dest, exc))
            deleted.append(dest)
    except BaseException as exc:
        errors = txn.rollback()
        if errors:
            raise OSError(
                "upgrade apply failed: %s; rollback incomplete: %s" % (exc, "; ".join(errors))
            )
        raise
    txn.commit()
    result["applied"] = True
    result["written"] = written
    result["deleted"] = deleted
    result["lock_updated"] = prepared["lock_rel"] in written
    result["targets_updated"] = prepared["targets_rel"] in written
    return result


def build_upgrade_reject_plan(repo_abs: str, plan: Dict[str, Any], context: Dict[str, Any]):
    """Build the RenderPlan/report for opt-in .rej candidates."""
    desired = context["desired"]
    generic_desired = context["generic_desired"]
    reject_plan = RenderPlan()
    reject_map: List[Dict[str, str]] = []
    skipped: List[Dict[str, str]] = []
    for item in plan["conflicts"]:
        dest = item["path"]
        info = desired.get(dest) or generic_desired.get(dest)
        if info is None:
            skipped.append({"path": dest, "reason": "no target content available"})
            continue
        local = _local_state(repo_abs, dest)
        if local["kind"] in ("symlink", "directory", "escape", "unreadable", "other"):
            skipped.append({"path": dest, "reason": "target path is not a regular local file"})
            continue
        rej_path = dest + ".rej"
        reject_plan.files.append(
            PlannedFile(
                rej_path,
                info.get("content", b""),
                source="upgrade-reject",
                policy="replace",
                mode=info.get("mode"),
            )
        )
        reject_map.append({"path": dest, "reject_path": rej_path})
    return reject_plan, reject_map, skipped


def write_upgrade_rejects(
    repo: str,
    tr: Translator,
    to_version: Optional[str] = None,
    dev_mode: bool = False,
) -> Dict[str, Any]:
    """Write opt-in .rej candidates for conflicts without modifying managed files."""
    if dev_mode:
        raise ConfigError(tr.t("err.upgrade_dev_refused"))
    plan, context = build_upgrade_plan(repo, tr, to_version=to_version, dev_mode=False)
    result = _write_result_base(plan, "write-rejects")
    result["rejects"] = []
    result["rejects_skipped"] = []
    repo_abs = context["repo_abs"]
    targets_cfg = context["targets_cfg"]
    forbidden = list(targets_cfg.forbidden_paths or [])
    reject_plan, reject_map, skipped = build_upgrade_reject_plan(repo_abs, plan, context)
    written = apply_plan(repo_abs, reject_plan, forbidden_paths=forbidden, dry_run=False)
    result["written"] = written
    result["rejects"] = reject_map
    result["rejects_skipped"] = skipped
    return result
