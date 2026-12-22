"""MCP service commands: list / status / enable / disable."""

from __future__ import annotations

import os
from collections import OrderedDict
from typing import Any, Dict, List, Optional

from ..config import ConfigError, find_targets_path, load_targets_from_path
from ..gates.base import GateContext
from ..gates.mcp import McpGate
from ..i18n import Translator
from ..mcp import (
    DEFAULT_LAUNCHER,
    MCP_CONFIG_REL,
    MCP_PROJECT_REL,
    OPENCODE_CONFIG_REL,
    apply_memory_config,
    dump_json,
    load_catalog,
    load_effective_mcp,
    load_mcp_config,
    mcp_offline_forced,
    read_json_file,
    resolve_path_context,
    resolve_servers,
)
from ..model import PlannedFile, ProjectConfig, RenderPlan
from ..plan import apply_plan


def _load_target_config(pathctx: Dict[str, Any], repo_abs: str):
    target_path = pathctx.get("targets_path") or find_targets_path(repo_abs)
    if not target_path:
        return None
    try:
        cfg, _, _ = load_targets_from_path(target_path)
        return cfg
    except ConfigError:
        return None


def _public_entry(entry: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "name": entry.get("name"),
        "builtin": bool(entry.get("builtin")),
        "kind": entry.get("kind"),
        "enabled": bool(entry.get("enabled")),
        "default_enabled": bool(entry.get("default_enabled")),
        "source": entry.get("source"),
        "type": entry.get("type"),
        "requires": list(entry.get("requires") or []),
        "dependencies": entry.get("dependencies") or {},
        "available": bool(entry.get("available")),
        "explicit_command": bool(entry.get("explicit_command")),
        "allow_fetch": bool(entry.get("allow_fetch", True)),
        "command": list(entry.get("command") or []),
        "url": entry.get("url"),
        "version": entry.get("version"),
        "provider": entry.get("provider"),
        "env_keys": list(entry.get("env_keys") or []),
        "valid": bool(entry.get("valid")),
        "error": entry.get("error"),
    }


def _config_summary(config, pathctx: Dict[str, Any], resolved: List[Dict[str, Any]]) -> Dict[str, Any]:
    config_path = None
    if config.found and config.path:
        try:
            config_path = os.path.relpath(config.path, pathctx["repo_abs"]).replace(os.sep, "/")
        except ValueError:
            config_path = config.path
    return {
        "path": config_path,
        "present": bool(config.found),
        "schema": config.schema,
        "legacy_schema": bool(config.legacy),
        "launcher": config.launcher,
        "allow_fetch": bool(config.allow_fetch),
        "offline_forced": bool(mcp_offline_forced()),
        "total": len(resolved),
        "enabled": [e["name"] for e in resolved if e.get("enabled")],
        "disabled": [e["name"] for e in resolved if not e.get("enabled")],
        "custom": [e["name"] for e in resolved if not e.get("builtin")],
    }


def collect_mcp_list(
    repo: str,
    source: Optional[str] = None,
    target_root: Optional[str] = None,
    targets: Optional[str] = None,
) -> Dict[str, Any]:
    pathctx = resolve_path_context(repo, source=source, target_root=target_root, targets=targets)
    catalog = load_catalog()
    config = load_effective_mcp(pathctx)
    target_cfg = _load_target_config(pathctx, pathctx["repo_abs"])
    if target_cfg is not None:
        config = apply_memory_config(config, target_cfg.memory)
    resolved = resolve_servers(catalog, config, pathctx["target_root"])
    config_info = _config_summary(config, pathctx, resolved)
    return {
        "repo": pathctx["repo_abs"],
        "catalog_schema": catalog.get("schema", 2),
        "config_path": config_info.get("path"),
        "config_present": config_info.get("present"),
        "legacy_schema": config_info.get("legacy_schema"),
        "launcher": config.launcher,
        "allow_fetch": bool(config.allow_fetch),
        "offline_forced": bool(mcp_offline_forced()),
        "servers": [_public_entry(entry) for entry in resolved],
    }


