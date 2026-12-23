"""MCP project config loading, validation and memory-server derivation."""

from __future__ import annotations

import copy
import json
import os
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from ..config import ConfigError
from ..layout import PathContext
from ..memory import memory_mcp_entry
from .catalog import load_catalog
from .constants import ALLOWED_TYPES, DEFAULT_LAUNCHER, MCP_CONFIG_REL, MCP_LOCAL_REL, MCP_PROJECT_REL

@dataclass
class McpConfig:
    path: Optional[str] = None
    schema: int = 2
    launcher: str = DEFAULT_LAUNCHER
    allow_fetch: bool = True
    servers: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    sources: Dict[str, str] = field(default_factory=dict)
    legacy: bool = False
    found: bool = False
    raw: Dict[str, Any] = field(default_factory=dict)
    parent_path: Optional[str] = None


def _validate_string_or_list(value: Any) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    return bool(value) and isinstance(value, list) and all(
        isinstance(item, str) and item.strip() for item in value
    )


def _validate_server_entry(name: str, item: Any) -> Dict[str, Any]:
    if not isinstance(item, dict):
        raise ConfigError("MCP server %r must be an object" % (name,))
    if "enabled" in item and not isinstance(item.get("enabled"), bool):
        raise ConfigError("MCP server %r enabled must be a boolean" % (name,))
    if "allow_fetch" in item and not isinstance(item.get("allow_fetch"), bool):
        raise ConfigError("MCP server %r allow_fetch must be a boolean" % (name,))
    if "type" in item and item.get("type") is not None:
        if not isinstance(item.get("type"), str) or item.get("type") not in ALLOWED_TYPES:
            raise ConfigError("MCP server %r has unsupported type %r" % (name, item.get("type")))
    command = item.get("command")
    if command is not None and not _validate_string_or_list(command):
        raise ConfigError("MCP server %r command must be a non-empty string or list of non-empty strings" % (name,))
    for key in ("args", "provider_paths"):
        value = item.get(key)
        if value is not None and (
            not isinstance(value, list) or not all(isinstance(entry, str) for entry in value)
        ):
            raise ConfigError("MCP server %r %s must be a list of strings" % (name, key))
    provider_path = item.get("provider_path")
    if provider_path is not None and not _validate_string_or_list(provider_path):
        raise ConfigError(
            "MCP server %r provider_path must be a non-empty string or list of non-empty strings" % (name,)
        )
    url = item.get("url")
    if url is not None and (not isinstance(url, str) or not url.strip()):
        raise ConfigError("MCP server %r url must be a non-empty string" % (name,))
    for key in ("env", "environment"):
        env = item.get(key)
        if env is not None:
            if not isinstance(env, dict):
                raise ConfigError("MCP server %r %s must be an object" % (name, key))
            if not all(isinstance(env_key, str) and isinstance(value, str) for env_key, value in env.items()):
                raise ConfigError("MCP server %r %s must map strings to strings" % (name, key))
    requires = item.get("requires")
    if requires is not None and (
        not isinstance(requires, list)
        or not all(isinstance(req, str) and req.strip() for req in requires)
    ):
        raise ConfigError("MCP server %r requires must be a list of non-empty strings" % (name,))
    return item


def load_mcp_config(path: str) -> McpConfig:
    """Load one .agents/mcp.json file (schema 2 or legacy schema 1)."""
    if not os.path.isfile(path):
        return McpConfig(path=path, found=False)
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        raise ConfigError("cannot read %s: %s" % (path, exc))
    except ValueError as exc:
        raise ConfigError("invalid JSON in %s: %s" % (path, exc))
    if not isinstance(data, dict):
        raise ConfigError("MCP config %s must contain a JSON object" % path)
    if "schema" in data:
        schema = data.get("schema")
        if not isinstance(schema, int) or isinstance(schema, bool):
            raise ConfigError("MCP config schema must be an integer in %s" % path)
    else:
        schema = 1 if "mcpServers" in data else 2
    if schema not in (1, 2):
        raise ConfigError("unsupported .agents/mcp.json schema %r in %s" % (schema, path))
    legacy = schema == 1 or ("mcpServers" in data and "servers" not in data)
    raw_servers = data.get("mcpServers" if legacy else "servers")
    if raw_servers is None:
        raw_servers = {}
    if not isinstance(raw_servers, dict):
        raise ConfigError("MCP config servers must be an object in %s" % path)
    servers: Dict[str, Dict[str, Any]] = {}
    sources: Dict[str, str] = {}
    for name, item in raw_servers.items():
        if not isinstance(name, str) or not name:
            raise ConfigError("MCP server names must be non-empty strings")
        entry = copy.deepcopy(_validate_server_entry(name, item))
        if legacy and "environment" in entry and "env" not in entry:
            entry["env"] = entry.pop("environment")
        servers[name] = entry
        sources[name] = "legacy" if legacy else "project"
    launcher = data.get("launcher", DEFAULT_LAUNCHER) or DEFAULT_LAUNCHER
    if not isinstance(launcher, str):
        raise ConfigError("MCP config launcher must be a string in %s" % path)
    allow_fetch = data.get("allow_fetch", True)
    if not isinstance(allow_fetch, bool):
        raise ConfigError("MCP config allow_fetch must be a boolean in %s" % path)
    return McpConfig(
        path=path,
        schema=1 if legacy else 2,
        launcher=launcher,
        allow_fetch=allow_fetch,
        servers=servers,
        sources=sources,
        legacy=legacy,
        found=True,
        raw=data,
    )


