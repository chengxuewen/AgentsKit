"""Explicit multi-workspace manifest validation and read-only aggregation."""

from __future__ import annotations

import copy
import os
import posixpath
import re
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .config import ConfigError, load_json
from .mcp import DEFAULT_LAUNCHER, McpConfig, load_mcp_config, merge_server_dict
from .model import Finding

WORKSPACE_REL = ".agents/workspace.json"
WORKSPACE_LOCK_REL = ".agents/workspace.lock"
WORKSPACE_SCHEMA = 1
WORKSPACE_LOCK_SCHEMA = 1
MAX_DEPTH = 16
SURFACES = ("mcp", "rules", "skills", "agents", "teams")
MEMBER_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


@dataclass
class WorkspaceMember:
    id: str
    path: str
    parent: Optional[str]
    inherit: List[str] = field(default_factory=list)
    depth: int = 0
    abs_path: str = ""
    has_targets: bool = False
    has_mcp: bool = False
    ancestors: List[str] = field(default_factory=list)
    children: List[str] = field(default_factory=list)
    order: int = 0


@dataclass
class WorkspaceModel:
    root: str
    manifest_path: str
    root_id: Optional[str] = None
    members: List[WorkspaceMember] = field(default_factory=list)
    by_id: Dict[str, WorkspaceMember] = field(default_factory=dict)
    findings: List[Finding] = field(default_factory=list)

    def has_errors(self) -> bool:
        return any(f.severity == "error" for f in self.findings)

    def ordered_members(self) -> List[WorkspaceMember]:
        return sorted(self.members, key=lambda m: (m.depth if m.depth >= 0 else 10 ** 6, m.order))


@dataclass
class AggregateFiles:
    files: Dict[str, Any] = field(default_factory=dict)
    origins: Dict[str, str] = field(default_factory=dict)
    depths: Dict[str, int] = field(default_factory=dict)
    modes: Dict[str, int] = field(default_factory=dict)
    findings: List[Finding] = field(default_factory=list)


def _rel_join(base: str, *parts: str) -> str:
    pieces = []
    if base and base != ".":
        pieces.append(base.strip("/"))
    pieces.extend(str(p).strip("/") for p in parts if p)
    return "/".join(pieces) if pieces else "."


def _member_display_path(member_path: str, *parts: str) -> str:
    if member_path == ".":
        return "/".join(str(p).strip("/") for p in parts if p) or "."
    return _rel_join(member_path, *parts)


def manifest_path(root: str) -> str:
    return os.path.join(root, *WORKSPACE_REL.split("/"))


def load_manifest(root: str) -> Dict[str, Any]:
    path = manifest_path(root)
    if not os.path.isfile(path):
        raise ConfigError("workspace manifest not found: %s" % WORKSPACE_REL)
    data = load_json(path)
    if not isinstance(data, dict):
        raise ConfigError("workspace manifest must contain a JSON object")
    schema = data.get("schema")
    if not isinstance(schema, int) or isinstance(schema, bool):
        raise ConfigError("workspace manifest schema must be an integer")
    if schema != WORKSPACE_SCHEMA:
        raise ConfigError("unsupported workspace manifest schema: %r" % (schema,))
    if not isinstance(data.get("members"), list) or not data.get("members"):
        raise ConfigError("workspace manifest members must be a non-empty list")
    return data


def _normalize_path(root_abs: str, raw_path: Any) -> Tuple[Optional[str], Optional[Finding]]:
    if not isinstance(raw_path, str) or not raw_path.strip():
        return None, Finding("WORKSPACE_MEMBER_INVALID", "error", WORKSPACE_REL, "member path must be a non-empty string")
    text = raw_path.strip().replace("\\", "/")
    if text.startswith("/") or os.path.isabs(text) or ":" in text.split("/", 1)[0]:
        return None, Finding("WORKSPACE_PATH_ESCAPE", "error", WORKSPACE_REL, "member path must be relative: %s" % raw_path)
    norm = posixpath.normpath(text)
    if norm in ("..",) or norm.startswith("../") or norm.startswith("/"):
        return None, Finding("WORKSPACE_PATH_ESCAPE", "error", WORKSPACE_REL, "member path escapes workspace root: %s" % raw_path)
    if norm in ("", "."):
        norm = "."
    root_real = os.path.realpath(root_abs)
    abs_path = root_abs if norm == "." else os.path.normpath(os.path.join(root_abs, *norm.split("/")))
    member_real = os.path.realpath(abs_path)
    if member_real != root_real and not member_real.startswith(root_real + os.sep):
        return None, Finding("WORKSPACE_PATH_ESCAPE", "error", WORKSPACE_REL, "member path resolves outside workspace root: %s" % raw_path)
    return norm, None


