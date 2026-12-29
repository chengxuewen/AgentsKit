"""Pack install apply/reject planning."""

from __future__ import annotations

import difflib
import os
from collections import OrderedDict
from typing import Any, Dict, List, Optional

from ...config import ConfigError, LOCK_REL, load_lock
from ...fsutil import sha256_bytes
from ...guard import has_symlink_component
from ...i18n import Translator
from ...model import PlannedFile, RenderPlan
from ...pack_catalog import (
    load_index,
    pack_files,
    parse_only,
    read_pack_file,
    resolve_selectors,
)
from ...plan import apply_plan, plan_diff

from .lock import (
    _build_lock,
    _lock_text,
    _record_template_lock_files,
    _read_targets_raw,
    _updated_targets_text,
)

def _override_diff(dest_rel: str, local_bytes: bytes, upstream_bytes: bytes, pack_id: str) -> str:
    try:
        local_text = local_bytes.decode("utf-8")
        upstream_text = upstream_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return "Binary override differs: %s (upstream %s)\n" % (dest_rel, pack_id)
    return "".join(
        difflib.unified_diff(
            local_text.splitlines(True),
            upstream_text.splitlines(True),
            fromfile="a/%s (local override)" % dest_rel,
            tofile="b/%s (upstream %s)" % (dest_rel, pack_id),
        )
    )


