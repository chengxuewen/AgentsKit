"""Install built-in preset packs into a project's canonical .agents/ tree."""

from __future__ import annotations

import difflib
import hashlib
import os
import posixpath
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple

from .. import __version__
from .. import resources
from ..config import ConfigError, LOCK_REL, find_targets_path, load_json, load_lock
from ..i18n import Translator
from ..mcp import dump_json
from ..model import LockFile, PlannedFile, RenderPlan
from ..plan import apply_plan, plan_diff

INDEX_REL = "packs/index.json"
PROFILE_DIR_REL = "packs/profiles"
INSTALLABLE_KINDS = ("rules", "skill", "agent", "team", "memory")
KIND_ALIASES = {
    "rules": "rules",
    "rule": "rules",
    "skills": "skill",
    "skill": "skill",
    "agents": "agent",
    "agent": "agent",
    "teams": "team",
    "team": "team",
    "memorys": "memory",
    "memory": "memory",
}


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_index() -> Dict[str, Any]:
    try:
        data = resources.read_json(INDEX_REL)
    except (OSError, ValueError) as exc:
        raise ConfigError("cannot read preset index %s: %s" % (INDEX_REL, exc))
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        raise ConfigError("preset index must contain an entries list")
    return data


def load_profile(name: str) -> Optional[Dict[str, Any]]:
    rel = "%s/%s.json" % (PROFILE_DIR_REL, name)
    if not resources.exists(rel):
        return None
    try:
        data = resources.read_json(rel)
    except (OSError, ValueError) as exc:
        raise ConfigError("cannot read preset profile %s: %s" % (rel, exc))
    if not isinstance(data, dict) or not isinstance(data.get("packs"), list):
        raise ConfigError("preset profile %s must contain a packs list" % rel)
    return data


def parse_only(raw: Optional[str]) -> List[str]:
    if raw is None or str(raw).strip() == "":
        return []
    kinds: List[str] = []
    for part in str(raw).split(","):
        item = part.strip().lower()
        if not item:
            continue
        kind = KIND_ALIASES.get(item)
        if not kind:
            raise ConfigError("unknown pack kind in --only: %s" % part.strip())
        if kind not in kinds:
            kinds.append(kind)
    return kinds