def validate_workspace(root: str) -> WorkspaceModel:
    root_abs = os.path.abspath(root)
    raw = load_manifest(root_abs)
    model = WorkspaceModel(root=root_abs, manifest_path=manifest_path(root_abs))
    findings: List[Finding] = []
    for index, item in enumerate(raw.get("members") or []):
        if not isinstance(item, dict):
            findings.append(Finding("WORKSPACE_MEMBER_INVALID", "error", WORKSPACE_REL, "member #%d must be an object" % index))
            continue
        member_id = str(item.get("id") or "").strip()
        if not member_id or not MEMBER_ID_RE.match(member_id):
            findings.append(Finding("WORKSPACE_MEMBER_INVALID", "error", WORKSPACE_REL, "member #%d has invalid id %r" % (index, item.get("id"))))
            continue
        if member_id in model.by_id:
            findings.append(Finding("WORKSPACE_DUPLICATE_ID", "error", WORKSPACE_REL, "duplicate member id %r" % member_id))
            continue
        norm_path, path_finding = _normalize_path(root_abs, item.get("path"))
        if path_finding is not None:
            path_finding.message = "%s: %s" % (member_id, path_finding.message)
            findings.append(path_finding)
            continue
        raw_parent = item.get("parent")
        if raw_parent is not None and not isinstance(raw_parent, str):
            findings.append(Finding("WORKSPACE_MEMBER_INVALID", "error", WORKSPACE_REL, "member %s parent must be a string or null" % member_id))
            continue
        parent = raw_parent.strip() if isinstance(raw_parent, str) and raw_parent.strip() else None
        raw_inherit = item.get("inherit")
        if raw_inherit is None:
            raw_inherit = []
        if not isinstance(raw_inherit, list):
            findings.append(Finding("WORKSPACE_INHERIT_INVALID", "error", WORKSPACE_REL, "member %s inherit must be a list" % member_id))
            raw_inherit = []
        inherit: List[str] = []
        for surface in raw_inherit:
            if not isinstance(surface, str) or surface not in SURFACES:
                findings.append(
                    Finding("WORKSPACE_INHERIT_INVALID", "error", WORKSPACE_REL, "member %s has invalid inherit surface %r" % (member_id, surface))
                )
                continue
            if surface not in inherit:
                inherit.append(surface)
        member = WorkspaceMember(
            id=member_id,
            path=norm_path or ".",
            parent=parent,
            inherit=inherit,
            abs_path=root_abs if norm_path == "." else os.path.normpath(os.path.join(root_abs, *str(norm_path).split("/"))),
            order=index,
        )
        model.members.append(member)
        model.by_id[member_id] = member

    # Duplicate paths (case-insensitive to catch cross-platform collisions)
    seen_paths: Dict[str, str] = {}
    seen_path_labels: Dict[str, str] = {}
    for member in model.members:
        key = member.path.casefold()
        if key in seen_paths:
            findings.append(
                Finding(
                    "WORKSPACE_DUPLICATE_PATH",
                    "error",
                    WORKSPACE_REL,
                    "members %s (%s) and %s (%s) share path %s (case-insensitive)"
                    % (seen_paths[key], seen_path_labels[key], member.id, member.path, member.path),
                )
            )
        else:
            seen_paths[key] = member.id
            seen_path_labels[key] = member.path

    roots = [m for m in model.members if m.parent is None]
    if len(roots) == 0:
        findings.append(Finding("WORKSPACE_ROOT_MISSING", "error", WORKSPACE_REL, "workspace requires exactly one root member with parent null"))
    elif len(roots) > 1:
        findings.append(
            Finding("WORKSPACE_ROOT_MULTIPLE", "error", WORKSPACE_REL, "workspace has multiple root members: %s" % ", ".join(m.id for m in roots))
        )
    if roots:
        root_member = roots[0]
        model.root_id = root_member.id
        if root_member.path != ".":
            findings.append(Finding("WORKSPACE_ROOT_PATH", "error", WORKSPACE_REL, "root member %s must use path \".\"" % root_member.id))
            model.root_id = None
        if root_member.inherit:
            findings.append(Finding("WORKSPACE_ROOT_INHERIT", "error", WORKSPACE_REL, "root member %s must not declare inherit surfaces" % root_member.id))
            root_member.inherit = []

    # Parent references
    for member in model.members:
        if member.parent is not None and member.parent not in model.by_id:
            findings.append(
                Finding("WORKSPACE_PARENT_MISSING", "error", WORKSPACE_REL, "member %s references unknown parent %s" % (member.id, member.parent))
            )
        elif member.parent == member.id:
            findings.append(Finding("WORKSPACE_CYCLE", "error", WORKSPACE_REL, "member %s references itself as parent" % member.id))
            member.depth = -1

    # Cycles, depths, ancestors
    for member in model.members:
        chain: List[str] = []
        seen = set()
        current: Optional[WorkspaceMember] = member
        cycle = False
        missing = False
        while current is not None:
            if current.id in seen:
                cycle = True
                break
            seen.add(current.id)
            chain.append(current.id)
            if current.parent is None:
                break
            parent = model.by_id.get(current.parent)
            if parent is None:
                missing = True
                break
            current = parent
        if cycle:
            findings.append(Finding("WORKSPACE_CYCLE", "error", WORKSPACE_REL, "parent cycle detected at member %s" % member.id))
            member.depth = -1
            continue
        if missing:
            member.depth = -1
            continue
        # chain is [member, parent, ..., root]; ancestor order is root .. parent
        chain.reverse()
        root_id = chain[0]
        if model.root_id is not None and root_id != model.root_id:
            findings.append(Finding("WORKSPACE_ROOT_MISSING", "error", WORKSPACE_REL, "member %s does not reach workspace root" % member.id))
            member.depth = -1
            continue
        member.ancestors = [rid for rid in chain[:-1] if rid != member.id]
        member.depth = len(member.ancestors)
        if member.depth > MAX_DEPTH:
            findings.append(
                Finding("WORKSPACE_DEPTH_EXCEEDED", "error", WORKSPACE_REL, "member %s depth %d exceeds max %d" % (member.id, member.depth, MAX_DEPTH))
            )
        for anc_id in member.ancestors:
            anc = model.by_id.get(anc_id)
            if anc is not None and member.id not in anc.children:
                anc.children.append(member.id)

    # Logical parent should normally correspond to a directory ancestor.
    for member in model.members:
        if member.depth < 0 or not member.parent or member.parent not in model.by_id:
            continue
        parent = model.by_id[member.parent]
        if parent.path == "." or member.path == parent.path:
            continue
        if not member.path.startswith(parent.path.rstrip("/") + "/"):
            findings.append(
                Finding(
                    "WORKSPACE_PARENT_NON_ANCESTOR",
                    "warning",
                    member.path,
                    "member %s path is not a directory descendant of parent %s (%s)"
                    % (member.id, parent.id, parent.path),
                )
            )

    # Filesystem checks
    for member in model.members:
        if not os.path.isdir(member.abs_path):
            findings.append(
                Finding("WORKSPACE_MEMBER_MISSING", "error", member.path, "member %s directory does not exist" % member.id)
            )
            continue
        agents_dir = os.path.join(member.abs_path, ".agents")
        if os.path.islink(agents_dir):
            findings.append(
                Finding(
                    "WORKSPACE_SYMLINK_SOURCE",
                    "error",
                    _member_display_path(member.path, ".agents"),
                    "member %s .agents/ must not be a symlink" % member.id,
                )
            )
            continue
        if not os.path.isdir(agents_dir):
            findings.append(
                Finding("WORKSPACE_AGENTS_MISSING", "error", _member_display_path(member.path, ".agents"), "member %s requires a .agents/ directory" % member.id)
            )
            continue
        for symlink_rel in _find_symlink_sources(agents_dir):
            findings.append(
                Finding(
                    "WORKSPACE_SYMLINK_SOURCE",
                    "error",
                    _member_display_path(member.path, ".agents", symlink_rel),
                    "workspace source tree must not contain symlinks: %s" % symlink_rel,
                )
            )
        member.has_targets = os.path.isfile(os.path.join(agents_dir, "targets.json"))
        member.has_mcp = os.path.isfile(os.path.join(agents_dir, "mcp.json"))

    model.findings.extend(findings)
    return model


