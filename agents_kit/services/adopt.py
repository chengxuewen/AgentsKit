"""Legacy layout detection and migration (targets + MCP schema 1)."""

from __future__ import annotations

import copy
import os
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple

from .. import PROTOCOL_SCHEMA, __version__
from ..config import ConfigError, TARGETS_REL, find_targets_path, load_json, load_targets_from_path
from ..mcp import (
    DEFAULT_LAUNCHER,
    MCP_CONFIG_REL,
    MCP_PROJECT_REL,
    dump_json,
    load_catalog,
    load_mcp_config,
    migrate_schema1_to_schema2,
    normalize_imported_server,
    opencode_config_rel,
    opencode_server_map,
    read_json_file,
    read_opencode_config,
)
from ..memory import derived_mcp_server_names
from ..model import PlannedFile, RenderPlan
from ..plan import apply_plan


def _targets_info(repo_abs: str) -> Dict[str, Any]:
    path = find_targets_path(repo_abs)
    if path is None:
        return {"present": False, "path": None, "legacy": False, "schema": None, "migration_needed": False}
    rel = os.path.relpath(path, repo_abs).replace(os.sep, "/")
    try:
        config, _, legacy = load_targets_from_path(path)
    except ConfigError as exc:
        return {"present": True, "path": rel, "legacy": False, "schema": None, "migration_needed": False, "error": str(exc)}
    migration_needed = bool(legacy or config.schema != PROTOCOL_SCHEMA or rel != TARGETS_REL.replace(os.sep, "/"))
    return {
        "present": True,
        "path": rel,
        "legacy": bool(legacy),
        "schema": config.schema,
        "migration_needed": migration_needed,
    }


def _mcp_info(repo_abs: str) -> Dict[str, Any]:
    path = os.path.join(repo_abs, MCP_CONFIG_REL)
    if not os.path.isfile(path):
        return {"present": False, "path": MCP_CONFIG_REL, "legacy_schema": False, "schema": None, "migration_needed": False}
    try:
        config = load_mcp_config(path)
    except ConfigError as exc:
        return {"present": True, "path": MCP_CONFIG_REL, "legacy_schema": False, "schema": None, "migration_needed": False, "error": str(exc)}
    return {
        "present": True,
        "path": MCP_CONFIG_REL,
        "legacy_schema": bool(config.legacy),
        "schema": config.schema,
        "migration_needed": bool(config.legacy),
    }


def _migrate_targets(repo_abs: str, plan_files: List[PlannedFile]) -> bool:
    path = find_targets_path(repo_abs)
    if path is None:
        return False
    config, _, legacy = load_targets_from_path(path)
    rel = os.path.relpath(path, repo_abs).replace(os.sep, "/")
    if not legacy and config.schema == PROTOCOL_SCHEMA and rel == TARGETS_REL.replace(os.sep, "/"):
        return False
    raw = load_json(path)
    raw_hosts = raw.get("hosts")
    if raw_hosts is None and isinstance(raw.get("targets"), list):
        raw_hosts = raw.get("targets")
    hosts = []
    for item in raw_hosts or []:
        if isinstance(item, dict):
            hosts.append(item)
    out: "OrderedDict[str, Any]" = OrderedDict()
    out["schema"] = PROTOCOL_SCHEMA
    out["kit_version"] = str(raw.get("kit_version") or __version__)
    out["source"] = str(raw.get("source") or ".agents")
    out["locale"] = str(raw.get("locale") or "en")
    out["packs"] = list(raw.get("packs") or [])
    out["hosts"] = hosts
    out["forbidden_paths"] = list(raw.get("forbidden_paths") or [])
    known = {"schema", "kit_version", "source", "locale", "packs", "hosts", "targets", "forbidden_paths"}
    for key in sorted(k for k in raw.keys() if k not in known):
        out[key] = raw[key]
    plan_files.append(PlannedFile(TARGETS_REL.replace(os.sep, "/"), dump_json(out), source="adopt"))
    return True


def _migrate_mcp(repo_abs: str, plan_files: List[PlannedFile]) -> bool:
    path = os.path.join(repo_abs, MCP_CONFIG_REL)
    if not os.path.isfile(path):
        return False
    config = load_mcp_config(path)
    if not config.legacy:
        return False
    raw = load_json(path)
    if not isinstance(raw, dict):
        raise ConfigError(".agents/mcp.json must contain a JSON object")
    catalog = load_catalog()
    migrated = migrate_schema1_to_schema2(raw, catalog=catalog)
    plan_files.append(PlannedFile(MCP_CONFIG_REL.replace(os.sep, "/"), dump_json(migrated), source="adopt"))
    return True


