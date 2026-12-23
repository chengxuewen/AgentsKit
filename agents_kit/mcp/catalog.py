"""MCP catalog loading and offline/fetch policy helpers."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

from .. import resources
from ..config import ConfigError
from .constants import CATALOG_REL

def kit_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mcp_offline_forced() -> bool:
    """True when AGENTS_KIT_MCP_OFFLINE forces launcher fetch off."""
    value = os.environ.get("AGENTS_KIT_MCP_OFFLINE", "").strip().lower()
    return value in ("1", "true", "yes", "on")


def _catalog_override() -> str:
    return os.environ.get("AGENTS_KIT_MCP_CATALOG", "")


def catalog_path() -> str:
    override = _catalog_override()
    if override:
        return override
    return os.path.join(kit_root(), CATALOG_REL)


def _parse_catalog(raw: str, label: str) -> Dict[str, Any]:
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise ConfigError("invalid JSON in MCP catalog %s: %s" % (label, exc))
    if not isinstance(data, dict):
        raise ConfigError("MCP catalog must contain a JSON object")
    schema = data.get("schema")
    if not isinstance(schema, int) or isinstance(schema, bool) or schema != 2:
        raise ConfigError("unsupported MCP catalog schema: %r" % (schema,))
    servers = data.get("servers")
    if not isinstance(servers, dict):
        raise ConfigError("MCP catalog servers must be an object")
    for name, item in servers.items():
        if not isinstance(item, dict):
            raise ConfigError("MCP catalog server %r must be an object" % (name,))
    return data


def load_catalog(path: Optional[str] = None) -> Dict[str, Any]:
    """Load the built-in MCP catalog (schema 2)."""
    if path:
        try:
            with open(path, encoding="utf-8") as handle:
                return _parse_catalog(handle.read(), path)
        except ConfigError:
            raise
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            raise ConfigError("cannot read MCP catalog %s: %s" % (path, exc))
    override = _catalog_override()
    if override:
        try:
            with open(override, encoding="utf-8") as handle:
                return _parse_catalog(handle.read(), override)
        except ConfigError:
            raise
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            raise ConfigError("cannot read MCP catalog %s: %s" % (override, exc))
    try:
        raw = resources.read_text(CATALOG_REL)
    except ConfigError:
        raise
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise ConfigError("cannot read MCP catalog %s: %s" % (CATALOG_REL, exc))
    return _parse_catalog(raw, CATALOG_REL)
