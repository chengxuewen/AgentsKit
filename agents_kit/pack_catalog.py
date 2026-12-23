"""Read-only preset pack catalog, source resolution and health helpers.

Domain layer: gates and services may both depend on this module; it must not
import services, gates, adapters or CLI modules.
"""

from __future__ import annotations

import os
import posixpath
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple

from . import resources
from .config import ConfigError
from .fsutil import sha256_bytes
from .i18n import Translator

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
CATALOG_KIND_ALIASES = dict(KIND_ALIASES)
CATALOG_KIND_ALIASES.update({"configs": "config", "config": "config"})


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


def _profile_names() -> List[str]:
    names: List[str] = []
    for rel in resources.list_files(PROFILE_DIR_REL):
        if not rel.endswith(".json"):
            continue
        name = posixpath.basename(rel)[:-5]
        if name and name not in names:
            names.append(name)
    return sorted(names)


def _profile_info(name: str) -> Optional[Dict[str, Any]]:
    profile = load_profile(name)
    if profile is None:
        return None
    packs = [str(item) for item in profile.get("packs") or []]
    return {
        "name": name,
        "description": str(profile.get("description") or ""),
        "packs": packs,
        "pack_count": len(packs),
    }


def _kind_counts(entries: List[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = OrderedDict()
    for entry in entries:
        kind = str(entry.get("kind") or "")
        counts[kind] = counts.get(kind, 0) + 1
    return counts


def _entry_view(entry: Dict[str, Any]) -> Dict[str, Any]:
    keys = ("id", "kind", "path", "category", "summary", "tags", "tier", "requires")
    return {key: entry[key] for key in keys if key in entry}


def collect_packs_list(tr: Translator, kind: Optional[str] = None) -> Dict[str, Any]:
    """Read-only catalog listing for profiles and pack entries."""
    kind_filter = None
    if kind is not None and str(kind).strip():
        raw = str(kind).strip().lower()
        kind_filter = CATALOG_KIND_ALIASES.get(raw)
        if not kind_filter:
            raise ConfigError(tr.t("err.packs_unknown_kind", kind=kind))
    index = load_index()
    entries = [_entry_view(entry) for entry in index.get("entries") or []]
    counts = _kind_counts(entries)
    filtered = [entry for entry in entries if kind_filter is None or entry.get("kind") == kind_filter]
    profiles = []
    for name in _profile_names():
        info = _profile_info(name)
        if info is not None:
            profiles.append(info)
    return {
        "schema": 1,
        "kind": kind_filter,
        "profiles": profiles,
        "entries": filtered,
        "total": len(filtered),
        "counts": counts,
    }


def collect_pack_info(selector: str, tr: Translator) -> Dict[str, Any]:
    """Read-only detail for a profile name or pack id."""
    value = str(selector or "").strip()
    if not value:
        raise ConfigError(tr.t("err.packs_info_selector_required"))
    index = load_index()
    entries = _entry_map(index)
    if "/" not in value:
        profile = _profile_info(value)
        if profile is not None:
            selected, _profiles = resolve_selectors([value], index, tr)
            selected_views = [_entry_view(entry) for entry in selected]
            return {
                "schema": 1,
                "type": "profile",
                "name": value,
                "description": profile["description"],
                "packs": profile["packs"],
                "resolved": [entry["id"] for entry in selected_views],
                "counts": _kind_counts(selected_views),
            }
    entry = entries.get(value)
    if entry is None:
        raise ConfigError(tr.t("err.packs_unknown_selector_general", selector=value))
    files: List[Dict[str, str]] = []
    installable = True
    try:
        for source_rel, dest_rel in _pack_files(entry):
            files.append({"source": source_rel, "destination": dest_rel})
    except (ConfigError, OSError, ValueError):
        installable = False
    required_by = sorted(
        str(other_id)
        for other_id, other in entries.items()
        if value in [str(item) for item in (other.get("requires") or [])]
    )
    profiles = []
    for name in _profile_names():
        try:
            selected, _profile_names_used = resolve_selectors([name], index, tr)
        except ConfigError:
            continue
        if any(str(item.get("id")) == value for item in selected):
            profiles.append(name)
    data = _entry_view(entry)
    data.update(
        {
            "schema": 1,
            "type": "pack",
            "installable": installable,
            "files": files,
            "required_by": required_by,
            "profiles": profiles,
        }
    )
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
        except (ConfigError, OSError, ValueError):
            continue
        for source_rel, dest_rel in pairs:
            try:
                content, mode = read_pack_file(source_rel)
            except (OSError, ValueError):
                files = {}
                break
            files[dest_rel] = {
                "source": source_rel,
                "content": content,
                "mode": mode,
                "sha256": sha256_bytes(content),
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
                actual = sha256_bytes(handle.read())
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