def merge_server_dict(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if key == "env" and isinstance(value, dict) and isinstance(merged.get("env"), dict):
            env = dict(merged.get("env") or {})
            env.update(value)
            merged["env"] = env
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def load_effective_mcp(pathctx: PathContext) -> McpConfig:
    """Load project MCP config merged with optional parent P-mode override."""
    primary_path = pathctx.primary_config_path
    parent_path = pathctx.parent_config_path
    primary = load_mcp_config(primary_path) if primary_path else McpConfig(found=False, path=primary_path)
    parent = load_mcp_config(parent_path) if parent_path else McpConfig(found=False, path=parent_path)
    if not primary.found and not parent.found:
        return McpConfig(path=primary_path, found=False, parent_path=parent_path)
    if not primary.found and parent.found:
        parent.parent_path = parent_path
        return parent
    if not parent.found:
        config = copy.deepcopy(primary)
        config.parent_path = parent_path
        return config
    servers = copy.deepcopy(primary.servers)
    sources = dict(primary.sources)
    for name, item in parent.servers.items():
        if name in servers:
            servers[name] = merge_server_dict(servers[name], item)
        else:
            servers[name] = copy.deepcopy(item)
        sources[name] = "parent"
    launcher = parent.raw.get("launcher") if parent.raw.get("launcher") else primary.launcher
    allow_fetch = primary.allow_fetch
    if isinstance(parent.raw.get("allow_fetch"), bool):
        allow_fetch = parent.raw.get("allow_fetch")
    legacy = primary.legacy or parent.legacy
    return McpConfig(
        path=primary.path,
        schema=1 if legacy else 2,
        launcher=launcher,
        allow_fetch=allow_fetch,
        servers=servers,
        sources=sources,
        legacy=legacy,
        found=True,
        raw=primary.raw,
        parent_path=parent_path,
    )


def apply_memory_config(config: McpConfig, memory: Optional[Any]) -> McpConfig:
    """Return a copy of McpConfig with a derived memory MCP server (if enabled)."""
    if memory is None or not getattr(memory, "mcp_enabled", False):
        return config
    entry = memory_mcp_entry(memory)
    if not entry:
        return config
    name = str(getattr(memory, "mcp_server", "") or "memory")
    if name in config.servers:
        raise ConfigError(
            "targets memory mcp_server %r collides with a server in .agents/mcp.json; "
            "remove the custom entry or choose another memory.mcp_server" % name
        )
    try:
        catalog_servers = (load_catalog().get("servers") or {})
    except ConfigError:
        catalog_servers = {}
    if name in catalog_servers:
        raise ConfigError(
            "targets memory mcp_server %r collides with a built-in MCP catalog server; choose another memory.mcp_server"
            % name
        )
    cloned = McpConfig(
        path=config.path,
        schema=config.schema,
        launcher=config.launcher,
        allow_fetch=config.allow_fetch,
        servers=copy.deepcopy(config.servers),
        sources=dict(config.sources),
        legacy=config.legacy,
        found=config.found,
        raw=copy.deepcopy(config.raw),
        parent_path=config.parent_path,
    )
    cloned.servers[name] = copy.deepcopy(dict(entry))
    cloned.sources[name] = "memory"
    return cloned
