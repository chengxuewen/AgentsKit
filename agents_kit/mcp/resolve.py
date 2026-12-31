"""MCP server resolution, dependency probing and provider discovery."""

from __future__ import annotations

import copy
import os
import shutil
import sys
from typing import Any, Dict, List, Optional, Tuple

from .catalog import mcp_offline_forced
from .config import McpConfig, merge_server_dict
from .sanitize import sanitize_text

def _which_any(names: List[str]) -> Optional[str]:
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def _has_playwright_chromium() -> Optional[str]:
    env_dir = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    candidates: List[str] = []
    if env_dir:
        candidates.append(env_dir)
    home = os.path.expanduser("~")
    candidates.extend([
        os.path.join(home, ".cache", "ms-playwright"),
        os.path.join(home, "Library", "Caches", "ms-playwright"),
        os.path.join(home, "AppData", "Local", "ms-playwright"),
    ])
    for directory in candidates:
        try:
            if directory and os.path.isdir(directory):
                for entry in os.listdir(directory):
                    if entry.startswith("chromium"):
                        return os.path.join(directory, entry)
        except OSError:
            continue
    chrome = _which_any([
        "chromium",
        "chromium-browser",
        "google-chrome",
        "google-chrome-stable",
        "chrome",
    ])
    if chrome:
        return chrome
    for app in (
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ):
        if os.path.isfile(app):
            return app
    return None


def _configured_provider_path(raw: Dict[str, Any], base: Dict[str, Any]) -> Tuple[Optional[str], bool]:
    """Return (provider_path, explicitly_configured)."""
    explicit: Any = None
    for key in ("provider_path", "provider_script", "script"):
        if raw.get(key):
            explicit = raw.get(key)
            break
    if explicit is None and isinstance(raw.get("provider"), str):
        candidate = raw.get("provider")
        if "/" in candidate or candidate.endswith(".py"):
            explicit = candidate
    if explicit is not None:
        if isinstance(explicit, list):
            return (str(explicit[0]) if explicit else None), True
        return str(explicit), True
    if raw.get("provider_paths"):
        paths = raw.get("provider_paths") or []
    else:
        paths = base.get("provider_paths") or []
    if paths:
        return str(paths[0]), False
    return None, False


def find_provider_path(raw: Dict[str, Any], base: Dict[str, Any], repo: str) -> Tuple[Optional[str], str, bool]:
    """Find a project provider script.

    Returns (relative_or_absolute_path, detail, found). If a provider path was
    explicitly configured but missing, only that path is checked.
    """
    configured, is_explicit = _configured_provider_path(raw, base)
    if is_explicit:
        candidates = [configured] if configured else []
        configured_list = raw.get("provider_path")
        if isinstance(configured_list, list):
            candidates = [str(x) for x in configured_list]
        for candidate in candidates:
            if candidate is None:
                continue
            full = candidate if os.path.isabs(candidate) else os.path.join(repo, candidate)
            if os.path.isfile(full):
                return candidate, candidate, True
        return configured, "configured provider not found: %s" % (configured or "-"), False
    paths = raw.get("provider_paths") if raw.get("provider_paths") else base.get("provider_paths") or []
    for candidate in paths:
        candidate = str(candidate)
        full = candidate if os.path.isabs(candidate) else os.path.join(repo, candidate)
        if os.path.isfile(full):
            return candidate, candidate, True
    hint = str(paths[0]) if paths else "scripts/agents/mcp-mcap.py"
    return None, "provider implementation not found (expected e.g. %s)" % hint, False


