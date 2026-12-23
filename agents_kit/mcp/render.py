"""MCP/OpenCode rendering, JSONC parsing and generated-layer expectations."""

from __future__ import annotations

import json
import os
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple

from ..config import ConfigError
from ..layout import PathContext
from .catalog import mcp_offline_forced
from .config import McpConfig
from .constants import (
    GENERATED_HEADER,
    MCP_CONFIG_REL,
    MCP_LOCAL_REL,
    MCP_PROJECT_REL,
    OPENCODE_CONFIG_REL,
    OPENCODE_JSONC_REL,
    OPENCODE_MCP_FORMATS,
)
from .launcher import entry_uses_launcher, launcher_invocation

def dump_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def render_mcp_json(resolved: List[Dict[str, Any]], launcher: str) -> str:
    servers: "OrderedDict[str, Any]" = OrderedDict()
    for entry in resolved:
        if not entry.get("enabled"):
            continue
        name = entry["name"]
        item: "OrderedDict[str, Any]" = OrderedDict()
        if entry_uses_launcher(entry):
            invocation = launcher_invocation(launcher, name)
            item["type"] = "stdio"
            item["command"] = invocation[0]
            item["args"] = invocation[1:]
        elif entry.get("type") == "remote":
            item["type"] = "remote"
            item["url"] = entry.get("url") or ""
        else:
            command = list(entry.get("command") or [])
            if not command:
                continue
            item["type"] = "stdio"
            item["command"] = command[0]
            if len(command) > 1:
                item["args"] = command[1:]
            else:
                item["args"] = []
            and_env = entry.get("env") or {}
            if and_env:
                item["env"] = OrderedDict((str(k), str(v)) for k, v in and_env.items())
        servers[name] = item
    data: "OrderedDict[str, Any]" = OrderedDict()
    data["$comment"] = GENERATED_HEADER
    data["mcpServers"] = servers
    return dump_json(data)


def parse_jsonc(text: str, label: str = "JSONC") -> Tuple[Any, bool]:
    """Parse JSON with // and /* */ comments and trailing commas.

    Returns (data, had_comments_or_trailing_commas). String contents are never
    modified; comment/whitespace removal preserves line structure reasonably.
    """
    chars: List[str] = []
    i = 0
    n = len(text)
    in_string = False
    escape = False
    had_special = False
    while i < n:
        ch = text[i]
        if in_string:
            chars.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            chars.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            had_special = True
            i += 2
            while i < n and text[i] not in "\r\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            had_special = True
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] in "\r\n":
                    chars.append(text[i])
                i += 1
            i += 2 if i + 1 < n else 0
            continue
        chars.append(ch)
        i += 1
    stripped = "".join(chars)
    cleaned: List[str] = []
    i = 0
    n = len(stripped)
    in_string = False
    escape = False
    while i < n:
        ch = stripped[i]
        if in_string:
            cleaned.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            cleaned.append(ch)
            i += 1
            continue
        if ch == ",":
            j = i + 1
            while j < n and stripped[j] in " \t\r\n":
                j += 1
            if j < n and stripped[j] in "}]":
                had_special = True
                i += 1
                continue
        cleaned.append(ch)
        i += 1
    try:
        return json.loads("".join(cleaned)), had_special
    except ValueError as exc:
        raise ConfigError("invalid JSON/JSONC in %s: %s" % (label, exc))


def read_opencode_config(path: str) -> Tuple[Optional[Dict[str, Any]], bool]:
    """Read an OpenCode JSON/JSONC config; returns (data, had_comments_or_trailing)."""
    if not os.path.isfile(path):
        return None, False
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigError("cannot read %s: %s" % (path, exc))
    data, had_special = parse_jsonc(text, path)
    if not isinstance(data, dict):
        raise ConfigError("%s must contain a JSON object" % path)
    return data, had_special


def _safe_rel_path(value: str, label: str) -> str:
    text = str(value).replace("\\", "/")
    parts = text.split("/") if text else []
    if (
        not text
        or text.startswith("/")
        or any(part in ("", ".", "..") for part in parts)
        or ":" in parts[0]
    ):
        raise ConfigError("%s must be a safe repository-relative path: %s" % (label, value))
    return text


def opencode_config_rel(config: Optional[Any] = None, target_root: Optional[str] = None) -> str:
    """Resolve the OpenCode config path, honoring host.file and .jsonc fallback."""
    configured: Optional[str] = None
    if config is not None:
        enabled = getattr(config, "enabled_hosts", None)
        hosts = enabled() if callable(enabled) else []
        for host in hosts:
            if getattr(host, "kind", None) == "opencode":
                raw_file = getattr(host, "file", None)
                if raw_file:
                    configured = _safe_rel_path(str(raw_file), "opencode host file")
                break
    if configured:
        if target_root and configured == OPENCODE_CONFIG_REL:
            json_path = os.path.join(target_root, *configured.split("/"))
            jsonc_path = os.path.join(target_root, *OPENCODE_JSONC_REL.split("/"))
            if not os.path.isfile(json_path) and os.path.isfile(jsonc_path):
                return OPENCODE_JSONC_REL
        return configured
    if target_root:
        json_path = os.path.join(target_root, *OPENCODE_CONFIG_REL.split("/"))
        jsonc_path = os.path.join(target_root, *OPENCODE_JSONC_REL.split("/"))
        if not os.path.isfile(json_path) and os.path.isfile(jsonc_path):
            return OPENCODE_JSONC_REL
    return OPENCODE_CONFIG_REL