def _find_symlink_sources(agents_dir: str) -> List[str]:
    found: List[str] = []
    try:
        top_entries = sorted(os.listdir(agents_dir))
    except OSError:
        top_entries = []
    for entry in top_entries:
        full_entry = os.path.join(agents_dir, entry)
        if os.path.islink(full_entry):
            found.append(entry)
    for surface in ("rules", "skills", "agents", "teams", "memorys"):
        base = os.path.join(agents_dir, surface)
        if os.path.islink(base):
            found.append(surface)
            continue
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            for dirname in list(dirnames):
                full_dir = os.path.join(dirpath, dirname)
                if os.path.islink(full_dir):
                    found.append(os.path.relpath(full_dir, agents_dir).replace(os.sep, "/"))
            dirnames[:] = sorted(d for d in dirnames if not os.path.islink(os.path.join(dirpath, d)))
            for filename in sorted(filenames):
                full = os.path.join(dirpath, filename)
                if os.path.islink(full):
                    found.append(os.path.relpath(full, agents_dir).replace(os.sep, "/"))
    return sorted(set(found))


def _iter_surface_files(member: WorkspaceMember, folder: str) -> List[str]:
    root = os.path.join(member.abs_path, ".agents", folder)
    if os.path.islink(root) or not os.path.isdir(root):
        return []
    found: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in (".git", "__pycache__") and not os.path.islink(os.path.join(dirpath, d))
        )
        for filename in sorted(filenames):
            if filename.endswith((".pyc", ".pyo")):
                continue
            full = os.path.join(dirpath, filename)
            if os.path.islink(full):
                continue
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            found.append(folder + "/" + rel)
    return sorted(found)