def _prepare_mcp_import(
    repo_abs: str,
    target_cfg: Any,
    from_opencode: bool,
    from_mcp: bool,
) -> Tuple[Optional[Dict[str, Any]], List[str], List[str]]:
    """Build schema-2 .agents/mcp.json with explicit imports from generated configs."""
    mcp_path = os.path.join(repo_abs, MCP_CONFIG_REL)
    raw: Optional[Dict[str, Any]] = None
    migrated = False
    if os.path.isfile(mcp_path):
        loaded = load_json(mcp_path)
        if not isinstance(loaded, dict):
            raise ConfigError(".agents/mcp.json must contain a JSON object")
        raw = loaded
        migrated = bool(load_mcp_config(mcp_path).legacy)
        if migrated:
            base = OrderedDict(migrate_schema1_to_schema2(raw, catalog=load_catalog()))
        else:
            base = OrderedDict(copy.deepcopy(raw))
    else:
        base = OrderedDict()
        base["schema"] = 2
        base["launcher"] = DEFAULT_LAUNCHER
        base["servers"] = OrderedDict()
    if not isinstance(base.get("servers"), dict):
        base["servers"] = OrderedDict()
    servers = OrderedDict(base["servers"])
    catalog = load_catalog()
    catalog_names = set(str(name) for name in (catalog.get("servers") or {}).keys())
    managed = set(catalog_names) | set(str(name) for name in servers.keys())
    memory = getattr(target_cfg, "memory", None) if target_cfg is not None else None
    if memory is not None and (getattr(memory, "configured", False) or getattr(memory, "mcp_enabled", False)):
        managed.add(str(getattr(memory, "mcp_server", "memory") or "memory"))
        managed.update(derived_mcp_server_names())

    sources: List[Tuple[str, Dict[str, Any]]] = []
    if from_mcp:
        project_path = os.path.join(repo_abs, *MCP_PROJECT_REL.split("/"))
        if not os.path.isfile(project_path):
            raise ConfigError("cannot import MCP entries: %s is missing" % MCP_PROJECT_REL)
        project_data = read_json_file(project_path)
        if not isinstance(project_data, dict) or not isinstance(project_data.get("mcpServers"), dict):
            raise ConfigError("cannot import MCP entries: %s must contain mcpServers object" % MCP_PROJECT_REL)
        sources.append((MCP_PROJECT_REL, project_data["mcpServers"]))
    if from_opencode:
        opencode_rel = opencode_config_rel(target_cfg, repo_abs)
        opencode_path = os.path.join(repo_abs, *opencode_rel.split("/"))
        if not os.path.isfile(opencode_path):
            raise ConfigError("cannot import MCP entries: %s is missing" % opencode_rel)
        opencode_data, _special = read_opencode_config(opencode_path)
        sources.append((opencode_rel, opencode_server_map(opencode_data)))

    pending: Dict[str, Tuple[Dict[str, Any], List[str]]] = {}
    skipped: List[str] = []
    for label, source_servers in sources:
        for name in sorted(str(key) for key in source_servers.keys()):
            if name in managed:
                if name not in skipped:
                    skipped.append(name)
                continue
            normalized = normalize_imported_server(name, source_servers[name])
            if name in pending:
                previous, labels = pending[name]
                if previous != normalized:
                    raise ConfigError(
                        "conflicting imported MCP server %r from %s" % (name, ", ".join(labels + [label]))
                    )
                if label not in labels:
                    labels.append(label)
            else:
                pending[name] = (normalized, [label])
    if pending:
        for name in sorted(pending.keys()):
            servers[name] = pending[name][0]
        base["servers"] = servers
        migrated = True
    if not migrated:
        return None, [], sorted(skipped)
    base["schema"] = 2
    if "launcher" not in base or not base.get("launcher"):
        base["launcher"] = DEFAULT_LAUNCHER
    base["servers"] = servers
    return dict(base), sorted(pending.keys()), sorted(skipped)


def run_adopt(
    repo: str,
    check: bool = True,
    write: bool = False,
    from_opencode: bool = False,
    from_mcp: bool = False,
) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
    if not os.path.isdir(repo_abs):
        raise ConfigError("repo path is not a directory: %s" % repo_abs)
    if check and write:
        raise ConfigError("adopt --check and --write are mutually exclusive")
    targets = _targets_info(repo_abs)
    mcp = _mcp_info(repo_abs)
    target_cfg = None
    targets_path = find_targets_path(repo_abs)
    if targets_path is not None and not targets.get("error"):
        try:
            target_cfg, _, _ = load_targets_from_path(targets_path)
        except ConfigError:
            target_cfg = None
    import_data: Optional[Dict[str, Any]] = None
    imported: List[str] = []
    import_skipped: List[str] = []
    if from_opencode or from_mcp:
        import_data, imported, import_skipped = _prepare_mcp_import(
            repo_abs, target_cfg, from_opencode, from_mcp
        )
    result: Dict[str, Any] = {
        "repo": repo_abs,
        "targets": targets,
        "mcp": mcp,
        "migratable": bool(
            targets.get("migration_needed") or mcp.get("migration_needed") or imported
        ),
        "imported": imported,
        "import_skipped": import_skipped,
        "written": [],
    }
    if write and not check:
        if targets.get("error"):
            raise ConfigError("invalid targets config: %s" % targets["error"])
        plan_files: List[PlannedFile] = []
        _migrate_targets(repo_abs, plan_files)
        if from_opencode or from_mcp:
            if import_data is not None:
                plan_files.append(PlannedFile(MCP_CONFIG_REL.replace(os.sep, "/"), dump_json(import_data), source="adopt"))
        else:
            _migrate_mcp(repo_abs, plan_files)
        if plan_files:
            plan = RenderPlan(files=plan_files)
            forbidden: List[str] = []
            targets_path = find_targets_path(repo_abs)
            if targets_path is not None:
                try:
                    cfg, _, _ = load_targets_from_path(targets_path)
                    forbidden = list(cfg.forbidden_paths)
                except ConfigError:
                    forbidden = []
            result["written"] = apply_plan(repo_abs, plan, forbidden_paths=forbidden, dry_run=False)
            if result["written"]:
                result["targets"] = _targets_info(repo_abs)
                result["mcp"] = _mcp_info(repo_abs)
                result["migratable"] = bool(
                    result["targets"].get("migration_needed") or result["mcp"].get("migration_needed")
                )
    return result
