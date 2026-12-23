"""MCP launcher templates, platform invocation and secret scanning."""

from __future__ import annotations

import json
import os
from collections import OrderedDict
from typing import Any, Dict, List, Optional

from .. import resources
from ..config import ConfigError
from .constants import (
    CATALOG_PLACEHOLDER,
    DEFAULT_LAUNCHER,
    IGNORED_SECRET_VALUES,
    LAUNCHER_CMD_REL,
    LAUNCHER_CMD_TEMPLATE_REL,
    LAUNCHER_PY_REL,
    LAUNCHER_SH_REL,
    LAUNCHER_SH_TEMPLATE_REL,
    LAUNCHER_TEMPLATE_REL,
    SENSITIVE_KEY_PARTS,
)

def entry_uses_launcher(entry: Dict[str, Any]) -> bool:
    """Built-ins normally dispatch through the thin launcher.

    An explicit project command override is rendered directly so legacy
    schema 1 configs and custom command overrides keep working even without
    the launcher script.
    """
    return bool(entry.get("builtin")) and entry.get("type") != "remote" and not entry.get("explicit_command")


def effective_launcher(launcher: str, is_windows: Optional[bool] = None) -> str:
    """Return the platform-appropriate launcher path.

    POSIX uses the ``.sh`` wrapper; Windows uses the ``.cmd`` wrapper.
    Custom launcher paths are preserved except for the POSIX/Windows suffix
    swap, so a config can stay shared across platforms.
    """
    if is_windows is None:
        is_windows = os.name == "nt"
    path = str(launcher or DEFAULT_LAUNCHER)
    low = path.lower()
    if is_windows and low.endswith(".sh"):
        path = path[:-3] + ".cmd"
    elif not is_windows and low.endswith(".cmd"):
        path = path[:-4] + ".sh"
    if is_windows:
        path = path.replace("/", "\\")
    else:
        path = path.replace("\\", "/")
    return path


def launcher_invocation(launcher: str, name: str, is_windows: Optional[bool] = None) -> List[str]:
    """Return the argv prefix used to dispatch one built-in via the launcher."""
    if is_windows is None:
        is_windows = os.name == "nt"
    path = effective_launcher(launcher, is_windows=is_windows)
    if is_windows:
        # ``.cmd`` files are executed through cmd.exe on Windows.
        return ["cmd", "/c", path, name]
    return [path, name]


def mcap_provider_satisfied(entry: Dict[str, Any]) -> bool:
    if entry.get("name") != "local-mcap":
        return True
    if entry.get("explicit_command"):
        return True
    if entry.get("provider_found"):
        return True
    provider = entry.get("provider")
    if provider and os.path.isfile(provider):
        return True
    return bool(entry.get("dependencies", {}).get("provider", {}).get("ok"))


def collect_secret_values(data: Any) -> List[str]:
    """Collect potentially secret string values from a local override config."""
    values: List[str] = []

    def _add(value: Any) -> None:
        if isinstance(value, str):
            text = value.strip()
            if len(text) >= 3 and text.lower() not in IGNORED_SECRET_VALUES and text not in values:
                values.append(text)

    def _walk(node: Any, sensitive_context: bool) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                key_low = str(key).lower()
                if key_low in ("enabled", "type", "kind"):
                    continue
                sensitive = sensitive_context or key_low in ("env", "environment", "headers") or any(
                    part in key_low for part in SENSITIVE_KEY_PARTS
                )
                _walk(value, sensitive)
        elif isinstance(node, list):
            for item in node:
                _walk(item, sensitive_context)
        else:
            if sensitive_context:
                _add(node)

    _walk(data, False)
    return values


def has_sensitive_env(env: Any) -> bool:
    if not isinstance(env, dict):
        return False
    for key, value in env.items():
        key_low = str(key).lower()
        if any(part in key_low for part in SENSITIVE_KEY_PARTS):
            if isinstance(value, str) and value.strip() and value.strip().lower() not in IGNORED_SECRET_VALUES:
                return True
    return False


def _read_template(rel_path: str) -> str:
    try:
        return resources.read_text(rel_path)
    except (OSError, ValueError) as exc:
        raise ConfigError("cannot read MCP launcher template %s: %s" % (rel_path, exc))


def render_launchers(catalog: Dict[str, Any]) -> "OrderedDict[str, str]":
    """Materialize cross-platform launcher files (Python core + sh/cmd wrappers)."""
    catalog_json = json.dumps(catalog.get("servers") or {}, ensure_ascii=False, sort_keys=True)
    if "'''" in catalog_json:
        raise ConfigError("MCP catalog contains unsupported quote sequence for launcher template")
    launchers: "OrderedDict[str, str]" = OrderedDict()
    launchers[LAUNCHER_PY_REL] = _read_template(LAUNCHER_TEMPLATE_REL).replace(CATALOG_PLACEHOLDER, catalog_json)
    launchers[LAUNCHER_SH_REL] = _read_template(LAUNCHER_SH_TEMPLATE_REL)
    launchers[LAUNCHER_CMD_REL] = _read_template(LAUNCHER_CMD_TEMPLATE_REL)
    return launchers


def render_launcher(catalog: Dict[str, Any]) -> str:
    """Backward-compatible helper returning the POSIX launcher wrapper text."""
    return render_launchers(catalog)[LAUNCHER_SH_REL]
