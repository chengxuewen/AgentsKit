"""Workspace init and discovery adopt commands."""

from __future__ import annotations

from __future__ import annotations

import json
import os
import re
import tempfile
from collections import OrderedDict
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from ...fsutil import sha256_bytes
from ... import __version__
from ...adapters.render import expected_adapter_plan, stale_adapter_outputs
from ...config import (
    ConfigError,
    find_targets_path,
    load_lock,
    load_targets_from_path,
)
from ...desired import apply_desired_state, build_desired_state
from ...gates.base import GateContext
from ...gates.drift import (
    adapter_output_findings,
    journal_findings,
    lock_findings,
    marker_findings,
    pack_declaration_findings,
)
from ...gates.mcp import mcp_output_findings, mcp_resolution_findings
from ...gates.memory import MemoryGate
from ...gates.rules import RulesGate
from ...gates.skills import SkillsGate
from ...guard import GuardError, check_write_target, is_forbidden
from ...i18n import Translator
from ...mcp import (
    OPENCODE_CONFIG_REL,
    apply_memory_config,
    dump_json,
    load_catalog,
    opencode_config_rel,
    opencode_mcp_format_policy,
    read_json_file,
    read_opencode_config,
    resolve_servers,
    unmanaged_mcp_entries,
)
from ...model import Finding, PlannedFile, ProjectConfig, RenderPlan
from ...plan import apply_plan, plan_diff
from ...render_docs import (
    memory_entries_from_dir,
    skill_entries_from_files,
)
from ...transaction import ApplyTransaction
from ...workspace import (
    MAX_DEPTH,
    MEMBER_ID_RE,
    SURFACES,
    WORKSPACE_LOCK_REL,
    WORKSPACE_REL,
    WORKSPACE_SCHEMA,
    aggregate_files,
    aggregate_mcp,
    load_manifest,
    member_memory_summary,
    member_resolved_files,
    member_resolved_summary,
    validate_workspace,
)
from ..upgrade import (
    ACTION_ORDER,
    build_upgrade_plan,
    build_upgrade_reject_plan,
    prepare_upgrade_apply,
    validate_upgrade_version,
)

from .common import _root_forbidden_paths


SKIP_MEMBER_DIRS = {
    ".git",
    ".agents",
    ".opencode",
    ".codebuddy",
    ".qoder",
    "node_modules",
    "dist",
    "build",
    "__pycache__",
    ".venv",
    "venv",
    "packs",
    "templates",
    ".cache",
}


def _workspace_root_agents(root_abs: str, tr: Translator) -> str:
    agents_dir = os.path.join(root_abs, ".agents")
    if os.path.islink(agents_dir) or not os.path.isdir(agents_dir):
        raise ConfigError(tr.t("err.workspace_uninitialized", repo=root_abs))
    return agents_dir


def _root_member_id(root_abs: str, tr: Translator, explicit: Optional[str]) -> str:
    if explicit is not None:
        value = str(explicit).strip()
        if not value or not MEMBER_ID_RE.match(value):
            raise ConfigError(tr.t("err.workspace_id_invalid", id=value))
        return value
    base = os.path.basename(os.path.normpath(root_abs))
    if base and MEMBER_ID_RE.match(base):
        return base
    return "root"


def _unique_member_id(raw: str, used: set) -> str:
    candidate = re.sub(r"[^A-Za-z0-9_.-]+", "-", str(raw or "")).lstrip("-._")
    if not candidate or not MEMBER_ID_RE.match(candidate):
        candidate = "member"
    base = candidate
    suffix = 2
    while candidate in used:
        candidate = "%s-%d" % (base, suffix)
        suffix += 1
    used.add(candidate)
    return candidate


def _parse_inherit_surfaces(value: Optional[str], tr: Translator) -> List[str]:
    if value is None:
        return list(SURFACES)
    raw = str(value).strip().lower()
    if raw == "all":
        return list(SURFACES)
    if raw in ("", "none"):
        return []
    selected = set()
    for part in raw.split(","):
        item = part.strip()
        if not item:
            continue
        if item not in SURFACES:
            raise ConfigError(
                tr.t(
                    "err.workspace_inherit_invalid",
                    value=value,
                    known=", ".join(SURFACES),
                )
            )
        selected.add(item)
    if not selected:
        raise ConfigError(
            tr.t("err.workspace_inherit_invalid", value=value, known=", ".join(SURFACES))
        )
    return [surface for surface in SURFACES if surface in selected]


def _discover_workspace_members(root_abs: str):
    discovered: List[str] = []
    skipped: List[Dict[str, str]] = []
    for dirpath, dirnames, _filenames in os.walk(root_abs):
        rel_dir = os.path.relpath(dirpath, root_abs).replace(os.sep, "/")
        if rel_dir != ".":
            agents_dir = os.path.join(dirpath, ".agents")
            if os.path.islink(agents_dir):
                skipped.append(
                    {
                        "path": rel_dir + "/.agents",
                        "reason": "workspace member .agents/ is a symlink",
                    }
                )
            elif os.path.isdir(agents_dir):
                discovered.append(rel_dir)
        next_dirs: List[str] = []
        for name in sorted(dirnames):
            full = os.path.join(dirpath, name)
            if name in SKIP_MEMBER_DIRS or name.startswith(".") or name.startswith("__"):
                continue
            if os.path.islink(full) or not os.path.isdir(full):
                continue
            next_dirs.append(name)
        dirnames[:] = next_dirs
    unique = sorted(set(discovered), key=lambda path: (path.count("/"), path))
    skipped.sort(key=lambda item: item["path"])
    return unique, skipped


