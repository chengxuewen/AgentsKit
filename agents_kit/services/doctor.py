"""Environment and repository doctor (read-only)."""

from __future__ import annotations

import os
import platform
import sys
from typing import Any, Dict, Optional

from ..config import ConfigError, LOCK_REL, find_targets_path, load_lock, load_targets_from_path
from ..gitutil import is_git_repo
from ..mcp import find_provider_path, load_catalog, load_mcp_config, mcp_offline_forced, probe_dependency
from ..memory import memory_status_summary
from ..runner import dev_override_requested, forbid_dev


def _provider_check(repo_abs: str) -> Dict[str, Any]:
    try:
        catalog = load_catalog()
    except ConfigError:
        catalog = {}
    base = (catalog.get("servers") or {}).get("local-mcap") or {}
    provider, detail, found = find_provider_path({}, base, repo_abs)
    return {
        "name": "provider",
        "ok": bool(found),
        "detail": provider if found and provider else detail,
    }


def collect_doctor(repo: str) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
    py_ok = sys.version_info >= (3, 8)
    node_dep = probe_dependency("node", repo_abs)
    pixi_dep = probe_dependency("pixi", repo_abs)
    chromium_dep = probe_dependency("chromium", repo_abs)
    provider_check = _provider_check(repo_abs)

    targets_path = find_targets_path(repo_abs)
    targets_error: Optional[str] = None
    memory_spec = None
    if targets_path:
        try:
            targets_cfg, _, _ = load_targets_from_path(targets_path)
            memory_spec = targets_cfg.memory
        except ConfigError as exc:
            targets_error = str(exc)
    if not targets_path:
        targets_valid_check: Dict[str, Any] = {
            "name": "targets_valid",
            "ok": True,
            "detail": "not present (optional)",
            "optional": True,
        }
    elif targets_error is not None:
        targets_valid_check = {
            "name": "targets_valid",
            "ok": False,
            "detail": "invalid targets config: %s" % targets_error,
        }
    else:
        targets_valid_check = {"name": "targets_valid", "ok": True, "detail": "valid"}

    mcp_config_path = os.path.join(repo_abs, ".agents", "mcp.json")
    mcp_config_present = os.path.isfile(mcp_config_path)
    mcp_error: Optional[str] = None
    mcp_cfg = None
    if mcp_config_present:
        try:
            mcp_cfg = load_mcp_config(mcp_config_path)
        except ConfigError as exc:
            mcp_error = str(exc)
    if not mcp_config_present:
        mcp_config_check: Dict[str, Any] = {
            "name": "mcp_config_valid",
            "ok": True,
            "detail": "not present (optional)",
            "optional": True,
        }
    elif mcp_error is not None:
        mcp_config_check = {
            "name": "mcp_config_valid",
            "ok": False,
            "detail": "invalid MCP config: %s" % mcp_error,
        }
    else:
        mcp_config_check = {
            "name": "mcp_config_valid",
            "ok": True,
            "detail": "valid (schema %s)" % mcp_cfg.schema,
        }

    if mcp_offline_forced():
        mcp_fetch_detail = "disabled (AGENTS_KIT_MCP_OFFLINE=1)"
        mcp_fetch_ok = True
    elif mcp_error is not None:
        mcp_fetch_detail = "invalid MCP config: %s" % mcp_error
        mcp_fetch_ok = False
    elif mcp_cfg is not None:
        mcp_fetch_detail = (
            "allowed (.agents/mcp.json allow_fetch=true)" if mcp_cfg.allow_fetch else "disabled (offline default; set .agents/mcp.json allow_fetch=true to enable)"
        )
        mcp_fetch_ok = True
    else:
        mcp_fetch_detail = "allowed (default)"
        mcp_fetch_ok = True

    lock_path = os.path.join(repo_abs, LOCK_REL)
    lock_present = os.path.isfile(lock_path)
    lock_error: Optional[str] = None
    if lock_present:
        try:
            load_lock(repo_abs)
        except ConfigError as exc:
            lock_error = str(exc)
    if not lock_present:
        lock_valid_check: Dict[str, Any] = {
            "name": "lock_valid",
            "ok": True,
            "detail": "not present (optional until packs install)",
            "optional": True,
        }
    elif lock_error is not None:
        lock_valid_check = {
            "name": "lock_valid",
            "ok": False,
            "detail": "invalid kit.lock: %s" % lock_error,
        }
    else:
        lock_valid_check = {"name": "lock_valid", "ok": True, "detail": "valid"}

    if targets_error is not None:
        memory_detail = "not checked: invalid targets config"
        memory_ok = True
        memory_optional = True
    else:
        memory = memory_status_summary(repo_abs, memory_spec)
        memory_detail = "backend=%s available=%s" % (
            memory.get("backend"),
            "yes" if memory.get("available") else "no",
        )
        if memory.get("script_present") is not None:
            memory_detail += " script_present=%s" % ("yes" if memory.get("script_present") else "no")
        if memory.get("install_hint"):
            memory_detail += " install=%s" % memory.get("install_hint")
        if memory.get("note"):
            memory_detail += " note=%s" % memory.get("note")
        memory_ok = bool(memory.get("available") is not False)
        memory_optional = True

    checks = [
        {
            "name": "python>=3.8",
            "ok": bool(py_ok),
            "detail": platform.python_version(),
        },
        {"name": "repo_exists", "ok": os.path.isdir(repo_abs), "detail": repo_abs},
        {"name": "git_repo", "ok": is_git_repo(repo_abs), "detail": repo_abs},
        {
            "name": "targets_present",
            "ok": targets_path is not None,
            "detail": targets_path or "-",
        },
        targets_valid_check,
        {
            "name": "kit_lock_present",
            "ok": lock_present,
            "detail": lock_path if lock_present else "%s (not present; optional)" % lock_path,
            "optional": True,
        },
        lock_valid_check,
        {
            "name": "dev_override",
            "ok": not dev_override_requested(),
            "detail": "dev override active" if dev_override_requested() else "none",
        },
        {
            "name": "forbid_dev",
            "ok": True,
            "detail": "AGENTS_KIT_FORBID_DEV=1" if forbid_dev() else "off",
        },
        {"name": "node", "ok": bool(node_dep["ok"]), "detail": node_dep["detail"], "optional": True},
        {"name": "pixi", "ok": bool(pixi_dep["ok"]), "detail": pixi_dep["detail"], "optional": True},
        {"name": "chromium", "ok": bool(chromium_dep["ok"]), "detail": chromium_dep["detail"], "optional": True},
        {
            "name": "provider",
            "ok": bool(provider_check["ok"]),
            "detail": provider_check["detail"],
            "optional": True,
        },
        mcp_config_check,
        {
            "name": "mcp_fetch",
            "ok": bool(mcp_fetch_ok),
            "detail": mcp_fetch_detail,
            "optional": True,
        },
        {
            "name": "memory",
            "ok": bool(memory_ok),
            "detail": memory_detail,
            "optional": bool(memory_optional),
        },
    ]
    return {
        "repo": repo_abs,
        "checks": checks,
        "ok": all(c["ok"] for c in checks if c["name"] != "targets_present" and not c.get("optional")),
    }