def _member_own_surface_files(member: WorkspaceMember) -> Dict[str, Dict[str, Any]]:
    result: Dict[str, Dict[str, Any]] = {}
    agents_dir = os.path.join(member.abs_path, ".agents")
    if member.depth < 0 or os.path.islink(agents_dir) or not os.path.isdir(agents_dir):
        return result
    for surface in ("rules", "skills", "agents", "teams"):
        entries: Dict[str, Any] = {}
        for rel in _iter_surface_files(member, surface):
            full = os.path.join(member.abs_path, ".agents", *rel.split("/"))
            try:
                with open(full, "rb") as handle:
                    entries[rel] = handle.read()
            except OSError:
                continue
        result[surface] = entries
    return result


def _resolve_member_files(model: WorkspaceModel, member_id: str, memo: Dict[str, Dict[str, Dict[str, Any]]]) -> Dict[str, Dict[str, Any]]:
    if member_id in memo:
        return memo[member_id]
    member = model.by_id[member_id]
    own = _member_own_surface_files(member)
    resolved: Dict[str, Dict[str, Any]] = {}
    parent_resolved: Dict[str, Dict[str, Any]] = {}
    if member.depth >= 0 and member.parent and member.parent in model.by_id and model.by_id[member.parent].depth >= 0:
        parent_resolved = _resolve_member_files(model, member.parent, memo)
    for surface in ("rules", "skills", "agents", "teams"):
        merged: Dict[str, Any] = {}
        if surface in member.inherit and surface in parent_resolved:
            for rel, info in parent_resolved[surface].items():
                merged[rel] = {"content": info["content"], "origin": info["origin"]}
        for rel, content in own.get(surface, {}).items():
            merged[rel] = {"content": content, "origin": member.id}
        resolved[surface] = merged
    memo[member_id] = resolved
    return resolved


