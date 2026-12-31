"""Read-only status reporting."""

from __future__ import annotations

import os
from typing import Any, Dict

from ..config import ConfigError, find_targets_path, load_lock, load_targets
from ..mcp import (
    apply_memory_config,
    load_catalog,
    load_effective_mcp,
    mcp_summary,
    opencode_config_rel,
    resolve_servers,
)
from ..layout import resolve_path_context
from ..memory import memory_status_summary
from ..model import KitInfo
from ..pack_catalog import pack_health


def _collect_mcp_summary(repo_abs: str, memory=None, targets_cfg=None) -> Dict[str, Any]:
    try:
        pathctx = resolve_path_context(repo_abs)
        catalog = load_catalog()
        config = load_effective_mcp(pathctx)
        config = apply_memory_config(config, memory)
        resolved = resolve_servers(catalog, config, pathctx.target_root) if config.found else []
        opencode_rel = opencode_config_rel(targets_cfg, pathctx.target_root)
        summary = mcp_summary(pathctx, catalog, config, resolved, opencode_rel=opencode_rel)
        summary["migration_needed"] = bool(config.legacy)
        return summary
    except ConfigError as exc:
        return {"error": str(exc)}


def collect_status(repo: str, info: KitInfo) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
    result: Dict[str, Any] = {
        "tool": info.to_dict(),
        "repo": repo_abs,
        "initialized": False,
        "config": None,
        "lock": None,
        "mcp": None,
        "memory": None,
        "errors": 0,
        "warnings": 0,
        "error_messages": [],
    }

    def _record_error(message: str) -> None:
        result["errors"] += 1
        result["error_messages"].append(message)
    loaded_config = None
    try:
        if find_targets_path(repo_abs) is None:
            raise FileNotFoundError("no targets.json")
        config, target_path, legacy = load_targets(repo_abs)
    except FileNotFoundError:
        pass  # uninitialized project is a normal status, not an error
    except ConfigError as exc:
        _record_error(str(exc))
    else:
        result["initialized"] = True
        loaded_config = config
        result["config_path"] = os.path.relpath(target_path, repo_abs).replace(os.sep, "/")
        result["legacy_targets_path"] = bool(legacy)
        result["config"] = {
            "schema": config.schema,
            "kit_version": config.kit_version,
            "source": config.source,
            "locale": config.locale,
            "packs": list(config.packs),
            "hosts": [h.to_dict() for h in config.hosts],
            "forbidden_paths": list(config.forbidden_paths),
            "memory": config.memory.to_dict(),
            "root_docs": config.root_docs.to_dict(),
            "role_fields": config.role_fields.to_dict(),
            "memory_lint": config.memory_lint.to_dict(),
            "skill_lint": config.skill_lint.to_dict(),
            "rule_lint": config.rule_lint.to_dict(),
            "governance_lint": config.governance_lint.to_dict(),
            "repo_templates": dict(config.repo_templates),
            "inventory_lint": dict(config.inventory_lint),
            "quota_lint": dict(config.quota_lint),
            "budget_lint": dict(config.budget_lint),
        }
        result["memory"] = memory_status_summary(repo_abs, config.memory)
    result["mcp"] = _collect_mcp_summary(
        repo_abs,
        loaded_config.memory if loaded_config is not None else None,
        targets_cfg=loaded_config,
    )
    if isinstance(result["mcp"], dict) and result["mcp"].get("error"):
        _record_error(str(result["mcp"]["error"]))
    try:
        lock = load_lock(repo_abs)
    except ConfigError as exc:
        _record_error(str(exc))
    else:
        if lock is not None:
            packs_data = lock.packs or {}
            pack_files_map = packs_data.get("files") or {}
            overridden = sorted(
                path for path, record in pack_files_map.items()
                if isinstance(record, dict) and record.get("overridden") is True
            )
            result["lock"] = {
                "schema": lock.schema,
                "kit_version": lock.kit_version,
                "artifact": lock.artifact,
                "sha256": lock.sha256,
                "file_count": len(lock.files),
                "packs_selected": list(packs_data.get("selected") or []),
                "packs_file_count": len(pack_files_map),
                "packs_overridden": overridden,
                "packs_health": pack_health(repo_abs, lock),
            }
    return result
