"""Pack installation lock/targets bookkeeping helpers."""

from __future__ import annotations

import difflib
import os
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple

from ... import __version__
from ...config import ConfigError, LOCK_REL, find_targets_path, load_lock, load_targets_from_path
from ...fsutil import sha256_bytes
from ...guard import has_symlink_component, is_forbidden
from ...i18n import Translator
from ...kit_templates import kit_template_targets
from ...mcp import dump_json
from ...model import LockFile, PlannedFile, RenderPlan
from ...pack_catalog import (
    load_index,
    pack_files,
    parse_only,
    read_pack_file,
    resolve_selectors,
)
from ...plan import apply_plan, plan_diff


def _read_targets_raw(repo_abs: str, tr: Translator) -> Tuple[str, Dict[str, Any]]:
    path = find_targets_path(repo_abs)
    if path is None:
        raise ConfigError(tr.t("err.packs_uninitialized", repo=repo_abs))
    config, _, _ = load_targets_from_path(path)
    rel = os.path.relpath(path, repo_abs).replace(os.sep, "/")
    return rel, config.raw


def _updated_targets_text(raw: Dict[str, Any], installed_ids: List[str]) -> Tuple[str, bool]:
    out: "OrderedDict[str, Any]" = OrderedDict()
    for key, value in raw.items():
        out[key] = value
    packs = list(out.get("packs") or [])
    changed = False
    for pack_id in installed_ids:
        if pack_id not in packs:
            packs.append(pack_id)
            changed = True
    if not changed:
        return dump_json(out), False
    out["packs"] = packs
    return dump_json(out), True


def _record_template_lock_files(
    repo_abs: str,
    existing: Dict[str, str],
    forbidden: List[str],
) -> Dict[str, str]:
    """Add/refresh lock.files baselines for matching known kit template outputs.

    Existing entries (including unknown paths) are preserved. Present files are
    recorded only when they are regular in-repo files whose bytes match the
    running kit template target; customized/unrelated files stay unmanaged.
    """
    files_map = dict(existing)
    try:
        targets = kit_template_targets()
    except ConfigError:
        # Custom/minimal asset trees may omit MCP catalog/templates; pack
        # installation must still work and simply skip template tracking.
        return files_map
    root_abs = os.path.abspath(repo_abs)
    root_real = os.path.realpath(root_abs)
    for rel_path, info in sorted(targets.items()):
        if is_forbidden(rel_path, forbidden):
            continue
        path = os.path.join(root_abs, *rel_path.split("/"))
        if os.path.islink(path) or not os.path.isfile(path):
            continue
        try:
            real = os.path.realpath(path)
            if os.path.commonpath([root_real, real]) != root_real:
                continue
            with open(path, "rb") as handle:
                data = handle.read()
        except (OSError, ValueError):
            continue
        content = info.get("content", "")
        content_bytes = content if isinstance(content, bytes) else str(content).encode("utf-8")
        target_sha = sha256_bytes(content_bytes)
        if sha256_bytes(data) != target_sha:
            continue
        if files_map.get(rel_path) != target_sha:
            files_map[rel_path] = target_sha
    return files_map


def _build_lock(
    existing: Optional[LockFile],
    installed_ids: List[str],
    pack_records: Dict[str, Dict[str, str]],
    lock_files: Optional[Dict[str, str]] = None,
) -> LockFile:
    files = dict(existing.files) if existing is not None else {}
    if lock_files is not None:
        files = dict(lock_files)
    if existing is None:
        lock = LockFile(schema=1, kit_version=__version__, artifact=None, sha256=None, files=files, packs={})
    else:
        lock = LockFile(
            schema=existing.schema,
            kit_version=existing.kit_version or __version__,
            artifact=existing.artifact,
            sha256=existing.sha256,
            files=files,
            packs={
                "selected": list((existing.packs or {}).get("selected") or []),
                "files": dict((existing.packs or {}).get("files") or {}),
            },
        )
    packs = lock.packs
    selected = list(packs.get("selected") or [])
    for pack_id in installed_ids:
        if pack_id not in selected:
            selected.append(pack_id)
    files_map = dict(packs.get("files") or {})
    for path, record in list(files_map.items()):
        if isinstance(record, dict) and record.get("pack") in installed_ids and path not in pack_records:
            files_map.pop(path, None)
    files_map.update(pack_records)
    packs["selected"] = selected
    packs["files"] = files_map
    lock.packs = packs
    return lock


def _lock_text(lock: LockFile) -> str:
    return dump_json(lock.to_dict())

