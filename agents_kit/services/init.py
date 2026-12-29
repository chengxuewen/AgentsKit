"""Project initialization (minimum MCP-complete skeleton)."""

from __future__ import annotations

import os
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple

from .. import PROTOCOL_SCHEMA, __version__
from .. import resources
from ..config import ConfigError, TARGETS_REL
from ..guard import check_write_target
from ..i18n import Translator
from ..kit_templates import HOOK_REL, PRE_COMMIT_HOOK, launcher_mode, mcp_local_example_content
from ..mcp import (
    DEFAULT_LAUNCHER,
    LAUNCHER_SH_REL,
    MCP_CONFIG_REL,
    MCP_LOCAL_REL,
    McpConfig,
    apply_memory_config,
    dump_json,
    load_catalog,
    render_launchers,
    resolve_servers,
)
from ..mcp.eligibility import annotate_eligibility
from ..memory import DEFAULT_MEMORY_BACKEND, memory_install_hint, parse_memory_config
from ..model import MemorySpec, PlannedFile, RenderPlan
from ..plan import apply_plan
from ..pack_catalog import load_index, pack_files, read_pack_file
from ..render_docs import render_minimal_root_doc


def _default_targets(languages: List[str], hosts_value: str, tr: Translator) -> Dict[str, Any]:
    try:
        data = resources.read_json("packs/targets/default.json")
    except (OSError, ValueError) as exc:
        raise ConfigError("cannot read default targets pack: %s" % exc)
    if not isinstance(data, dict):
        raise ConfigError("default targets pack must contain a JSON object")
    out = OrderedDict()
    out["schema"] = PROTOCOL_SCHEMA
    out["kit_version"] = __version__
    out["source"] = data.get("source", ".agents")
    out["locale"] = data.get("locale", "en")
    packs = list(data.get("packs") or ["rules/common"])
    for language in languages:
        for item in str(language).split(","):
            item = item.strip()
            if not item:
                continue
            pack = "rules/" + item
            if pack not in packs:
                packs.append(pack)
    out["packs"] = packs
    requested_hosts = [h.strip() for h in str(hosts_value or "opencode,project").split(",") if h.strip()]
    known_hosts = [
        str(host.get("label"))
        for host in data.get("hosts") or []
        if isinstance(host, dict) and host.get("label")
    ]
    unknown_hosts = [label for label in requested_hosts if label not in known_hosts]
    if unknown_hosts:
        raise ConfigError(
            tr.t("err.init_unknown_host", hosts=", ".join(unknown_hosts), known=", ".join(known_hosts))
        )
    hosts = []
    for host in data.get("hosts") or []:
        if not isinstance(host, dict):
            continue
        entry = OrderedDict()
        for key, value in host.items():
            entry[key] = value
        if requested_hosts:
            entry["enabled"] = host.get("label") in requested_hosts
        hosts.append(entry)
    out["hosts"] = hosts
    out["forbidden_paths"] = list(data.get("forbidden_paths") or [])
    return out


def _initial_pack_plan(pack_ids: List[str]) -> "OrderedDict[str, Tuple[bytes, Optional[int]]]":
    entries = {}
    for entry in load_index().get("entries") or []:
        if isinstance(entry, dict) and entry.get("id"):
            entries[str(entry["id"])] = entry
    files: "OrderedDict[str, Tuple[bytes, Optional[int]]]" = OrderedDict()
    for pack_id in pack_ids or []:
        entry = entries.get(str(pack_id))
        if entry is None or str(entry.get("kind")) not in ("rules", "skill", "agent", "team", "memory"):
            raise ConfigError(
                "unknown language pack %r (expected %s in packs/index.json)" % (pack_id, pack_id)
            )
        try:
            for source_rel, dest_rel in pack_files(entry):
                content, mode = read_pack_file(source_rel)
                files[dest_rel] = (content, mode)
        except (OSError, ValueError) as exc:
            raise ConfigError("cannot read initial pack %s: %s" % (pack_id, exc))
    return files