def probe_dependency(name: str, repo: str, raw: Optional[Dict[str, Any]] = None, base: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    raw = raw or {}
    base = base or {}
    explicit_command = bool(raw.get("command"))
    if name == "node":
        if explicit_command:
            return {"ok": True, "detail": "explicit command override"}
        path = _which_any(["node", "nodejs"])
        return {"ok": bool(path), "detail": path or "node not found in PATH"}
    if name == "pixi":
        if explicit_command:
            return {"ok": True, "detail": "explicit command override"}
        path = shutil.which("pixi")
        return {"ok": bool(path), "detail": path or "pixi not found in PATH"}
    if name == "chromium":
        if explicit_command:
            return {"ok": True, "detail": "explicit command override"}
        path = _has_playwright_chromium()
        return {"ok": bool(path), "detail": path or "chromium / playwright browser not found"}
    if name == "python3":
        path = shutil.which("python3") or sys.executable
        return {"ok": bool(path), "detail": path or "python3 not found"}
    if name == "provider":
        if explicit_command:
            return {"ok": True, "detail": "explicit command override"}
        provider, detail, found = find_provider_path(raw, base, repo)
        return {"ok": found, "detail": provider if found and provider else detail}
    path = shutil.which(name)
    return {"ok": bool(path), "detail": path or ("%s not found in PATH" % name)}


def _source_for(name: str, config: McpConfig, builtin: bool) -> str:
    if name in config.sources:
        return config.sources[name]
    if builtin:
        return "default"
    return "custom"


def _normalize_command(cmd: Any, args: Any) -> List[str]:
    args_list = [str(x) for x in (args or [])]
    if isinstance(cmd, list):
        return [str(x) for x in cmd] + args_list
    if isinstance(cmd, str) and cmd:
        return [cmd] + args_list
    return []


def _resolve_entry(
    name: str,
    base: Dict[str, Any],
    raw: Optional[Dict[str, Any]],
    source: str,
    repo: str,
    default_allow_fetch: bool = False,
) -> Dict[str, Any]:
    is_builtin = bool(base)
    merged: Dict[str, Any] = {}
    if base:
        apply_base = copy.deepcopy(base)
        apply_base.pop("default_enabled", None)
        apply_base.pop("requires", None)
        merged.update(apply_base)
    if raw:
        merged = merge_server_dict(merged, raw)
    raw = raw or {}
    default_enabled = bool(base.get("default_enabled", True)) if base else True
    enabled = bool(raw.get("enabled", default_enabled)) if raw else default_enabled
    requires = list(base.get("requires") or []) if base else list(raw.get("requires") or [])
    explicit_command = bool(raw.get("command"))
    kind = str(base.get("kind", "custom")) if base else "custom"
    error: Optional[str] = None
    entry_type = "stdio"
    url: Optional[str] = None
    command_list: List[str] = []
    provider_path: Optional[str] = None
    provider_detail = ""
    provider_found = False
    provider_resolved = False

    def _provider():
        nonlocal provider_path, provider_detail, provider_found, provider_resolved
        if not provider_resolved:
            provider_path, provider_detail, provider_found = find_provider_path(raw, base, repo)
            provider_resolved = True
        return provider_path, provider_detail, provider_found

    if is_builtin:
        if raw.get("type") in ("remote", "http") or (raw.get("url") and not raw.get("command")):
            entry_type = "remote"
            url = raw.get("url") or merged.get("url")
        elif kind == "npm":
            args_value = raw.get("args") if "args" in raw else base.get("args", [])
            if raw.get("command"):
                command_list = _normalize_command(raw.get("command"), args_value)
            else:
                pkg = str(merged.get("pkg") or base.get("pkg") or "")
                version = merged.get("version")
                spec = "%s@%s" % (pkg, version) if version else pkg
                command_list = ["npx", "--yes", spec] + [str(x) for x in (args_value or [])]
        elif kind == "pixi":
            args_value = raw.get("args") if "args" in raw else base.get("args", [])
            if raw.get("command"):
                command_list = _normalize_command(raw.get("command"), args_value)
            else:
                pixi_env = str(merged.get("pixi_env") or base.get("pixi_env") or "serena")
                task = str(merged.get("task") or base.get("task") or "mcp-serena")
                command_list = ["pixi", "run", "-e", pixi_env, task] + [str(x) for x in (args_value or [])]
        elif kind == "project":
            args_value = raw.get("args") if "args" in raw else base.get("args", [])
            if raw.get("command"):
                command_list = _normalize_command(raw.get("command"), args_value)
            else:
                provider_path, provider_detail, provider_found = _provider()
                if provider_found and provider_path:
                    python_cmd = "python" if os.name == "nt" else "python3"
                    command_list = [python_cmd, provider_path] + [str(x) for x in (args_value or [])]
                else:
                    command_list = []
        else:
            if raw.get("command"):
                command_list = _normalize_command(raw.get("command"), merged.get("args"))
    else:
        # Custom server entry (no catalog base).
        raw_type = raw.get("type")
        if raw_type in ("remote", "http") or (raw.get("url") and not raw.get("command")):
            entry_type = "remote"
            url = raw.get("url")
            if not url:
                error = "remote MCP server has no url"
        else:
            entry_type = "stdio"
            if raw.get("command"):
                command_list = _normalize_command(raw.get("command"), raw.get("args"))
            elif enabled:
                error = "unknown MCP server is not in catalog and has no command/url"
        if not error and enabled:
            if entry_type == "stdio" and not command_list:
                error = "MCP server requires a command"
            if entry_type == "remote" and not url:
                error = "MCP server requires a url"

    # Unknown non-builtin entries with only enabled flag must error even if disabled.
    if not is_builtin and not raw.get("command") and not raw.get("url"):
        if not error:
            error = "unknown MCP server is not in catalog and has no command/url"

    env = dict(merged.get("env") or {}) if isinstance(merged.get("env"), dict) else {}
    if entry_type == "remote" and url is None:
        url = merged.get("url")
    configured_allow_fetch = default_allow_fetch
    if isinstance(raw.get("allow_fetch"), bool):
        configured_allow_fetch = raw.get("allow_fetch")
    allow_fetch = False if mcp_offline_forced() else bool(configured_allow_fetch)

    dependencies: Dict[str, Dict[str, Any]] = {}
    for req in requires:
        if req == "provider":
            if explicit_command:
                dependencies[req] = {"ok": True, "detail": "explicit command override"}
            else:
                provider_path, provider_detail, provider_found = _provider()
                dependencies[req] = {
                    "ok": provider_found,
                    "detail": provider_path if provider_found and provider_path else provider_detail,
                }
        else:
            dependencies[req] = probe_dependency(req, repo, raw=raw, base=base)
    available = all(bool(item.get("ok")) for item in dependencies.values())

    if is_builtin and kind == "project" and entry_type != "remote" and not explicit_command:
        provider_path, provider_detail, provider_found = _provider()

    return {
        "name": name,
        "builtin": is_builtin,
        "kind": kind,
        "enabled": enabled,
        "default_enabled": default_enabled,
        "source": source,
        "type": entry_type,
        "requires": requires,
        "dependencies": dependencies,
        "available": available,
        "explicit_command": explicit_command,
        "allow_fetch": bool(allow_fetch),
        "command": command_list,
        "url": url,
        "version": merged.get("version"),
        "pixi_env": merged.get("pixi_env") or base.get("pixi_env"),
        "task": merged.get("task") or base.get("task"),
        "provider": provider_path,
        "provider_found": provider_found,
        "env_keys": sorted(str(k) for k in env.keys()),
        "env": env,
        "valid": error is None,
        "error": error,
    }


def resolve_servers(catalog: Dict[str, Any], config: McpConfig, repo: str) -> List[Dict[str, Any]]:
    """Return ordered resolved server entries: catalog order then sorted custom names.

    Schema 2 omits built-ins to keep catalog defaults; legacy schema 1 only
    contains the explicit mcpServers set, so omitted built-ins are not injected.
    """
    catalog_servers = catalog.get("servers") or {}
    resolved: List[Dict[str, Any]] = []
    if config.legacy and config.found:
        catalog_names = [name for name in catalog_servers if name in config.servers]
    else:
        catalog_names = list(catalog_servers.keys())
    for name in catalog_names:
        base = catalog_servers.get(name) or {}
        raw = config.servers.get(name)
        source = _source_for(name, config, bool(base))
        resolved.append(
            _resolve_entry(name, base if isinstance(base, dict) else {}, raw, source, repo, config.allow_fetch)
        )
    custom_names = sorted(n for n in config.servers if n not in catalog_servers)
    for name in custom_names:
        raw = config.servers.get(name)
        source = _source_for(name, config, False)
        resolved.append(_resolve_entry(name, {}, raw, source, repo, config.allow_fetch))
    return resolved