def collect_mcp_status(
    repo: str,
    source: Optional[str] = None,
    target_root: Optional[str] = None,
    targets: Optional[str] = None,
) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
    pathctx = resolve_path_context(repo_abs, source=source, target_root=target_root, targets=targets)
    catalog = load_catalog()
    config = load_effective_mcp(pathctx)
    target_cfg = _load_target_config(pathctx, repo_abs)
    if target_cfg is not None:
        config = apply_memory_config(config, target_cfg.memory)
    resolved = resolve_servers(catalog, config, pathctx["target_root"])
    initialized = find_targets_path(repo_abs) is not None
    gate_ctx = GateContext(
        repo=repo_abs,
        config=target_cfg or ProjectConfig(),
        options={"source": source, "target_root": target_root, "targets": targets},
    )
    findings = McpGate().validate(gate_ctx)
    finding_dicts = [f.to_dict() for f in findings]
    target_root_abs = pathctx["target_root"]
    mcp_json_exists = os.path.isfile(os.path.join(target_root_abs, MCP_PROJECT_REL))
    opencode_exists = os.path.isfile(os.path.join(target_root_abs, OPENCODE_CONFIG_REL))
    mcp_json_errors = [
        f for f in findings if f.path == MCP_PROJECT_REL and f.severity == "error"
    ]
    opencode_errors = [
        f for f in findings if f.path == OPENCODE_CONFIG_REL and f.severity == "error"
    ]
    consistent = not any(f.severity == "error" for f in findings)
    return {
        "repo": repo_abs,
        "initialized": bool(initialized),
        "config": _config_summary(config, pathctx, resolved),
        "servers": [_public_entry(entry) for entry in resolved],
        "generated": {
            "mcp_json": {
                "path": MCP_PROJECT_REL,
                "exists": mcp_json_exists,
                "consistent": bool(mcp_json_exists and not mcp_json_errors),
            },
            "opencode": {
                "path": OPENCODE_CONFIG_REL,
                "exists": opencode_exists,
                "consistent": bool(opencode_exists and not opencode_errors),
            },
        },
        "findings": finding_dicts,
        "consistent": consistent,
        "ok": consistent,
    }


def set_mcp_enabled(repo: str, name: str, enabled: bool, tr: Translator) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
    if not os.path.isdir(repo_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=repo_abs))
    targets_file = find_targets_path(repo_abs)
    config_path = os.path.join(repo_abs, MCP_CONFIG_REL)
    if targets_file is None or not os.path.isfile(config_path):
        raise ConfigError(tr.t("err.mcp_uninitialized", repo=repo_abs))
    forbidden: List[str] = []
    targets_cfg = None
    try:
        targets_cfg, _, _ = load_targets_from_path(targets_file)
        forbidden = list(targets_cfg.forbidden_paths)
    except ConfigError:
        pass
    catalog = load_catalog()
    config = load_mcp_config(config_path)
    if config.legacy:
        raise ConfigError(tr.t("err.mcp_legacy_write"))
    if (
        targets_cfg is not None
        and targets_cfg.memory.mcp_enabled
        and name == targets_cfg.memory.mcp_server
    ):
        raise ConfigError(
            "MCP server %r is generated from targets.json memory; change the memory backend or mcp_server instead"
            % name
        )
    catalog_servers = catalog.get("servers") or {}
    if name not in catalog_servers and name not in config.servers:
        raise ConfigError(tr.t("err.mcp_unknown", name=name))
    raw = read_json_file(config_path)
    if raw is None:
        raise ConfigError(tr.t("err.mcp_uninitialized", repo=repo_abs))
    raw_servers = raw.get("servers")
    if not isinstance(raw_servers, dict):
        raw_servers = {}
    new_data: "OrderedDict[str, Any]" = OrderedDict()
    new_data["schema"] = 2
    new_data["launcher"] = raw.get("launcher") or DEFAULT_LAUNCHER
    new_servers: "OrderedDict[str, Any]" = OrderedDict()
    for key, value in raw_servers.items():
        new_servers[key] = value
    item = new_servers.get(name)
    if isinstance(item, dict):
        updated = OrderedDict()
        updated["enabled"] = bool(enabled)
        for key, value in item.items():
            if key != "enabled":
                updated[key] = value
        new_servers[name] = updated
    else:
        new_servers[name] = OrderedDict([("enabled", bool(enabled))])
    new_data["servers"] = new_servers
    for key, value in raw.items():
        if key not in ("schema", "launcher", "servers"):
            new_data[key] = value
    plan = RenderPlan(files=[PlannedFile(MCP_CONFIG_REL, dump_json(new_data), source="mcp")])
    apply_plan(repo_abs, plan, forbidden_paths=forbidden, dry_run=False)
    return {
        "repo": repo_abs,
        "name": name,
        "enabled": bool(enabled),
        "path": MCP_CONFIG_REL,
        "next_steps": ["sync", "check"],
    }