def _parse_mcp_selection(value: Optional[str], catalog: Dict[str, Any]) -> Dict[str, bool]:
    servers = catalog.get("servers") or {}
    names = list(servers.keys())
    if value is None or value == "":
        return {name: bool((servers.get(name) or {}).get("default_enabled", False)) for name in names}
    raw = str(value).strip()
    if raw.lower() == "none":
        return {name: False for name in names}
    if raw.lower() == "all":
        return {name: True for name in names}
    selected = []
    for part in raw.split(","):
        name = part.strip()
        if not name:
            continue
        if name not in servers:
            raise ConfigError("unknown MCP server in --mcp: %s" % name)
        if name not in selected:
            selected.append(name)
    return {name: (name in selected) for name in names}


def run_init(
    repo: str,
    tr: Translator,
    languages: Optional[List[str]] = None,
    hosts: str = "opencode,project",
    mcp: Optional[str] = None,
    memory: Optional[str] = None,
    with_hooks: bool = False,
    with_root_docs: bool = False,
) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
    if not os.path.isdir(repo_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=repo_abs))
    if os.path.isfile(os.path.join(repo_abs, TARGETS_REL)) or os.path.isfile(os.path.join(repo_abs, MCP_CONFIG_REL)):
        raise ConfigError(tr.t("err.init_already", repo=repo_abs))
    memory_backend: Optional[str] = None
    memory_spec: Optional[MemorySpec] = None
    if memory is not None:
        raw_backend = str(memory).strip().lower() or DEFAULT_MEMORY_BACKEND
        try:
            memory_spec = parse_memory_config(raw_backend, present=True)
        except ValueError:
            raise ConfigError(tr.t("err.memory_backend_invalid", value=raw_backend))
        memory_backend = memory_spec.backend
    catalog = load_catalog()
    selection = _parse_mcp_selection(mcp, catalog)
    targets = _default_targets(languages or [], hosts, tr)
    if memory_backend is not None:
        targets["memory"] = memory_backend
        if memory_backend != "none":
            packs = targets.setdefault("packs", [])
            for pack_id in (
                "memorys/status",
                "memorys/conventions",
                "memorys/decisions",
                "memorys/pitfalls",
                "memorys/backlog",
                "skills/memory-curation",
            ):
                if pack_id not in packs:
                    packs.append(pack_id)
    initial_pack_files = _initial_pack_plan(list(targets.get("packs") or []))
    launcher = DEFAULT_LAUNCHER
    mcp_data: "OrderedDict[str, Any]" = OrderedDict()
    mcp_data["schema"] = 2
    mcp_data["launcher"] = launcher
    servers: "OrderedDict[str, Any]" = OrderedDict()
    for name, enabled in selection.items():
        entry: "OrderedDict[str, Any]" = OrderedDict()
        entry["enabled"] = bool(enabled)
        servers[name] = entry
    mcp_data["servers"] = servers
    local_example_text = mcp_local_example_content()
    launcher_files = render_launchers(catalog)
    plan = RenderPlan(
        files=[
            PlannedFile(TARGETS_REL.replace(os.sep, "/"), dump_json(targets), source="init"),
            PlannedFile(MCP_CONFIG_REL.replace(os.sep, "/"), dump_json(mcp_data), source="init"),
        ]
    )
    gitignore_path = os.path.join(repo_abs, ".gitignore")
    existing_ignore = ""
    if os.path.isfile(gitignore_path):
        if os.path.islink(gitignore_path):
            raise ConfigError(tr.t("err.gitignore_unreadable", path=gitignore_path, detail="symlink"))
        try:
            with open(gitignore_path, encoding="utf-8") as handle:
                existing_ignore = handle.read()
        except (OSError, UnicodeDecodeError) as exc:
            raise ConfigError(tr.t("err.gitignore_unreadable", path=gitignore_path, detail=str(exc)))
    lines = [line.strip() for line in existing_ignore.splitlines()]
    if ".cache/agents-kit/" not in lines and ".cache/agents-kit" not in lines:
        prefix = existing_ignore
        if prefix and not prefix.endswith("\n"):
            prefix += "\n"
        if prefix:
            prefix += "\n"
        updated_ignore = (
            prefix + "# agents-kit cache/journal runtime state (disposable)\n.cache/agents-kit/\n"
        )
        plan.files.append(PlannedFile(".gitignore", updated_ignore, source="init"))
    hook_rel = HOOK_REL
    if with_hooks:
        hook_abs = os.path.join(repo_abs, *hook_rel.split("/"))
        if os.path.lexists(hook_abs):
            raise ConfigError(tr.t("err.init_hook_exists", path=hook_rel))
    root_doc_rel = "AGENTS.md"
    if with_root_docs:
        root_doc_abs = os.path.join(repo_abs, root_doc_rel)
        if os.path.lexists(root_doc_abs):
            raise ConfigError(tr.t("err.init_root_doc_exists", path=root_doc_rel))
        mcp_cfg = McpConfig(
            path=os.path.join(repo_abs, "mcp.json"),
            schema=2,
            launcher=launcher,
            allow_fetch=True,
            servers={name: {"enabled": bool(enabled)} for name, enabled in selection.items()},
            sources={name: "project" for name in selection},
            found=True,
            raw=dict(mcp_data),
        )
        try:
            mcp_cfg = apply_memory_config(mcp_cfg, memory_spec)
        except ConfigError:
            pass
        resolved = resolve_servers(catalog, mcp_cfg, repo_abs)
        resolved = annotate_eligibility(
            resolved, repo_abs, launcher, planned_paths=set(launcher_files.keys())
        )
        project_name = os.path.basename(os.path.normpath(repo_abs)) or "Project"
        content = render_minimal_root_doc(
            project_name,
            [],
            [],
            memory=memory_spec,
            mcp_entries=resolved,
            lang="en",
        )
        plan.files.append(PlannedFile(root_doc_rel, content, source="init"))
    for rel_path, content in launcher_files.items():
        plan.files.append(
            PlannedFile(rel_path, content, source="init", mode=launcher_mode(rel_path))
        )
    if with_hooks:
        plan.files.append(PlannedFile(hook_rel, PRE_COMMIT_HOOK, source="init", policy="replace", mode=0o755))
    plan.files.append(
        PlannedFile(MCP_LOCAL_REL.replace(os.sep, "/") + ".example", local_example_text, source="init")
    )
    for dest_rel, (content, mode) in initial_pack_files.items():
        plan.files.append(PlannedFile(dest_rel, content, source="packs", policy="replace", mode=mode))
    forbidden: List[str] = list(targets.get("forbidden_paths") or [])
    # Guard all targets before writing anything.
    for item in plan.files:
        check_write_target(repo_abs, item.path, forbidden)
    written = apply_plan(repo_abs, plan, forbidden_paths=forbidden, dry_run=False)
    launcher_abs = os.path.join(repo_abs, *LAUNCHER_SH_REL.split("/"))
    if os.path.isfile(launcher_abs):
        try:
            os.chmod(launcher_abs, 0o755)
        except OSError:
            pass
    if with_hooks:
        hook_abs = os.path.join(repo_abs, *hook_rel.split("/"))
        if os.path.isfile(hook_abs):
            try:
                os.chmod(hook_abs, 0o755)
            except OSError:
                pass
    return {
        "hook_path": hook_rel if with_hooks else None,
        "root_docs": [root_doc_rel] if with_root_docs else [],
        "repo": repo_abs,
        "written": written,
        "mcp_enabled": [name for name, enabled in selection.items() if enabled],
        "mcp_servers": list(selection.keys()),
        "launcher": launcher,
        "launchers": list(launcher_files.keys()),
        "memory_backend": memory_backend,
        "memory_install_hint": memory_install_hint(memory_spec),
    }
