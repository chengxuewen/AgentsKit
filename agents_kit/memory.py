"""Optional memory-framework integration helpers.

This module is a thin configuration/launcher adapter only: it never embeds a
memory database, vector store or memory engine and never imports or runs the
optional sidecar directly. External frameworks are user-installed MCP servers;
the sqlite-fts5 fallback is an optional standalone sidecar materialized into
the git-ignored cache directory when selected.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import sys
from collections import OrderedDict
from typing import Any, Dict, List, Optional

from . import resources
from .guard import GuardError, has_symlink_component, is_forbidden
from .model import MemorySpec, PlannedFile

MEMORY_BACKENDS = ("basic-memory", "reme", "sqlite-fts5", "markdown", "none")
MCP_MEMORY_BACKENDS = ("basic-memory", "reme", "sqlite-fts5")
MEMORY_DIGESTS = ("off", "tiny", "compact", "full")
DEFAULT_MEMORY_BACKEND = "basic-memory"
DEFAULT_MEMORY_DIGEST = "tiny"
DEFAULT_MCP_SERVER = "memory"
MCP_SERVER_PREFIX = "local-memory-"
SIDECAR_TEMPLATE = "templates/memory-cache.py.tmpl"
CACHE_PREFIX = ".cache/agents-kit/memory"
MAX_MIRROR_BYTES = 512 * 1024
MIRROR_SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"ghp_[A-Za-z0-9]{30,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"(?i)(?:api[_-]?key|secret|token|password)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,}"),
)
SERVER_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
BASIC_MEMORY_VERSION = "1.1.0"
BASIC_MEMORY_READ_ONLY_TOOLS = (
    "bm_search",
    "bm_read",
    "bm_list",
    "bm_find",
    "bm_context",
    "bm_recent",
    "bm_man",
    "bm_project_list",
    "bm_schema_validate",
    "bm_schema_infer",
    "bm_schema_diff",
)
SUPPORTED_MEMORY_TOOLS = {BASIC_MEMORY_VERSION: BASIC_MEMORY_READ_ONLY_TOOLS}
QUIET_BASIC_MEMORY_ENV = (
    ("BASIC_MEMORY_READ_ONLY", "true"),
    ("BASIC_MEMORY_INDEX_CHANGES", "false"),
    ("BASIC_MEMORY_AUTO_UPDATE", "false"),
    ("BASIC_MEMORY_NO_PROMOS", "1"),
    ("BASIC_MEMORY_CLOUD_PROMO_OPT_OUT", "true"),
    ("BASIC_MEMORY_FORCE_LOCAL", "true"),
    ("BASIC_MEMORY_EXPLICIT_ROUTING", "true"),
    ("FASTMCP_CHECK_FOR_UPDATES", "off"),
    ("HF_HUB_DISABLE_TELEMETRY", "1"),
)


class MemoryAssetError(RuntimeError):
    """Raised when a configured memory backend asset cannot be materialized."""

INSTALL_HINTS = {
    "basic-memory": "uv tool install basic-memory",
    "reme": 'pip install "reme-ai[core]"',
    "sqlite-fts5": "",
    "markdown": "",
    "none": "",
}

BACKEND_DESCRIPTIONS = {
    "basic-memory": "Basic Memory (AGPL-3.0, external Markdown+SQLite MCP tool)",
    "reme": "ReMe (Apache-2.0, external local-first MCP service)",
    "sqlite-fts5": "AgentsKit reference SQLite FTS5 sidecar (stdlib, offline fallback)",
    "markdown": "Cold Markdown only (no MCP/index)",
    "none": "Memory framework disabled",
}


def default_mcp_server(backend: str) -> str:
    """Return the backend-derived default MCP server name.

    MCP-capable backends expose their type in the host server panel via
    ``local-memory-<backend>`` while keeping the logical ``memory`` role for
    non-MCP backends and legacy unconfigured specs.
    """
    if backend in MCP_MEMORY_BACKENDS:
        return MCP_SERVER_PREFIX + backend
    return DEFAULT_MCP_SERVER


def derived_mcp_server_names() -> List[str]:
    """Return all reserved derived memory server names (current defaults + legacy)."""
    names = [default_mcp_server(backend) for backend in MCP_MEMORY_BACKENDS]
    if DEFAULT_MCP_SERVER not in names:
        names.append(DEFAULT_MCP_SERVER)
    return names


def default_workspace(backend: str) -> str:
    if backend in MCP_MEMORY_BACKENDS:
        return ".cache/agents-kit/memory/" + backend
    return ""


def _validate_workspace(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("memory workspace must be a non-empty relative path")
    text = value.strip().replace("\\", "/")
    if text.startswith("/") or os.path.isabs(text) or ".." in text.split("/"):
        raise ValueError("memory workspace must stay inside %s/" % CACHE_PREFIX)
    if ":" in text or any(ord(ch) < 32 for ch in text):
        raise ValueError("memory workspace must be a relative path without drive prefixes or control characters")
    parts = [p for p in text.split("/") if p not in ("", ".")]
    normalized = "/".join(parts)
    if not normalized.startswith(CACHE_PREFIX + "/") or normalized == CACHE_PREFIX:
        raise ValueError(
            "memory workspace must live under %s/<backend-or-subdir>/ (disposable cache only)" % CACHE_PREFIX
        )
    return normalized


def parse_memory_config(raw: Any, present: bool = False) -> MemorySpec:
    """Parse the optional targets.json memory field.

    Absent field preserves legacy full memory-digest rendering with backend
    ``none``. Explicit ``"none"`` disables memory integration.
    """
    if not present:
        return MemorySpec(backend="none", digest="full", workspace="", mcp_server=DEFAULT_MCP_SERVER, configured=False)
    if raw is None or raw == "":
        raise ValueError("targets memory must be a backend string or object (use \"none\" to disable)")
    if isinstance(raw, str):
        backend = raw.strip()
        if backend not in MEMORY_BACKENDS:
            raise ValueError(
                "targets memory backend %r is not supported (expected %s)"
                % (backend, ", ".join(MEMORY_BACKENDS))
            )
        if backend == "none":
            return MemorySpec(backend="none", digest="off", workspace="", mcp_server=DEFAULT_MCP_SERVER, configured=True)
        digest = DEFAULT_MEMORY_DIGEST
        return MemorySpec(
            backend=backend,
            digest=digest,
            workspace=default_workspace(backend),
            mcp_server=default_mcp_server(backend),
            configured=True,
        )
    if not isinstance(raw, dict):
        raise ValueError("targets memory must be a backend string or an object")
    allowed = {"backend", "digest", "workspace", "mcp_server", "command"}
    unknown = sorted(set(raw.keys()) - allowed)
    if unknown:
        raise ValueError("targets memory has unknown field(s): %s" % ", ".join(unknown))
    backend = raw.get("backend")
    if not isinstance(backend, str) or backend.strip() not in MEMORY_BACKENDS:
        raise ValueError(
            "targets memory backend must be one of: %s" % ", ".join(MEMORY_BACKENDS)
        )
    backend = backend.strip()
    digest_raw = raw.get("digest")
    if digest_raw is None:
        digest = "off" if backend == "none" else DEFAULT_MEMORY_DIGEST
    elif isinstance(digest_raw, str) and digest_raw.strip() in MEMORY_DIGESTS:
        digest = digest_raw.strip()
    else:
        raise ValueError("targets memory digest must be one of: %s" % ", ".join(MEMORY_DIGESTS))
    workspace_raw = raw.get("workspace")
    if workspace_raw is None:
        workspace = default_workspace(backend)
    else:
        workspace = _validate_workspace(workspace_raw)
    server_raw = raw.get("mcp_server")
    if server_raw is None:
        mcp_server = default_mcp_server(backend)
    elif isinstance(server_raw, str) and SERVER_NAME_RE.match(server_raw.strip()):
        mcp_server = server_raw.strip()
    else:
        raise ValueError("targets memory mcp_server must be a simple server name")
    command: List[str] = []
    if "command" in raw:
        value = raw.get("command")
        if (
            not isinstance(value, list)
            or not value
            or not all(isinstance(item, str) and item.strip() for item in value)
        ):
            raise ValueError("targets memory command must be a non-empty list of non-empty strings")
        if any(any(ord(ch) < 32 for ch in item) for item in value):
            raise ValueError("targets memory command arguments must be single-line strings")
        command = [item.strip() for item in value]
    return MemorySpec(
        backend=backend,
        digest=digest,
        workspace=workspace,
        mcp_server=mcp_server,
        command=command,
        configured=True,
    )


def memory_install_hint(spec: Optional[MemorySpec]) -> str:
    if spec is None:
        return ""
    return INSTALL_HINTS.get(spec.backend, "")


def memory_backend_description(spec: Optional[MemorySpec]) -> str:
    if spec is None:
        return ""
    return BACKEND_DESCRIPTIONS.get(spec.backend, spec.backend)


def _command_available(command: str) -> bool:
    if os.path.isabs(command):
        return bool(os.path.isfile(command) and os.access(command, os.X_OK))
    return bool(shutil.which(command))


def _python_command_prefix() -> List[str]:
    if os.name == "nt":
        if shutil.which("py"):
            return ["py", "-3"]
        if shutil.which("python"):
            return ["python"]
        return [sys.executable]
    if shutil.which("python3"):
        return ["python3"]
    if shutil.which("python"):
        return ["python"]
    return [sys.executable]


def _python_requires(prefix: List[str]) -> List[str]:
    command = prefix[0]
    if os.path.isabs(command):
        return ["python3"] if os.name != "nt" else ["python"]
    return [command]


def _python_available() -> bool:
    return _command_available(_python_command_prefix()[0])


def memory_mcp_entry(spec: Optional[MemorySpec]) -> Optional[Dict[str, Any]]:
    """Return the derived MCP server entry for the configured backend."""
    if spec is None or not spec.mcp_enabled:
        return None
    workspace = spec.workspace or default_workspace(spec.backend)
    override = list(spec.command) if spec.command else []
    if spec.backend == "basic-memory":
        command = override or ["basic-memory", "mcp"]
        return OrderedDict(
            [
                ("enabled", True),
                ("type", "stdio"),
                ("command", command[0]),
                ("args", command[1:]),
                ("requires", [] if override else ["basic-memory"]),
                (
                    "env",
                    OrderedDict(
                        [
                            ("BASIC_MEMORY_CONFIG_DIR", workspace + "/state"),
                            ("BASIC_MEMORY_HOME", workspace + "/notes"),
                            ("BASIC_MEMORY_DEFAULT_PROJECT", "main"),
                            ("BASIC_MEMORY_MCP_PROJECT", "main"),
                        ]
                        + list(QUIET_BASIC_MEMORY_ENV)
                    ),
                ),
            ]
        )
    if spec.backend == "reme":
        command = override or [
            "reme",
            "start",
            "service.backend=mcp",
            "service.transport=stdio",
            "workspace_dir=" + workspace,
        ]
        return OrderedDict(
            [
                ("enabled", True),
                ("type", "stdio"),
                ("command", command[0]),
                ("args", command[1:]),
                ("requires", [] if override else ["reme"]),
            ]
        )
    if spec.backend == "sqlite-fts5":
        script = workspace.rstrip("/") + "/memory-cache.py"
        prefix = _python_command_prefix()
        command = override or (
            prefix + [script, "--root", ".", "--cache-dir", workspace, "serve"]
        )
        return OrderedDict(
            [
                ("enabled", True),
                ("type", "stdio"),
                ("command", command[0]),
                ("args", command[1:]),
                ("requires", [] if override else _python_requires(prefix)),
            ]
        )
    return None


def memory_descriptor(spec: Optional[MemorySpec]) -> Dict[str, Any]:
    """Return pure backend/resolver metadata for descriptors, gates, and probes.

    No process, cache, database, or network access is performed. Unsupported
    backend/version combinations fail closed via ``supported: false``.
    """
    if spec is None:
        spec = MemorySpec()
    backend = spec.backend or "none"
    mcp_enabled = bool(spec.mcp_enabled)
    tier = "supported"
    reason = ""
    if backend == "basic-memory":
        tier = "supported"
        refresh_command = "pixi run --manifest-path .agents/pixi.toml -e default memory-index"
        index_task = "memory-index"
        server_name = spec.mcp_server or default_mcp_server("basic-memory")
        registry_alias = default_mcp_server("basic-memory")
        version = BASIC_MEMORY_VERSION
    elif backend in ("markdown", "none"):
        refresh_command = ""
        index_task = ""
        server_name = ""
        registry_alias = ""
        version = ""
    elif backend in ("reme", "sqlite-fts5"):
        tier = "unsupported"
        reason = "backend is outside the current PolyOrch basic-memory workflow (separate ruling required)"
        refresh_command = ""
        index_task = ""
        server_name = spec.mcp_server or default_mcp_server(backend)
        registry_alias = default_mcp_server(backend)
        version = ""
    else:
        tier = "unsupported"
        reason = "unknown memory backend"
        refresh_command = ""
        index_task = ""
        server_name = ""
        registry_alias = ""
        version = ""
    tools = list(SUPPORTED_MEMORY_TOOLS.get(version, ())) if backend == "basic-memory" else []
    return {
        "backends": {
            "basic-memory": {
                "version": BASIC_MEMORY_VERSION,
                "read_only_tools": list(BASIC_MEMORY_READ_ONLY_TOOLS),
            }
        },
        "backend": backend,
        "configured": bool(spec.configured),
        "mcp_enabled": mcp_enabled,
        "server_name": server_name,
        "registry_alias": registry_alias,
        "supported": tier == "supported",
        "tier": tier,
        "reason": reason,
        "version": version,
        "read_only_tools": tools,
        "refresh_command": refresh_command,
        "index_task": index_task,
    }


def memory_descriptor_json(spec: Optional[MemorySpec]) -> str:
    import json

    return json.dumps(memory_descriptor(spec), sort_keys=True, indent=2)


def _mirror_file_problem(content: bytes) -> Optional[str]:
    if len(content) > MAX_MIRROR_BYTES:
        return "oversized"
    if b"\x00" in content:
        return "binary"
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        return "non-UTF-8"
    for pattern in MIRROR_SECRET_PATTERNS:
        if pattern.search(text):
            return "secret-like"
    return None


def _iter_memory_markdown(root: str) -> List[str]:
    """Return sorted relative POSIX paths of .md files, never following symlinks."""
    out: List[str] = []
    if not os.path.isdir(root) or os.path.islink(root):
        return out

    def walk(current: str, prefix: str) -> None:
        try:
            entries = sorted(os.scandir(current), key=lambda item: item.name)
        except OSError:
            return
        for entry in entries:
            if entry.is_symlink():
                continue
            rel = entry.name if not prefix else prefix + "/" + entry.name
            if entry.is_dir(follow_symlinks=False):
                walk(entry.path, rel)
            elif entry.is_file(follow_symlinks=False) and entry.name.endswith(".md"):
                out.append(rel)

    walk(root, "")
    return out


def memory_generated_files(
    target_root: str,
    source_dir: str,
    spec: Optional[MemorySpec],
    warnings: Optional[List[Dict[str, Any]]] = None,
) -> List[PlannedFile]:
    """Return derived cache/sidecar files written by sync for the memory backend."""
    files: List[PlannedFile] = []
    if spec is None or not spec.mcp_enabled:
        return files
    workspace = spec.workspace or default_workspace(spec.backend)
    if spec.backend == "basic-memory":
        memory_dir = os.path.join(source_dir, "memorys")
        if not os.path.isdir(memory_dir) or os.path.islink(memory_dir):
            return files
        for rel_source in _iter_memory_markdown(memory_dir):
            source = os.path.join(memory_dir, *rel_source.split("/"))
            if has_symlink_component(memory_dir, rel_source):
                continue
            try:
                if os.path.islink(source) or not os.path.isfile(source):
                    continue
                with open(source, "rb") as handle:
                    content = handle.read()
            except OSError:
                continue
            problem = _mirror_file_problem(content)
            if problem is not None:
                if warnings is not None:
                    warnings.append(
                        {
                            "code": "MEMORY_MIRROR_SKIPPED",
                            "severity": "warning",
                            "path": ".agents/memorys/" + rel_source,
                            "message": "skipped Basic Memory mirror file (%s)" % problem,
                        }
                    )
                continue
            rel = workspace.rstrip("/") + "/notes/" + rel_source
            files.append(PlannedFile(rel, content, source="memory", mode=0o644))
    elif spec.backend == "sqlite-fts5":
        try:
            content = resources.read_bytes(SIDECAR_TEMPLATE)
        except OSError as exc:
            raise MemoryAssetError("cannot read sidecar template %s: %s" % (SIDECAR_TEMPLATE, exc))
        if not content:
            raise MemoryAssetError("sidecar template %s is empty" % SIDECAR_TEMPLATE)
        rel = workspace.rstrip("/") + "/memory-cache.py"
        files.append(PlannedFile(rel, content, source="memory", mode=0o755))
    return files


def prune_memory_cache(
    target_root: str,
    spec: Optional[MemorySpec],
    planned_rel_paths: List[str],
    dry_run: bool = False,
    forbidden_paths: Optional[List[str]] = None,
    transaction: Optional[object] = None,
) -> List[str]:
    """Remove stale Basic Memory mirror notes after sync (cache-only, no canonical writes)."""
    if spec is None or spec.backend != "basic-memory":
        return []
    workspace = spec.workspace or default_workspace(spec.backend)
    if not workspace.startswith(CACHE_PREFIX + "/"):
        return []
    notes_rel = workspace.rstrip("/") + "/notes"
    if has_symlink_component(target_root, workspace) or has_symlink_component(target_root, notes_rel):
        return []
    notes_abs = os.path.join(target_root, *notes_rel.split("/"))
    if not os.path.isdir(notes_abs):
        return []
    keep = set(
        path.replace(os.sep, "/")[len(notes_rel) + 1:]
        for path in planned_rel_paths
        if path.replace(os.sep, "/").startswith(notes_rel + "/") and path.endswith(".md")
    )
    removed: List[str] = []
    for rel_note in _iter_memory_markdown(notes_abs):
        if rel_note in keep:
            continue
        if has_symlink_component(notes_abs, rel_note):
            continue
        full = os.path.join(notes_abs, *rel_note.split("/"))
        if os.path.islink(full) or not os.path.isfile(full):
            continue
        rel = notes_rel + "/" + rel_note
        if forbidden_paths and is_forbidden(rel, forbidden_paths):
            raise GuardError("path is forbidden by targets.forbidden_paths: %s" % rel)
        removed.append(rel)
        if dry_run:
            continue
        if transaction is not None:
            transaction.delete(rel)
            continue
        try:
            os.unlink(full)
        except OSError:
            removed.pop()
            continue
    return removed


def _memory_file_hashes(base: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for rel in _iter_memory_markdown(base):
        full = os.path.join(base, *rel.split("/"))
        try:
            with open(full, "rb") as handle:
                data = handle.read()
        except OSError:
            continue
        out[rel] = (hashlib.sha256(data).hexdigest(), len(data))
    return out


def memory_freshness(
    canonical_dir: str,
    mirror_dir: str,
    index_file: str,
    decisions_warn_bytes: Optional[int] = None,
) -> Dict[str, Any]:
    """Read-only canonical/mirror freshness comparison.

    No engine/database/network access and no writes; markdown symlinks are ignored.
    Returns state ``fresh``/``stale``/``missing``/``index-behind``, sorted relative
    paths, counts/bytes, index presence, and optional decisions-size warnings.
    """
    canon = _memory_file_hashes(canonical_dir)
    mirror = _memory_file_hashes(mirror_dir)
    missing = sorted(set(canon) - set(mirror))
    extra = sorted(set(mirror) - set(canon))
    changed = sorted(
        rel for rel in set(canon) & set(mirror) if canon[rel][0] != mirror[rel][0]
    )
    state = "fresh"
    if not canon:
        state = "missing"
    elif missing or extra or changed:
        state = "stale"
    index_stat = None
    try:
        index_stat = os.stat(index_file)
    except OSError:
        index_stat = None
    if state == "fresh":
        if index_stat is None:
            state = "index-behind"
        else:
            newest_mirror = 0.0
            for rel in mirror:
                try:
                    newest_mirror = max(
                        newest_mirror,
                        os.stat(os.path.join(mirror_dir, *rel.split("/"))).st_mtime,
                    )
                except OSError:
                    pass
            if newest_mirror > index_stat.st_mtime:
                state = "index-behind"
    canonical_bytes = sum(size for _digest, size in canon.values())
    decisions_bytes = sum(
        size for rel, (_digest, size) in canon.items() if rel.startswith("decisions/")
    )
    warnings: List[str] = []
    if decisions_warn_bytes is not None and decisions_bytes > decisions_warn_bytes:
        warnings.append(
            "decisions/ exceeds %d bytes; consider archiving" % decisions_warn_bytes
        )
    return {
        "state": state,
        "canonical": sorted(canon),
        "missing": missing,
        "extra": extra,
        "changed": changed,
        "canonical_files": len(canon),
        "mirror_files": len(mirror),
        "canonical_bytes": canonical_bytes,
        "decisions_bytes": decisions_bytes,
        "index_present": index_stat is not None,
        "warnings": warnings,
    }


def memory_status_summary(repo_abs: str, spec: Optional[MemorySpec]) -> Dict[str, Any]:
    """Read-only summary used by status/doctor; probes installed executables only."""
    if spec is None:
        spec = MemorySpec()
    override = list(spec.command) if spec.command else []
    override_command = " ".join(override)
    data: Dict[str, Any] = {
        "backend": spec.backend,
        "configured": bool(spec.configured),
        "mcp_enabled": bool(spec.mcp_enabled),
        "mcp_server": spec.mcp_server,
        "digest": spec.digest,
        "workspace": spec.workspace,
        "command": override_command or None,
        "available": None,
        "install_hint": "" if override else memory_install_hint(spec),
        "description": memory_backend_description(spec),
    }
    if spec.backend == "markdown":
        data["available"] = True
        data["mode"] = "cold"
    elif spec.backend == "none":
        data["available"] = True
    elif spec.backend == "basic-memory":
        command = override_command or "basic-memory"
        data["command"] = command
        data["available"] = bool(_command_available(override[0] if override else command))
    elif spec.backend == "reme":
        command = override_command or "reme"
        data["command"] = command
        data["available"] = bool(_command_available(override[0] if override else command))
        data["ready"] = False
        data["note"] = (
            "advanced external backend: configure ReMe LLM/embedding/import separately; "
            "cache workspace is disposable unless you manage it externally"
        )
    elif spec.backend == "sqlite-fts5":
        prefix = _python_command_prefix()
        command = override_command or " ".join(prefix)
        script_rel = spec.workspace.rstrip("/") + "/memory-cache.py"
        script_abs = os.path.join(repo_abs, *script_rel.split("/"))
        data["command"] = command
        data["script"] = script_rel
        data["script_present"] = os.path.isfile(script_abs)
        executable_ok = (
            _command_available(override[0]) if override else _python_available()
        )
        data["available"] = bool(executable_ok and os.path.isfile(script_abs))
        data["cache_path"] = os.path.join(repo_abs, *spec.workspace.split("/"), "memory.sqlite")
    return data
