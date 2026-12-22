"""Read-only upgrade planning (dry-run) for kit-managed files."""

from __future__ import annotations

import hashlib
import os
import re
from typing import Any, Dict, List, Optional

from .. import __version__
from ..config import ConfigError, LOCK_REL, find_targets_path, load_lock, load_targets_from_path
from ..i18n import Translator
from .packs import load_pack_source_files

VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")
ACTION_ORDER = ("unchanged", "create", "update", "delete", "preserve_override", "conflict")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _path_within(path: str, root: str) -> bool:
    try:
        return os.path.commonpath([os.path.abspath(path), os.path.abspath(root)]) == os.path.abspath(root)
    except ValueError:
        return False


def _entry(
    path: str,
    action: str,
    *,
    pack: str = "",
    reason: str = "",
    old_sha: str = "",
    local_sha: str = "",
    new_sha: str = "",
    overridden: Optional[bool] = None,
    upstream_changed: Optional[bool] = None,
) -> Dict[str, Any]:
    item: Dict[str, Any] = {"path": path, "action": action}
    if pack:
        item["pack"] = pack
    if reason:
        item["reason"] = reason
    if old_sha:
        item["old_sha256"] = old_sha
    if local_sha:
        item["local_sha256"] = local_sha
    if new_sha:
        item["new_sha256"] = new_sha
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
    if not _path_within(real, os.path.realpath(repo_abs)):
        return {"kind": "escape"}
    if not os.path.isfile(full):
        return {"kind": "other"}
    try:
        with open(full, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        return {"kind": "unreadable", "detail": str(exc)}
    return {"kind": "file", "sha256": _sha256_bytes(data)}


def plan_upgrade(
    repo: str,
    tr: Translator,
    to_version: Optional[str] = None,
    dev_mode: bool = False,
) -> Dict[str, Any]:
    """Compute a fail-closed, read-only upgrade plan (no writes)."""
    repo_abs = os.path.abspath(repo)
    if not os.path.isdir(repo_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=repo_abs))
    raw_target = "" if to_version is None else str(to_version).strip()
    target_version = raw_target or __version__
    if not VERSION_RE.match(target_version):
        raise ConfigError(tr.t("err.upgrade_version_invalid", version=raw_target or target_version))
    if target_version != __version__:
        raise ConfigError(
            tr.t("err.upgrade_version_mismatch", target=target_version, running=__version__)
        )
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

    desired: Dict[str, Dict[str, str]] = {}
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
            desired[dest] = {"pack": pack_id, "sha256": str(info.get("sha256") or "")}

    actions: List[Dict[str, Any]] = []
    for dest in sorted(set(old_files) | set(desired)):
        old = old_files.get(dest) or {}
        new = desired.get(dest)
        old_sha = str(old.get("sha256") or "")
        old_pack = str(old.get("pack") or "")
        overridden = old.get("overridden") is True
        new_sha = str(new.get("sha256") or "") if new else ""
        new_pack = str(new.get("pack") or "") if new else ""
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
        if local["kind"] not in ("file", "missing"):
            reason = {
                "symlink": "target is a symlink (not overwritable)",
                "directory": "target is a directory (not overwritable)",
                "escape": "target path escapes the repository",
                "unreadable": "target file is unreadable%s" % (": " + local.get("detail", "") if local.get("detail") else ""),
            }.get(local["kind"], "target is not a regular file")
            actions.append(
                _entry(
                    dest,
                    "conflict",
                    pack=pack_name,
                    reason=reason,
                    old_sha=old_sha,
                    new_sha=new_sha,
                    overridden=overridden if old else None,
                )
            )
            continue
        local_sha = str(local.get("sha256") or "")

        if not old:
            if local["kind"] == "missing":
                actions.append(_entry(dest, "create", pack=new_pack, new_sha=new_sha))
            elif local_sha == new_sha:
                actions.append(_entry(dest, "unchanged", pack=new_pack, local_sha=local_sha, new_sha=new_sha))
            else:
                actions.append(
                    _entry(
                        dest,
                        "conflict",
                        pack=new_pack,
                        reason="existing file is not in kit.lock and differs from target pack file",
                        local_sha=local_sha,
                        new_sha=new_sha,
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
                        overridden=True,
                        upstream_changed=True,
                    )
                )
            elif local_sha == old_sha:
                actions.append(_entry(dest, "delete", pack=old_pack, old_sha=old_sha, local_sha=local_sha))
            else:
                actions.append(
                    _entry(
                        dest,
                        "conflict",
                        pack=old_pack,
                        reason="local modification conflicts with upstream removal",
                        old_sha=old_sha,
                        local_sha=local_sha,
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
                        overridden=True,
                        upstream_changed=(old_sha != new_sha),
                    )
                )
            continue

        if local["kind"] == "missing":
            actions.append(
                _entry(
                    dest,
                    "conflict",
                    pack=old_pack,
                    reason="file is missing locally; restore it before upgrading",
                    old_sha=old_sha,
                    new_sha=new_sha,
                )
            )
        elif local_sha == new_sha:
            actions.append(
                _entry(dest, "unchanged", pack=old_pack, old_sha=old_sha, local_sha=local_sha, new_sha=new_sha)
            )
        elif local_sha == old_sha:
            actions.append(
                _entry(dest, "update", pack=old_pack, old_sha=old_sha, local_sha=local_sha, new_sha=new_sha)
            )
        elif old_sha == new_sha:
            actions.append(
                _entry(
                    dest,
                    "unchanged",
                    pack=old_pack,
                    reason="local modification kept (upstream unchanged)",
                    old_sha=old_sha,
                    local_sha=local_sha,
                    new_sha=new_sha,
                )
            )
        else:
            actions.append(
                _entry(
                    dest,
                    "conflict",
                    pack=old_pack,
                    reason="local modification and upstream change since lock baseline",
                    old_sha=old_sha,
                    local_sha=local_sha,
                    new_sha=new_sha,
                )
            )

    # Generic kit-managed template entries in lock.files are not planned until
    # template source mapping exists; fail closed when present.
    for rel_path, expected in sorted((lock.files or {}).items()):
        local = _local_state(repo_abs, rel_path)
        local_sha = str(local.get("sha256") or "")
        actions.append(
            _entry(
                rel_path,
                "conflict",
                reason="generic lock.files upgrade planning is not implemented yet",
                old_sha=str(expected),
                local_sha=local_sha,
            )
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
    return {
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
