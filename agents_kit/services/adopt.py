"""Legacy layout detection and migration (targets + MCP schema 1)."""

from __future__ import annotations

import os
from collections import OrderedDict
from typing import Any, Dict, List

from .. import PROTOCOL_SCHEMA, __version__
from ..config import ConfigError, TARGETS_REL, find_targets_path, load_json, load_targets_from_path
from ..mcp import (
    MCP_CONFIG_REL,
    dump_json,
    load_catalog,
    load_mcp_config,
    migrate_schema1_to_schema2,
)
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


def run_adopt(repo: str, check: bool = True, write: bool = False) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
    if not os.path.isdir(repo_abs):
        raise ConfigError("repo path is not a directory: %s" % repo_abs)
    if check and write:
        raise ConfigError("adopt --check and --write are mutually exclusive")
    targets = _targets_info(repo_abs)
    mcp = _mcp_info(repo_abs)
    result: Dict[str, Any] = {
        "repo": repo_abs,
        "targets": targets,
        "mcp": mcp,
        "migratable": bool(targets.get("migration_needed") or mcp.get("migration_needed")),
        "written": [],
    }
    if write and not check:
        if targets.get("error"):
            raise ConfigError("invalid targets config: %s" % targets["error"])
        plan_files: List[PlannedFile] = []
        _migrate_targets(repo_abs, plan_files)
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