def _proposed_workspace_members(
    root_abs: str,
    tr: Translator,
    root_id: Optional[str],
    inherit: Optional[str],
):
    resolved_root_id = _root_member_id(root_abs, tr, root_id)
    surfaces = _parse_inherit_surfaces(inherit, tr)
    discovered, skipped = _discover_workspace_members(root_abs)
    members: List[Dict[str, Any]] = [
        {"id": resolved_root_id, "path": ".", "parent": None, "inherit": []}
    ]
    used = {resolved_root_id}
    path_to_id: Dict[str, str] = {".": resolved_root_id}
    depth_by_path: Dict[str, int] = {".": 0}
    seen_casefold: Dict[str, str] = {".": "."}
    for rel_path in discovered:
        folded = rel_path.casefold()
        if folded in seen_casefold:
            raise ConfigError(
                tr.t(
                    "err.workspace_adopt_invalid",
                    detail="duplicate path (case-insensitive): %s and %s"
                    % (seen_casefold[folded], rel_path),
                )
            )
        parent_path = "."
        for candidate in list(path_to_id.keys()):
            if candidate == ".":
                continue
            if rel_path.startswith(candidate + "/") and len(candidate) > len(parent_path):
                parent_path = candidate
        depth = depth_by_path[parent_path] + 1
        if depth > MAX_DEPTH:
            raise ConfigError(
                tr.t(
                    "err.workspace_adopt_invalid",
                    detail="member depth %d exceeds max %d at %s" % (depth, MAX_DEPTH, rel_path),
                )
            )
        member_id = _unique_member_id(rel_path.rsplit("/", 1)[-1], used)
        path_to_id[rel_path] = member_id
        depth_by_path[rel_path] = depth
        seen_casefold[folded] = rel_path
        members.append(
            {
                "id": member_id,
                "path": rel_path,
                "parent": path_to_id[parent_path],
                "inherit": list(surfaces),
            }
        )
    return resolved_root_id, members, skipped


def _workspace_manifest_text(members: List[Dict[str, Any]]) -> str:
    manifest: "OrderedDict[str, Any]" = OrderedDict()
    manifest["schema"] = WORKSPACE_SCHEMA
    manifest["members"] = members
    return dump_json(manifest)


def workspace_init(
    repo: str,
    tr: Translator,
    root_id: Optional[str] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    _workspace_root_agents(root_abs, tr)
    manifest_abs = os.path.join(root_abs, *WORKSPACE_REL.split("/"))
    if os.path.lexists(manifest_abs):
        raise ConfigError(tr.t("err.workspace_manifest_exists", path=WORKSPACE_REL))
    resolved_id = _root_member_id(root_abs, tr, root_id)
    members = [{"id": resolved_id, "path": ".", "parent": None, "inherit": []}]
    plan = RenderPlan(
        files=[
            PlannedFile(
                WORKSPACE_REL,
                _workspace_manifest_text(members),
                source="workspace-init",
            )
        ]
    )
    written = apply_plan(
        root_abs,
        plan,
        forbidden_paths=_root_forbidden_paths(root_abs),
        dry_run=bool(dry_run),
    )
    return {
        "repo": root_abs,
        "manifest": WORKSPACE_REL,
        "root_id": resolved_id,
        "members": members,
        "dry_run": bool(dry_run),
        "written": written,
    }


def workspace_adopt(
    repo: str,
    tr: Translator,
    check: bool = False,
    write: bool = False,
    root_id: Optional[str] = None,
    inherit: Optional[str] = None,
) -> Dict[str, Any]:
    if check and write:
        raise ConfigError(tr.t("err.workspace_adopt_conflict"))
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    _workspace_root_agents(root_abs, tr)
    manifest_abs = os.path.join(root_abs, *WORKSPACE_REL.split("/"))
    if os.path.lexists(manifest_abs):
        load_manifest(root_abs)
        model = validate_workspace(root_abs)
        findings = [f.to_dict() for f in model.findings]
        return {
            "repo": root_abs,
            "manifest": WORKSPACE_REL,
            "manifest_present": True,
            "migratable": False,
            "valid": not model.has_errors(),
            "members": [
                {
                    "id": member.id,
                    "path": member.path,
                    "parent": member.parent,
                    "inherit": list(member.inherit),
                }
                for member in model.members
            ],
            "findings": findings,
            "skipped": [],
            "would_write": [],
            "written": [],
        }
    resolved_id, members, skipped = _proposed_workspace_members(
        root_abs, tr, root_id, inherit
    )
    plan = RenderPlan(
        files=[
            PlannedFile(
                WORKSPACE_REL,
                _workspace_manifest_text(members),
                source="workspace-adopt",
            )
        ]
    )
    if write:
        written = apply_plan(
            root_abs,
            plan,
            forbidden_paths=_root_forbidden_paths(root_abs),
            dry_run=False,
        )
        return {
            "repo": root_abs,
            "manifest": WORKSPACE_REL,
            "manifest_present": True,
            "migratable": False,
            "valid": True,
            "root_id": resolved_id,
            "members": members,
            "findings": [],
            "skipped": skipped,
            "would_write": [],
            "written": written,
        }
    return {
        "repo": root_abs,
        "manifest": WORKSPACE_REL,
        "manifest_present": False,
        "migratable": True,
        "valid": True,
        "root_id": resolved_id,
        "members": members,
        "findings": [],
        "skipped": skipped,
        "would_write": [WORKSPACE_REL],
        "written": [],
    }

