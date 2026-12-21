"""Environment and repository doctor (read-only)."""

from __future__ import annotations

import os
import platform
import sys
from typing import Any, Dict

from ..config import find_targets_path, LOCK_REL
from ..gitutil import is_git_repo
from ..mcp import find_provider_path, load_catalog, probe_dependency
from ..runner import dev_override_requested, forbid_dev


def _provider_check(repo_abs: str) -> Dict[str, Any]:
    try:
        catalog = load_catalog()
    except Exception:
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
            "ok": find_targets_path(repo_abs) is not None,
            "detail": find_targets_path(repo_abs) or "-",
        },
        {
            "name": "kit_lock_present",
            "ok": os.path.isfile(os.path.join(repo_abs, LOCK_REL)),
            "detail": os.path.join(repo_abs, LOCK_REL),
        },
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
    ]
    return {
        "repo": repo_abs,
        "checks": checks,
        "ok": all(c["ok"] for c in checks if c["name"] != "targets_present" and not c.get("optional")),
    }