def opencode_mcp_format_policy(config: Optional[Any] = None) -> str:
    if config is not None:
        enabled = getattr(config, "enabled_hosts", None)
        hosts = enabled() if callable(enabled) else []
        for host in hosts:
            if getattr(host, "kind", None) == "opencode":
                extra = getattr(host, "extra", {}) or {}
                value = str(extra.get("mcp_format", "auto") or "auto").strip().lower()
                if value not in OPENCODE_MCP_FORMATS:
                    raise ConfigError("opencode host mcp_format must be one of auto, v1, v2 (got %r)" % value)
                return value
    return "auto"


def opencode_server_map(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(data, dict):
        return {}
    mcp = data.get("mcp")
    if mcp is None:
        return {}
    if not isinstance(mcp, dict):
        raise ConfigError("opencode mcp config must be an object")
    if "servers" in mcp:
        servers = mcp.get("servers")
        if not isinstance(servers, dict):
            raise ConfigError("opencode mcp.servers must be an object")
        return servers
    return mcp


def resolve_opencode_format(policy: str, existing: Optional[Dict[str, Any]]) -> str:
    value = str(policy or "auto").strip().lower()
    if value not in OPENCODE_MCP_FORMATS:
        raise ConfigError("opencode mcp_format must be one of auto, v1, v2 (got %r)" % policy)
    if value in ("v1", "v2"):
        return value
    if isinstance(existing, dict):
        mcp = existing.get("mcp")
        if mcp is not None and not isinstance(mcp, dict):
            raise ConfigError("opencode mcp config must be an object")
        if isinstance(mcp, dict):
            return "v2" if "servers" in mcp else "v1"
    return "v2"


def _detect_opencode_style(existing: Dict[str, Any], fmt: str = "v1") -> str:
    mcp = existing.get("mcp")
    servers = mcp
    if fmt == "v2" and isinstance(mcp, dict) and isinstance(mcp.get("servers"), dict):
        servers = mcp.get("servers")
    if isinstance(servers, dict):
        for item in servers.values():
            if isinstance(item, dict):
                value = item.get("type")
                if value == "stdio":
                    return "stdio"
                if value == "local":
                    return "local"
    return "local"


def _opencode_item(entry: Dict[str, Any], style: str, launcher: str, fmt: str) -> Optional["OrderedDict[str, Any]"]:
    item: "OrderedDict[str, Any]" = OrderedDict()
    if entry_uses_launcher(entry):
        item["type"] = style
        if fmt == "v1":
            item["enabled"] = True
        item["command"] = launcher_invocation(launcher, entry["name"])
    elif entry.get("type") == "remote":
        item["type"] = "remote"
        if fmt == "v1":
            item["enabled"] = True
        item["url"] = entry.get("url") or ""
    else:
        command = list(entry.get("command") or [])
        if not command:
            return None
        item["type"] = style
        if fmt == "v1":
            item["enabled"] = True
        item["command"] = command
        env = entry.get("env") or {}
        if env:
            item["environment"] = OrderedDict((str(k), str(v)) for k, v in env.items())
    return item


def render_opencode_config(
    existing: Optional[Dict[str, Any]],
    resolved: List[Dict[str, Any]],
    launcher: str,
    mcp_format: str = "auto",
) -> str:
    if existing is not None and not isinstance(existing, dict):
        raise ConfigError("opencode config must contain a JSON object")
    fmt = resolve_opencode_format(mcp_format, existing)
    if existing is None:
        config: "OrderedDict[str, Any]" = OrderedDict()
        config["$schema"] = "https://opencode.ai/config.json"
        config["$comment"] = GENERATED_HEADER
        style = "local"
    else:
        config = OrderedDict()
        for key, value in existing.items():
            if key != "mcp":
                config[key] = value
        style = _detect_opencode_style(existing, fmt)
    if fmt == "v1":
        mcp: "OrderedDict[str, Any]" = OrderedDict()
        for entry in resolved:
            if not entry.get("enabled"):
                continue
            item = _opencode_item(entry, style, launcher, fmt)
            if item is not None:
                mcp[entry["name"]] = item
        config["mcp"] = mcp
    else:
        existing_mcp = existing.get("mcp") if isinstance(existing, dict) and isinstance(existing.get("mcp"), dict) else {}
        extra_mcp: "OrderedDict[str, Any]" = OrderedDict()
        if isinstance(existing_mcp.get("servers"), dict):
            for key, value in existing_mcp.items():
                if key != "servers":
                    extra_mcp[key] = value
        servers: "OrderedDict[str, Any]" = OrderedDict()
        for entry in resolved:
            if not entry.get("enabled"):
                continue
            item = _opencode_item(entry, style, launcher, fmt)
            if item is not None:
                servers[entry["name"]] = item
        mcp = extra_mcp
        mcp["servers"] = servers
        config["mcp"] = mcp
    return dump_json(config)


def render_opencode_target(
    target_root: str,
    opencode_rel: str,
    resolved: List[Dict[str, Any]],
    launcher: str,
    mcp_format: str = "auto",
) -> str:
    path = os.path.join(target_root, *opencode_rel.split("/"))
    existing, had_special = read_opencode_config(path)
    if existing is not None and opencode_rel.lower().endswith(".jsonc") and had_special:
        raise ConfigError(
            "refusing to rewrite %s: JSONC comments/trailing commas cannot be preserved; "
            "use a pure JSON opencode config or remove comments before syncing" % opencode_rel
        )
    return render_opencode_config(existing, resolved, launcher, mcp_format=mcp_format)


def unmanaged_mcp_entries(
    target_root: str,
    opencode_rel: str,
    managed_names: List[str],
    existing_opencode: Optional[Dict[str, Any]] = None,
) -> Dict[str, List[str]]:
    managed = set(str(name) for name in managed_names)
    found: "OrderedDict[str, List[str]]" = OrderedDict()
    mcp_path = os.path.join(target_root, *MCP_PROJECT_REL.split("/"))
    existing_mcp = read_json_file(mcp_path)
    if isinstance(existing_mcp, dict):
        servers = existing_mcp.get("mcpServers")
        if servers is not None and not isinstance(servers, dict):
            raise ConfigError("%s mcpServers must be an object" % MCP_PROJECT_REL)
        if isinstance(servers, dict):
            extra = sorted(str(name) for name in servers.keys() if str(name) not in managed)
            if extra:
                found[MCP_PROJECT_REL] = extra
    if existing_opencode is None:
        opencode_path = os.path.join(target_root, *opencode_rel.split("/"))
        if os.path.isfile(opencode_path):
            existing_opencode, _special = read_opencode_config(opencode_path)
    if isinstance(existing_opencode, dict):
        servers = opencode_server_map(existing_opencode)
        extra = sorted(str(name) for name in servers.keys() if str(name) not in managed)
        if extra:
            found[opencode_rel] = extra
    return dict(found)


def read_json_file(path: str) -> Optional[Dict[str, Any]]:
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        raise ConfigError("cannot read %s: %s" % (path, exc))
    except ValueError as exc:
        raise ConfigError("invalid JSON in %s: %s" % (path, exc))
    if not isinstance(data, dict):
        raise ConfigError("%s must contain a JSON object" % path)
    return data


def expected_generated_files(
    target_root: str,
    config: McpConfig,
    resolved: List[Dict[str, Any]],
    existing_opencode: Optional[Dict[str, Any]] = None,
    opencode_rel: str = OPENCODE_CONFIG_REL,
    mcp_format: str = "auto",
) -> Dict[str, str]:
    """Compute deterministic MCP-generated layer files relative to target root."""
    files: Dict[str, str] = OrderedDict()
    files[MCP_PROJECT_REL] = render_mcp_json(resolved, config.launcher)
    files[opencode_rel] = render_opencode_target(
        target_root, opencode_rel, resolved, config.launcher, mcp_format=mcp_format
    )
    return files


def mcp_summary(pathctx: PathContext, catalog: Dict[str, Any], config: McpConfig, resolved: List[Dict[str, Any]]) -> Dict[str, Any]:
    enabled = [entry["name"] for entry in resolved if entry.get("enabled")]
    disabled = [entry["name"] for entry in resolved if not entry.get("enabled")]
    custom = [entry["name"] for entry in resolved if not entry.get("builtin")]
    target_root = pathctx.target_root
    config_path = None
    if config.found and config.path:
        try:
            config_path = os.path.relpath(config.path, pathctx.repo_abs).replace(os.sep, "/")
        except ValueError:
            config_path = config.path.replace(os.sep, "/")
    return {
        "config_path": config_path,
        "config_present": bool(config.found),
        "schema": config.schema,
        "legacy_schema": bool(config.legacy),
        "launcher": config.launcher,
        "allow_fetch": bool(config.allow_fetch),
        "offline_forced": bool(mcp_offline_forced()),
        "total": len(resolved),
        "enabled": enabled,
        "disabled": disabled,
        "custom": custom,
        "generated": {
            "mcp_json": os.path.isfile(os.path.join(target_root, MCP_PROJECT_REL)),
            "opencode": os.path.isfile(
                os.path.join(target_root, *opencode_config_rel(None, target_root).split("/"))
            ),
        },
    }