def member_resolved_files(model: WorkspaceModel, member: WorkspaceMember, memo: Optional[Dict[str, Dict[str, Dict[str, Any]]]] = None) -> Dict[str, Dict[str, Any]]:
    memo = memo if memo is not None else {}
    return _resolve_member_files(model, member.id, memo)


def member_resolved_summary(model: WorkspaceModel, member: WorkspaceMember, memo: Optional[Dict[str, Dict[str, Dict[str, Any]]]] = None) -> Dict[str, Any]:
    memo = memo if memo is not None else {}
    resolved = _resolve_member_files(model, member.id, memo)
    summary: Dict[str, Any] = {}
    for surface in ("rules", "skills", "agents", "teams"):
        entries = resolved.get(surface, {})
        origins: List[str] = []
        for info in entries.values():
            origin = str(info.get("origin"))
            if origin not in origins:
                origins.append(origin)
        summary[surface] = {"files": len(entries), "origins": origins}
    mcp_memo: Dict[str, List[str]] = {}
    summary["mcp"] = {"origins": _resolve_member_mcp_origins(model, member.id, mcp_memo)}
    return summary


def _resolve_member_mcp_origins(model: WorkspaceModel, member_id: str, memo: Dict[str, List[str]]) -> List[str]:
    if member_id in memo:
        return list(memo[member_id])
    member = model.by_id.get(member_id)
    if member is None or member.depth < 0:
        return []
    origins: List[str] = []
    if member.parent and member.parent in model.by_id and "mcp" in member.inherit:
        parent = model.by_id[member.parent]
        if parent.depth >= 0:
            origins.extend(_resolve_member_mcp_origins(model, member.parent, memo))
    if member.has_mcp and member.id not in origins:
        origins.append(member.id)
    memo[member_id] = list(origins)
    return list(origins)


def aggregate_files(model: WorkspaceModel) -> AggregateFiles:
    result = AggregateFiles()
    files = result.files
    origins = result.origins
    depths = result.depths
    for member in model.ordered_members():
        agents_dir = os.path.join(member.abs_path, ".agents")
        if member.depth < 0 or os.path.islink(agents_dir) or not os.path.isdir(agents_dir):
            continue
        for surface in ("rules", "skills", "agents", "teams"):
            for rel in _iter_surface_files(member, surface):
                full = os.path.join(member.abs_path, ".agents", *rel.split("/"))
                try:
                    with open(full, "rb") as handle:
                        content = handle.read()
                    mode = os.stat(full).st_mode & 0o777
                except OSError as exc:
                    result.findings.append(
                        Finding(
                            "WORKSPACE_FILE_UNREADABLE",
                            "error",
                            _member_display_path(member.path, ".agents", rel),
                            "cannot read aggregated source %s: %s" % (rel, exc),
                        )
                    )
                    continue
                if rel not in files:
                    files[rel] = content
                    origins[rel] = member.id
                    depths[rel] = member.depth
                    result.modes[rel] = mode
                    continue
                if files[rel] == content:
                    continue
                previous_origin = origins.get(rel, "?")
                previous_depth = depths.get(rel, 0)
                display = _member_display_path(member.path, ".agents", rel)
                if member.depth > previous_depth:
                    result.findings.append(
                        Finding(
                            "WORKSPACE_SHADOWED",
                            "warning",
                            display,
                            "member %s (depth %d) overrides %s (depth %d) for %s" % (member.id, member.depth, previous_origin, previous_depth, rel),
                        )
                    )
                    files[rel] = content
                    origins[rel] = member.id
                    depths[rel] = member.depth
                    result.modes[rel] = mode
                elif member.depth == previous_depth:
                    result.findings.append(
                        Finding(
                            "WORKSPACE_CONFLICT",
                            "error",
                            display,
                            "members %s and %s at depth %d define different content for %s" % (previous_origin, member.id, member.depth, rel),
                        )
                    )
                else:
                    result.findings.append(
                        Finding(
                            "WORKSPACE_SHADOWED",
                            "warning",
                            display,
                            "member %s at depth %d is shadowed by %s at depth %d for %s" % (member.id, member.depth, previous_origin, previous_depth, rel),
                        )
                    )
    return result


