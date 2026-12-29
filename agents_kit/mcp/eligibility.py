"""Deterministic repo/config-state eligibility for MCP router and reports."""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional, Set

from .launcher import effective_launcher, entry_uses_launcher, mcap_provider_satisfied


def _strip_toml_segment(segment: str) -> str:
    text = segment.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("\"", "'"):
        text = text[1:-1]
    return text.strip()


def _split_toml_path(text: str) -> List[str]:
    parts: List[str] = []
    current: List[str] = []
    quote = ""
    for ch in text:
        if quote:
            current.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in ("\"", "'"):
            quote = ch
            current.append(ch)
            continue
        if ch == ".":
            parts.append(_strip_toml_segment("".join(current)))
            current = []
            continue
        current.append(ch)
    if current or text.endswith("."):
        parts.append(_strip_toml_segment("".join(current)))
    return [part for part in parts if part]


def _read_pixi_manifest(repo: str) -> Optional[Dict[str, Set[str]]]:
    path = os.path.join(repo, "pixi.toml")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    environments: Set[str] = set()
    tasks: Set[str] = set()
    section: List[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("[[") and stripped.endswith("]]"):
            section = _split_toml_path(stripped[2:-2])
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            section = _split_toml_path(stripped[1:-1])
            if len(section) >= 2 and section[0] == "environments":
                environments.add(section[1])
            elif len(section) >= 2 and section[0] == "tasks":
                tasks.add(section[1])
            elif len(section) >= 3 and section[0] == "feature" and section[2] == "tasks":
                tasks.add(section[3] if len(section) >= 4 else "")
            continue
        if "=" in stripped and section:
            raw_key = stripped.split("=", 1)[0].strip()
            key_parts = _split_toml_path(raw_key)
            if not key_parts:
                continue
            if section == ["environments"]:
                environments.add(key_parts[0])
            elif len(section) >= 2 and section[0] == "environments":
                environments.add(section[1])
            elif section == ["tasks"]:
                tasks.add(key_parts[0])
            elif len(section) >= 2 and section[0] == "tasks":
                tasks.add(section[1])
            elif len(section) >= 3 and section[0] == "feature" and section[2] == "tasks":
                tasks.add(key_parts[0])
    environments.discard("")
    tasks.discard("")
    return {"environments": environments, "tasks": tasks}


def _pixi_reason(entry: Dict[str, Any], repo: str) -> Optional[str]:
    if entry.get("kind") != "pixi" or not entry.get("builtin"):
        return None
    manifest = _read_pixi_manifest(repo)
    if manifest is None:
        return "MCP_PIXI_MANIFEST_MISSING"
    env_name = str(entry.get("pixi_env") or "serena")
    task_name = str(entry.get("task") or "mcp-serena")
    envs = manifest.get("environments") or set()
    tasks = manifest.get("tasks") or set()
    if env_name not in envs or task_name not in tasks:
        return "MCP_PIXI_TASK_MISSING"
    return None


def annotate_eligibility(
    resolved: List[Dict[str, Any]],
    repo: str,
    launcher: str,
    *,
    planned_paths: Optional[Set[str]] = None,
) -> List[Dict[str, Any]]:
    """Return copies of resolved entries annotated with eligible/reason.

    Eligibility uses deterministic repository/config state only; host runtime
    dependency availability (`available`) is intentionally ignored.
    """
    planned = planned_paths or set()
    out: List[Dict[str, Any]] = []
    launcher_rel = effective_launcher(launcher).replace("\\", "/")
    launcher_abs = (
        launcher_rel if os.path.isabs(launcher_rel) else os.path.join(repo, *launcher_rel.split("/"))
    )
    launcher_ok = launcher_rel in planned or os.path.isfile(launcher_abs)
    for entry in resolved:
        item = dict(entry)
        item["eligible"] = False
        item["eligibility_reason"] = None
        if not item.get("enabled"):
            out.append(item)
            continue
        if item.get("error"):
            item["eligibility_reason"] = "MCP_UNKNOWN_SERVER"
            out.append(item)
            continue
        if item.get("type") == "remote" and not item.get("url"):
            item["eligibility_reason"] = "MCP_UNKNOWN_SERVER"
            out.append(item)
            continue
        if item.get("type") == "stdio" and not item.get("command") and not entry_uses_launcher(item):
            item["eligibility_reason"] = "MCP_UNKNOWN_SERVER"
            out.append(item)
            continue
        pixi = _pixi_reason(item, repo)
        if pixi:
            item["eligibility_reason"] = pixi
            out.append(item)
            continue
        if item.get("kind") == "project" and not mcap_provider_satisfied(item):
            item["eligibility_reason"] = "MCP_PROVIDER_MISSING"
            out.append(item)
            continue
        if entry_uses_launcher(item) and not launcher_ok:
            item["eligibility_reason"] = "MCP_LAUNCHER_MISSING"
            out.append(item)
            continue
        item["eligible"] = True
        out.append(item)
    return out


def eligibility_findings(entries: List[Dict[str, Any]], rel_path: str = ".agents/mcp.json") -> List[Any]:
    """Return sanitized warning/error findings for deterministic eligibility misses."""
    from ..model import Finding

    findings: List[Finding] = []
    for entry in entries:
        if not entry.get("enabled") or entry.get("eligible"):
            continue
        reason = entry.get("eligibility_reason")
        name = str(entry.get("name") or "")
        if reason == "MCP_PIXI_MANIFEST_MISSING":
            findings.append(
                Finding(
                    "MCP_PIXI_MANIFEST_MISSING",
                    "warning",
                    rel_path,
                    "built-in pixi MCP server is enabled but repo-root pixi.toml is missing; omitted from router",
                )
            )
        elif reason == "MCP_PIXI_TASK_MISSING":
            findings.append(
                Finding(
                    "MCP_PIXI_TASK_MISSING",
                    "warning",
                    rel_path,
                    "built-in pixi MCP server is enabled but required environment/task is not declared in pixi.toml; omitted from router",
                )
            )
        elif reason == "MCP_PROVIDER_MISSING":
            findings.append(
                Finding(
                    "MCP_PROVIDER_MISSING",
                    "error",
                    rel_path,
                    "local-mcap is enabled but has no provider implementation; omitted from router",
                )
            )
        elif reason == "MCP_LAUNCHER_MISSING":
            findings.append(
                Finding(
                    "MCP_LAUNCHER_MISSING",
                    "error",
                    rel_path,
                    "enabled MCP launcher is missing; omitted from router",
                )
            )
    return findings


_SAFE_ROUTER_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_MARKER_TOKENS = ("BEGIN:agents-", "END:agents-")


def is_safe_router_name(name: str) -> bool:
    if not name or not _SAFE_ROUTER_NAME.match(name):
        return False
    if "`" in name or "\n" in name or "\r" in name:
        return False
    upper = name.upper()
    if any(token.upper() in upper for token in _MARKER_TOKENS):
        return False
    return True


def router_eligible_entries(resolved: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        entry
        for entry in resolved
        if entry.get("eligible")
        and entry.get("enabled")
        and entry.get("source") != "memory"
        and entry.get("kind") not in ("memory",)
        and str(entry.get("name") or "") != ""
    ]


def router_warnings(resolved: List[Dict[str, Any]], translate=None) -> List[Any]:
    """Return sanitized router warnings (unsafe names + deterministic eligibility warnings)."""
    from ..model import Finding

    findings: List[Finding] = []
    for entry in resolved:
        if not entry.get("enabled") or entry.get("source") == "memory":
            continue
        name = str(entry.get("name") or "")
        if not is_safe_router_name(name):
            message = (
                translate("warn.mcp_unsafe_name")
                if callable(translate)
                else "unsafe custom MCP server name omitted from agents-mcp router"
            )
            findings.append(Finding("MCP_UNSAFE_SERVER_NAME", "warning", ".agents/mcp.json", message))
    for finding in eligibility_findings(resolved):
        if finding.severity == "warning":
            findings.append(finding)
    return findings