def run_packs_install(
    repo: str,
    tr: Translator,
    selectors: List[str],
    only: Optional[str] = None,
    dry_run: bool = False,
    show_diff: bool = False,
    force: bool = False,
    adopt: bool = False,
    declared: bool = False,
    allow_lock: bool = True,
) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
    if not os.path.isdir(repo_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=repo_abs))
    targets_rel, targets_raw = _read_targets_raw(repo_abs, tr)
    if declared:
        if selectors:
            raise ConfigError(tr.t("err.packs_declared_with_selectors"))
        declared_packs = []
        for item in targets_raw.get("packs") or []:
            value = str(item).strip()
            if value and value not in declared_packs:
                declared_packs.append(value)
        if not declared_packs:
            raise ConfigError(tr.t("err.packs_declared_empty"))
        selectors = declared_packs
    index = load_index()
    selected_entries, profiles = resolve_selectors(selectors, index, tr)
    only_kinds = parse_only(only)
    if only_kinds:
        selected_entries = [e for e in selected_entries if str(e.get("kind")) in only_kinds]
    if not selected_entries:
        raise ConfigError(tr.t("err.packs_empty_selection"))
    installed_ids = [str(e["id"]) for e in selected_entries]

    # Build the desired source file set (source resource -> destination path).
    desired: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
    for entry in selected_entries:
        entry_id = str(entry["id"])
        for source_rel, dest_rel in pack_files(entry):
            if dest_rel in desired and desired[dest_rel]["source"] != source_rel:
                raise ConfigError("pack file destination collision: %s" % dest_rel)
            try:
                content, mode = read_pack_file(source_rel)
            except (OSError, ValueError) as exc:
                raise ConfigError("cannot read pack file %s: %s" % (source_rel, exc))
            desired[dest_rel] = {
                "source": source_rel,
                "pack": entry_id,
                "content": content,
                "mode": mode,
                "sha256": sha256_bytes(content),
            }

    lock = load_lock(repo_abs)
    previous_pack_files = dict((lock.packs or {}).get("files") or {}) if lock else {}
    conflicts: List[Dict[str, str]] = []
    pack_records: Dict[str, Dict[str, str]] = {}
    plan_items: List[PlannedFile] = []
    skipped: List[str] = []
    overwritten: List[str] = []
    overrides: List[str] = []
    override_diffs: List[str] = []

    for dest_rel, info in desired.items():
        target_abs = os.path.join(repo_abs, *dest_rel.split("/"))
        action = "write"
        existing_bytes: Optional[bytes] = None
        if has_symlink_component(repo_abs, dest_rel):
            conflicts.append({
                "path": dest_rel,
                "source": info["source"],
                "reason": "target path traverses a symlink (not overwritable)",
            })
            continue
        if os.path.isdir(target_abs):
            conflicts.append({
                "path": dest_rel,
                "source": info["source"],
                "reason": "target is a directory (not overwritable)",
            })
            continue
        if os.path.isfile(target_abs):
            try:
                with open(target_abs, "rb") as handle:
                    existing_bytes = handle.read()
            except OSError as exc:
                raise ConfigError("cannot read existing file %s: %s" % (dest_rel, exc))
            prev = previous_pack_files.get(dest_rel) or {}
            prev_same_pack = prev.get("pack") == info["pack"]
            if prev.get("pack") and not prev_same_pack:
                conflicts.append({
                    "path": dest_rel,
                    "source": info["source"],
                    "reason": "target is managed by another pack (%s)" % prev.get("pack"),
                })
                continue
            if existing_bytes == info["content"]:
                expected_mode = info.get("mode")
                try:
                    mode_ok = (
                        expected_mode is None
                        or os.name == "nt"
                        or (os.stat(target_abs).st_mode & 0o777) == (int(expected_mode) & 0o777)
                    )
                except OSError:
                    mode_ok = True
                if mode_ok:
                    action = "skip"
                else:
                    action = "write"
            else:
                current_hash = sha256_bytes(existing_bytes)
                if prev_same_pack and prev.get("overridden") is True and not force:
                    overrides.append(dest_rel)
                    if show_diff and prev.get("sha256") != info["sha256"]:
                        override_diffs.append(
                            _override_diff(dest_rel, existing_bytes, info["content"], info["pack"])
                        )
                    pack_records[dest_rel] = {
                        "sha256": info["sha256"],
                        "pack": info["pack"],
                        "overridden": True,
                    }
                    skipped.append(dest_rel)
                    continue
                managed_unmodified = (
                    bool(prev.get("sha256"))
                    and prev.get("sha256") == current_hash
                    and prev_same_pack
                    and not prev.get("overridden")
                )
                if managed_unmodified or force:
                    action = "write"
                    if force and not managed_unmodified:
                        overwritten.append(dest_rel)
                elif adopt:
                    overrides.append(dest_rel)
                    pack_records[dest_rel] = {
                        "sha256": info["sha256"],
                        "pack": info["pack"],
                        "overridden": True,
                    }
                    skipped.append(dest_rel)
                    continue
                else:
                    conflicts.append({
                        "path": dest_rel,
                        "source": info["source"],
                        "reason": "target differs from installed pack content",
                    })
                    continue
        if action == "skip":
            skipped.append(dest_rel)
            pack_records[dest_rel] = {"sha256": info["sha256"], "pack": info["pack"]}
            continue
        pack_records[dest_rel] = {"sha256": info["sha256"], "pack": info["pack"]}
        plan_items.append(
            PlannedFile(dest_rel, info["content"], source="packs", policy="replace", mode=info.get("mode"))
        )

    if conflicts:
        # Fail closed: symlink/directory or cross-pack conflicts are never forceable;
        # no pack file, targets or lock change is written when any conflict remains.
        return {
            "repo": repo_abs,
            "profiles": profiles,
            "installed": installed_ids,
            "written": [],
            "would_write": [],
            "planned": [item.path for item in plan_items],
            "skipped": skipped,
            "conflicts": conflicts,
            "overwritten": overwritten,
            "overrides": overrides,
            "targets_path": targets_rel,
            "targets_updated": False,
            "lock_written": False,
            "lock_skipped_dev": bool(not allow_lock),
            "dry_run": bool(dry_run),
            "diff": "",
        }

    targets_text, targets_changed = _updated_targets_text(targets_raw, installed_ids)
    if targets_changed:
        plan_items.append(PlannedFile(targets_rel, targets_text, source="packs", policy="replace"))

    lock_planned = False
    lock_skipped_dev = not allow_lock
    lock_rel = LOCK_REL.replace(os.sep, "/")
    if allow_lock:
        existing_lock_text = None
        lock_abs = os.path.join(repo_abs, *lock_rel.split("/"))
        if os.path.isfile(lock_abs):
            try:
                with open(lock_abs, encoding="utf-8") as handle:
                    existing_lock_text = handle.read()
            except OSError:
                existing_lock_text = None
        existing_lock_files = dict(lock.files) if lock is not None else {}
        lock_files = _record_template_lock_files(
            repo_abs,
            existing_lock_files,
            list(targets_raw.get("forbidden_paths") or []),
        )
        new_lock = _build_lock(lock, installed_ids, pack_records, lock_files=lock_files)
        new_lock_text = _lock_text(new_lock)
        if existing_lock_text != new_lock_text:
            plan_items.append(PlannedFile(lock_rel, new_lock_text, source="packs", policy="replace"))
            lock_planned = True

    plan = RenderPlan(files=plan_items)
    diff_text = plan_diff(repo_abs, plan) if show_diff else ""
    if show_diff and override_diffs:
        diff_text += "".join(override_diffs)
    written = []
    if plan_items:
        forbidden = list(targets_raw.get("forbidden_paths") or [])
        written = apply_plan(repo_abs, plan, forbidden_paths=forbidden, dry_run=bool(dry_run))
    return {
        "repo": repo_abs,
        "profiles": profiles,
        "installed": installed_ids,
        "written": written,
        "would_write": list(written) if dry_run else [],
        "planned": [item.path for item in plan_items],
        "skipped": skipped,
        "conflicts": conflicts,
        "overwritten": overwritten,
        "overrides": overrides,
        "targets_path": targets_rel,
        "targets_updated": bool(targets_changed),
        "lock_written": bool(lock_planned and not dry_run),
        "lock_skipped_dev": bool(lock_skipped_dev),
        "dry_run": bool(dry_run),
        "diff": diff_text,
    }