def _entry_map(index: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    entries: Dict[str, Dict[str, Any]] = OrderedDict()
    for raw in index.get("entries") or []:
        if not isinstance(raw, dict) or not raw.get("id"):
            raise ConfigError("preset index entries require id")
        entry_id = str(raw["id"])
        if entry_id in entries:
            raise ConfigError("preset index contains duplicate id: %s" % entry_id)
        entries[entry_id] = raw
    return entries


def _expand_requires(
    selected: "OrderedDict[str, Dict[str, Any]]",
    entries: Dict[str, Dict[str, Any]],
    tr: Translator,
) -> None:
    queue = list(selected.keys())
    while queue:
        pack_id = queue.pop(0)
        raw_requires = selected[pack_id].get("requires")
        if raw_requires is None:
            continue
        if not isinstance(raw_requires, list) or not all(
            isinstance(item, str) and item.strip() for item in raw_requires
        ):
            raise ConfigError(tr.t("err.packs_requires_invalid", pack=pack_id))
        for item in raw_requires:
            required_id = item.strip()
            if required_id == pack_id:
                raise ConfigError(tr.t("err.packs_requires_self", pack=pack_id))
            required_entry = entries.get(required_id)
            if required_entry is None:
                raise ConfigError(tr.t("err.packs_requires_unknown", pack=pack_id, required=required_id))
            if required_id not in selected:
                selected[required_id] = required_entry
                queue.append(required_id)


def resolve_selectors(
    selectors: List[str],
    index: Dict[str, Any],
    tr: Translator,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    if not selectors:
        raise ConfigError(tr.t("err.packs_selectors_required"))
    entries = _entry_map(index)
    selected: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
    profiles: List[str] = []
    for selector in selectors:
        value = str(selector).strip()
        if not value:
            continue
        if "/" not in value:
            profile = load_profile(value)
            if profile is not None:
                if value not in profiles:
                    profiles.append(value)
                for pack_id in profile.get("packs") or []:
                    pack_id = str(pack_id)
                    entry = entries.get(pack_id)
                    if entry is None:
                        raise ConfigError(
                            "profile %s references unknown pack %s" % (value, pack_id)
                        )
                    selected[pack_id] = entry
                continue
        entry = entries.get(value)
        if entry is None:
            raise ConfigError(tr.t("err.packs_unknown_selector", selector=value))
        selected[value] = entry
    _expand_requires(selected, entries, tr)
    return list(selected.values()), profiles


KIND_PREFIX = {
    "rules": "rules/",
    "skill": "skills/",
    "agent": "agents/",
    "team": "teams/",
    "memory": "memorys/",
}
RESERVED_DESTS = {
    ".agents/targets.json",
    ".agents/mcp.json",
    ".agents/mcp.local.json",
    ".agents/mcp.local.json.example",
    ".agents/workspace.json",
    ".agents/kit.lock",
}


def _validate_dest(entry_id: str, dest: str) -> None:
    if not dest.startswith(".agents/"):
        raise ConfigError("pack %s destination must stay under .agents/: %s" % (entry_id, dest))
    if dest in RESERVED_DESTS:
        raise ConfigError("pack %s destination is reserved: %s" % (entry_id, dest))
    parts = dest.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ConfigError("pack %s has invalid destination: %s" % (entry_id, dest))


def _pack_files(entry: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Return list of (source resource path, destination .agents path)."""
    entry_id = str(entry.get("id") or "")
    kind = str(entry.get("kind") or "")
    raw_path = str(entry.get("path") or "").replace("\\", "/")
    path = raw_path.strip("/")
    if kind not in INSTALLABLE_KINDS:
        raise ConfigError("pack %s (kind=%s) is not installable into .agents/" % (entry_id, kind))
    if not path or raw_path.startswith("/") or ".." in path.split("/") or any(p in ("", ".") for p in path.split("/")):
        raise ConfigError("pack %s has invalid path" % entry_id)
    prefix = KIND_PREFIX[kind]
    if not path.startswith(prefix):
        raise ConfigError("pack %s kind %s path must start with %s" % (entry_id, kind, prefix))
    pairs: List[Tuple[str, str]] = []
    if kind == "skill":
        if not path.endswith("/SKILL.md"):
            raise ConfigError("pack %s skill path must end with /SKILL.md" % entry_id)
        pack_root = posixpath.dirname(path)
        source_dir = "packs/" + pack_root
        if not resources.list_files(source_dir):
            raise ConfigError("skill pack %s has no files" % entry_id)
        for rel in resources.list_files(source_dir):
            dest = ".agents/" + pack_root + "/" + rel
            _validate_dest(entry_id, dest)
            pairs.append((source_dir + "/" + rel, dest))
        return pairs
    if kind == "rules":
        pack_root = path.rstrip("/")
        source_dir = "packs/" + pack_root
        files = resources.list_files(source_dir)
        if not files:
            raise ConfigError("rule pack %s has no files" % entry_id)
        for rel in files:
            dest = ".agents/" + pack_root + "/" + rel
            _validate_dest(entry_id, dest)
            pairs.append((source_dir + "/" + rel, dest))
        return pairs
    if not path.endswith(".md"):
        raise ConfigError("pack %s %s path must be a Markdown file" % (entry_id, kind))
    source_rel = "packs/" + path
    if not resources.exists(source_rel):
        raise ConfigError("pack %s source file is missing: %s" % (entry_id, source_rel))
    dest = ".agents/" + path
    _validate_dest(entry_id, dest)
    return [(source_rel, dest)]


def pack_files(entry: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Public wrapper for resolving a pack entry to (resource path, destination path) pairs."""
    return _pack_files(entry)


def read_pack_file(source_rel: str) -> Tuple[bytes, Optional[int]]:
    """Read a pack resource as bytes plus its filesystem mode when available."""
    content = resources.read_bytes(source_rel)
    return content, resources.file_mode(source_rel)


def load_pack_source_files(pack_ids: List[str]) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """Return current source bytes/hashes keyed by pack id then destination path."""
    unique = sorted(set(str(item) for item in pack_ids if str(item)))
    if not unique:
        return {}
    try:
        index = load_index()
        entries = _entry_map(index)
    except ConfigError:
        return {}
    result: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for pack_id in unique:
        entry = entries.get(pack_id)
        if entry is None:
            continue
        files: Dict[str, Dict[str, Any]] = {}
        try:
            pairs = _pack_files(entry)
        except ConfigError:
            continue
        for source_rel, dest_rel in pairs:
            try:
                content, _mode = read_pack_file(source_rel)
            except (OSError, ValueError):
                files = {}
                break
            files[dest_rel] = {
                "source": source_rel,
                "content": content,
                "sha256": _sha256_bytes(content),
            }
        if files:
            result[pack_id] = files
    return result


def pack_health(repo: str, lock: Any) -> Dict[str, Any]:
    """Read-only health classification of installed pack ledger files (ADR-0028)."""
    files_map = (lock.packs or {}).get("files") or {}
    records: List[Tuple[str, Dict[str, Any]]] = []
    for rel_path, record in sorted(files_map.items()):
        if isinstance(record, dict):
            records.append((str(rel_path).replace("\\", "/"), record))
    health: Dict[str, Any] = {
        "total": len(records),
        "clean": 0,
        "stale": [],
        "modified": [],
        "missing": [],
        "overridden": [],
        "override_source_updated": [],
        "source_unavailable": [],
    }
    sources = load_pack_source_files([str(record.get("pack") or "") for _dest, record in records])
    for dest, record in records:
        pack_id = str(record.get("pack") or "")
        source = (sources.get(pack_id) or {}).get(dest)
        source_sha = str(source.get("sha256") or "") if source else ""
        source_available = bool(source)
        baseline = str(record.get("sha256") or "")
        if record.get("overridden") is True:
            health["overridden"].append(dest)
            if source_sha and baseline and source_sha != baseline:
                health["override_source_updated"].append(dest)
            continue
        path = os.path.join(repo, *dest.split("/"))
        if not os.path.isfile(path):
            health["missing"].append(dest)
            continue
        try:
            with open(path, "rb") as handle:
                actual = _sha256_bytes(handle.read())
        except OSError:
            health["missing"].append(dest)
            continue
        if actual != baseline:
            health["modified"].append(dest)
        elif not source_available:
            health["source_unavailable"].append(dest)
        elif source_sha and baseline and source_sha != baseline:
            health["stale"].append(dest)
        else:
            health["clean"] += 1
    return health


def _read_targets_raw(repo_abs: str, tr: Translator) -> Tuple[str, Dict[str, Any]]:
    path = find_targets_path(repo_abs)
    if path is None:
        raise ConfigError(tr.t("err.packs_uninitialized", repo=repo_abs))
    raw = load_json(path)
    if not isinstance(raw, dict):
        raise ConfigError("targets file must contain a JSON object")
    rel = os.path.relpath(path, repo_abs).replace(os.sep, "/")
    return rel, raw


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


def _build_lock(
    existing: Optional[LockFile],
    installed_ids: List[str],
    pack_records: Dict[str, Dict[str, str]],
) -> Tuple[LockFile, bool]:
    if existing is None:
        lock = LockFile(schema=1, kit_version=__version__, artifact=None, sha256=None, files={}, packs={})
    else:
        lock = LockFile(
            schema=existing.schema,
            kit_version=existing.kit_version or __version__,
            artifact=existing.artifact,
            sha256=existing.sha256,
            files=dict(existing.files),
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
    return lock, True


def _lock_text(lock: LockFile) -> str:
    return dump_json(lock.to_dict())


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
    if declared:
        if selectors:
            raise ConfigError(tr.t("err.packs_declared_with_selectors"))
        _, raw_targets = _read_targets_raw(repo_abs, tr)
        declared_packs = []
        for item in raw_targets.get("packs") or []:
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
        for source_rel, dest_rel in _pack_files(entry):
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
                "sha256": _sha256_bytes(content),
            }

    lock = load_lock(repo_abs)
    previous_pack_files = dict((lock.packs or {}).get("files") or {}) if lock else {}
    conflicts: List[Dict[str, str]] = []
    writes: "OrderedDict[str, Any]" = OrderedDict()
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
        if os.path.islink(target_abs):
            conflicts.append({
                "path": dest_rel,
                "source": info["source"],
                "reason": "target is a symlink (not overwritable)",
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
            if existing_bytes == info["content"]:
                action = "skip"
            else:
                current_hash = _sha256_bytes(existing_bytes)
                prev = previous_pack_files.get(dest_rel) or {}
                prev_same_pack = prev.get("pack") == info["pack"]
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
                if prev.get("pack") and not prev_same_pack and (
                    prev.get("sha256") == current_hash or prev.get("overridden")
                ):
                    conflicts.append({
                        "path": dest_rel,
                        "source": info["source"],
                        "reason": "target is managed by another pack (%s)" % prev.get("pack"),
                    })
                    continue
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
        writes[dest_rel] = info["content"]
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
            "targets_path": None,
            "targets_updated": False,
            "lock_written": False,
            "lock_skipped_dev": bool(not allow_lock),
            "dry_run": bool(dry_run),
            "diff": "",
        }

    targets_rel, targets_raw = _read_targets_raw(repo_abs, tr)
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
        new_lock, _ = _build_lock(lock, installed_ids, pack_records)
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