def aggregate_mcp(model: WorkspaceModel) -> Tuple[McpConfig, List[Finding]]:
    findings: List[Finding] = []
    servers: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
    sources: Dict[str, str] = {}
    launcher: Optional[str] = None
    found = False
    ordered = [m for m in model.ordered_members() if m.depth >= 0 and m.has_mcp]
    non_root = [m for m in ordered if m.id != model.root_id]
    root = model.by_id.get(model.root_id) if model.root_id else None
    passes: List[WorkspaceMember] = list(non_root)
    if root is not None and root.has_mcp:
        passes.append(root)
    for member in passes:
        path = os.path.join(member.abs_path, ".agents", "mcp.json")
        try:
            cfg = load_mcp_config(path)
        except ConfigError as exc:
            findings.append(
                Finding(
                    "WORKSPACE_MCP_INVALID",
                    "error",
                    _member_display_path(member.path, ".agents", "mcp.json"),
                    "cannot load member MCP config: %s" % exc,
                )
            )
            continue
        if not cfg.found:
            continue
        if cfg.legacy:
            findings.append(
                Finding(
                    "MCP_LEGACY_SCHEMA",
                    "warning",
                    _member_display_path(member.path, ".agents", "mcp.json"),
                    "legacy MCP schema 1 detected in workspace member; run agents-kit adopt --write to migrate",
                )
            )
        found = True
        for name, item in cfg.servers.items():
            if name in servers:
                servers[name] = merge_server_dict(servers[name], item)
            else:
                servers[name] = copy.deepcopy(item)
            sources[name] = member.id
        if cfg.launcher:
            launcher = cfg.launcher
    mcp = McpConfig(
        path=os.path.join(model.root, ".agents", "mcp.json"),
        schema=2,
        launcher=launcher or DEFAULT_LAUNCHER,
        servers=dict(servers),
        sources=sources,
        legacy=False,
        found=found,
        raw={"launcher": launcher or DEFAULT_LAUNCHER},
    )
    return mcp, findings


def _excerpt(text: str, limit: int = 160) -> str:
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        try:
            start = lines.index("---", 1) + 1
        except ValueError:
            start = 0
    for line in lines[start:]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        value = stripped.lstrip("-* ").strip()
        if len(value) > limit:
            value = value[: limit - 3] + "..."
        return value
    return ""


def _memory_files(abs_member: str) -> Dict[str, str]:
    memory_dir = os.path.join(abs_member, ".agents", "memorys")
    result: Dict[str, str] = {}
    if os.path.islink(memory_dir) or not os.path.isdir(memory_dir):
        return result
    for filename in sorted(os.listdir(memory_dir)):
        if not filename.endswith(".md"):
            continue
        path = os.path.join(memory_dir, filename)
        if os.path.islink(path) or not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                result[filename] = _excerpt(handle.read())
        except (OSError, UnicodeDecodeError):
            result[filename] = "<unreadable>"
    return result


def member_memory_summary(model: WorkspaceModel, member: WorkspaceMember) -> Dict[str, Any]:
    local = _memory_files(member.abs_path) if os.path.isdir(member.abs_path) else {}
    ancestors = []
    for ancestor_id in member.ancestors:
        ancestor = model.by_id.get(ancestor_id)
        if ancestor is None:
            continue
        ancestors.append(
            {
                "id": ancestor.id,
                "path": ancestor.path,
                "read_only": True,
                "files": _memory_files(ancestor.abs_path),
            }
        )
    return {
        "local": {
            "path": _member_display_path(member.path, ".agents", "memorys"),
            "writable": True,
            "files": local,
        },
        "ancestors": ancestors,
    }


def aggregate_memory_summaries(model: WorkspaceModel) -> Dict[str, Any]:
    return {member.id: member_memory_summary(model, member) for member in model.members}
