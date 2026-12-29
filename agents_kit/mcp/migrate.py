"""Legacy schema-1 and imported MCP entry conversion helpers."""

from __future__ import annotations

import copy
from collections import OrderedDict
from typing import Any, Dict, List, Optional

from ..config import ConfigError
from .config import _validate_server_entry
from .constants import DEFAULT_LAUNCHER

def normalize_imported_server(name: str, item: Any) -> Dict[str, Any]:
    """Convert an existing generated MCP entry into a schema-2 source entry."""
    if not isinstance(item, dict):
        raise ConfigError("cannot import MCP server %r: entry must be an object" % name)
    enabled = True
    if isinstance(item.get("enabled"), bool):
        enabled = item["enabled"]
    if isinstance(item.get("disabled"), bool):
        enabled = not item["disabled"]
    raw_type = item.get("type")
    if "env" in item:
        env = item.get("env")
    elif "environment" in item:
        env = item.get("environment")
    else:
        env = None
    if env is not None:
        if not isinstance(env, dict) or not all(
            isinstance(key, str) and isinstance(value, str) for key, value in env.items()
        ):
            raise ConfigError("cannot import MCP server %r: env must map strings to strings" % name)
    out: "OrderedDict[str, Any]" = OrderedDict()
    out["enabled"] = bool(enabled)
    is_remote = raw_type in ("remote", "http") or (item.get("url") and not item.get("command"))
    if is_remote:
        url = item.get("url")
        if not isinstance(url, str) or not url.strip():
            raise ConfigError("cannot import MCP server %r: remote entry has no url" % name)
        out["type"] = "remote"
        out["url"] = url
    else:
        command_raw = item.get("command")
        args_raw = item.get("args")
        args: List[str] = []
        if args_raw is not None:
            if not isinstance(args_raw, list) or not all(isinstance(value, str) for value in args_raw):
                raise ConfigError("cannot import MCP server %r: args must be a list of strings" % name)
            args.extend(args_raw)
        if isinstance(command_raw, list):
            if not command_raw or not all(isinstance(value, str) for value in command_raw):
                raise ConfigError("cannot import MCP server %r: invalid command list" % name)
            command = command_raw[0]
            args = list(command_raw[1:]) + args
        elif isinstance(command_raw, str) and command_raw.strip():
            command = command_raw
        else:
            raise ConfigError("cannot import MCP server %r: entry has no command/url" % name)
        out["type"] = "stdio"
        out["command"] = command
        if args:
            out["args"] = args
    if env:
        out["env"] = OrderedDict((str(key), str(value)) for key, value in env.items())
    if isinstance(item.get("allow_fetch"), bool):
        out["allow_fetch"] = item["allow_fetch"]
    _validate_server_entry(name, out)
    return dict(out)


def mcp_entry_from_schema1(item: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(item, dict):
        raise ConfigError("legacy MCP server entry must be an object")
    converted: Dict[str, Any] = OrderedDict()
    converted["enabled"] = bool(item.get("enabled", True))
    if "type" in item and item.get("type"):
        converted["type"] = item.get("type")
    if "command" in item:
        converted["command"] = item.get("command")
    if "args" in item:
        args_raw = item.get("args")
        if args_raw is None:
            args_raw = []
        if not isinstance(args_raw, list) or not all(isinstance(value, str) for value in args_raw):
            raise ConfigError("legacy MCP server args must be a list of strings")
        converted["args"] = list(args_raw)
    env_raw = item.get("env") if "env" in item else item.get("environment")
    if env_raw is not None:
        if not isinstance(env_raw, dict) or not all(
            isinstance(key, str) and isinstance(value, str) for key, value in env_raw.items()
        ):
            raise ConfigError("legacy MCP server env must map strings to strings")
        converted["env"] = dict(env_raw)
    if "url" in item:
        url_raw = item.get("url")
        if url_raw is not None and (not isinstance(url_raw, str) or not url_raw.strip()):
            raise ConfigError("legacy MCP server url must be a non-empty string")
        converted["url"] = url_raw
    for key, value in item.items():
        if key not in ("enabled", "type", "command", "args", "env", "environment", "url"):
            converted[key] = copy.deepcopy(value)
    return converted


def migrate_schema1_to_schema2(data: Dict[str, Any], catalog: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Convert legacy mcpServers config into schema 2 servers mapping.

    When a catalog is provided, built-ins absent from the legacy file are made
    explicitly disabled so schema 2 defaults do not silently enable them.
    """
    raw_servers = data.get("mcpServers")
    if not isinstance(raw_servers, dict):
        raise ConfigError("legacy .agents/mcp.json requires an mcpServers object")
    servers: "OrderedDict[str, Any]" = OrderedDict()
    for name, item in raw_servers.items():
        if not isinstance(item, dict):
            raise ConfigError("legacy MCP server %r must be an object" % (name,))
        entry = mcp_entry_from_schema1(item)
        _validate_server_entry(str(name), entry)
        servers[str(name)] = entry
    if catalog:
        for name in (catalog.get("servers") or {}):
            if name not in servers:
                servers[name] = OrderedDict([("enabled", False)])
    out: "OrderedDict[str, Any]" = OrderedDict()
    out["schema"] = 2
    out["launcher"] = data.get("launcher") or DEFAULT_LAUNCHER
    if isinstance(data.get("allow_fetch"), bool):
        out["allow_fetch"] = data.get("allow_fetch")
    out["servers"] = servers
    return out
