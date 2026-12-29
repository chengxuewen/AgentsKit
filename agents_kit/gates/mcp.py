"""MCP configuration consistency / pin gate."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

from ..config import ConfigError
from ..mcp import (
    MCP_CONFIG_REL,
    MCP_LOCAL_REL,
    MCP_PROJECT_REL,
    OPENCODE_CONFIG_REL,
    collect_secret_values,
    apply_memory_config,
    effective_launcher,
    entry_uses_launcher,
    has_sensitive_env,
    load_catalog,
    load_effective_mcp,
    mcap_provider_satisfied,
    opencode_config_rel,
    opencode_mcp_format_policy,
    opencode_server_map,
    read_opencode_config,
    render_mcp_json,
    render_opencode_target,
    resolve_servers,
)
from ..layout import resolve_path_context
from ..model import Finding
from ..mcp.eligibility import annotate_eligibility
from ..mcp.sanitize import sanitize_path, sanitize_text
from .base import Gate, GateContext


def _read_json(path: str):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError:
        return None, "missing"
    except ValueError as exc:
        return None, "invalid JSON: %s" % exc
    if not isinstance(data, dict):
        return None, "must contain a JSON object"
    return data, None


def _read_opencode(path: str):
    try:
        data, _special = read_opencode_config(path)
        if data is None:
            return None, "missing"
        return data, None
    except ConfigError as exc:
        return None, str(exc)


def _load_local_override(paths: List[str]) -> List[str]:
    values: List[str] = []
    for path in paths:
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            continue
        for value in collect_secret_values(data):
            if value not in values:
                values.append(value)
    return values


def _check_secret_leak(
    findings: List[Finding],
    rel_path: str,
    text: str,
    data: Optional[Dict[str, Any]],
    secret_values: List[str],
) -> None:
    if not text:
        return
    if "mcp.local.json" in text:
        findings.append(
            Finding(
                "MCP_LOCAL_SECRET_LEAK",
                "error",
                rel_path,
                "generated file references .agents/mcp.local.json; local overrides must never be rendered",
            )
        )
    for value in secret_values:
        if value and value in text:
            findings.append(
                Finding(
                    "MCP_LOCAL_SECRET_LEAK",
                    "error",
                    rel_path,
                    "generated file contains a value from .agents/mcp.local.json; keep local secrets runtime-only",
                )
            )
            break
    if isinstance(data, dict):
        if rel_path == MCP_PROJECT_REL:
            mcp_map = data.get("mcpServers")
        else:
            try:
                mcp_map = opencode_server_map(data)
            except ConfigError:
                mcp_map = {}
        if isinstance(mcp_map, dict):
            for name, item in mcp_map.items():
                if not isinstance(item, dict):
                    continue
                if has_sensitive_env(item.get("env")) or has_sensitive_env(item.get("environment")):
                    findings.append(
                        Finding(
                            "MCP_LOCAL_SECRET_LEAK",
                            "error",
                            rel_path,
                            "generated MCP server contains secret-like env values; use .agents/mcp.local.json at runtime",
                        )
                    )


def generated_secret_leak_findings(
    target_root: str,
    source_dir: str,
    opencode_rel: str = OPENCODE_CONFIG_REL,
) -> List[Finding]:
    """Read-only secret leakage checks on generated MCP outputs (shared by workspace check)."""
    findings: List[Finding] = []
    local_paths = [
        os.path.join(target_root, MCP_LOCAL_REL),
        os.path.join(source_dir, "mcp.local.json"),
    ]
    secrets = _load_local_override(local_paths)
    for rel_path in (MCP_PROJECT_REL, opencode_rel):
        abs_path = os.path.join(target_root, *rel_path.split("/"))
        text = ""
        data = None
        if os.path.isfile(abs_path):
            try:
                with open(abs_path, encoding="utf-8") as handle:
                    text = handle.read()
            except (OSError, UnicodeDecodeError):
                text = ""
            if rel_path == MCP_PROJECT_REL:
                parsed, err = _read_json(abs_path)
            else:
                parsed, err = _read_opencode(abs_path)
            if err is None:
                data = parsed
        _check_secret_leak(findings, rel_path, text, data, secrets)
    return findings


def mcp_resolution_findings(
    target_root: str,
    resolved: List[Dict[str, Any]],
    launcher: str,
    *,
    include_provider_detail: bool = True,
    launcher_hint: str = "run agents-kit init or restore the launcher",
) -> List[Finding]:
    """Validate resolved MCP entries and launcher presence (shared by gates and workspace)."""
    findings: List[Finding] = []
    for entry in resolved:
        if entry.get("error"):
            findings.append(
                Finding(
                    "MCP_UNKNOWN_SERVER",
                    "error",
                    MCP_CONFIG_REL,
                    sanitize_text(entry.get("error")),
                )
            )
        reason = entry.get("eligibility_reason")
        if entry.get("enabled") and reason == "MCP_PIXI_MANIFEST_MISSING":
            findings.append(
                Finding(
                    "MCP_PIXI_MANIFEST_MISSING",
                    "warning",
                    MCP_CONFIG_REL,
                    "built-in pixi MCP server is enabled but repo-root pixi.toml is missing; omitted from router",
                )
            )
        elif entry.get("enabled") and reason == "MCP_PIXI_TASK_MISSING":
            findings.append(
                Finding(
                    "MCP_PIXI_TASK_MISSING",
                    "warning",
                    MCP_CONFIG_REL,
                    "built-in pixi MCP server is enabled but required environment/task is not declared in pixi.toml; omitted from router",
                )
            )
        if (
            entry.get("name") == "local-mcap"
            and entry.get("enabled")
            and not mcap_provider_satisfied(entry)
        ):
            message = "local-mcap is enabled but has no provider implementation and no explicit command"
            if include_provider_detail:
                message += " (expected e.g. scripts/agents/mcp-mcap.py)"
            findings.append(Finding("MCP_PROVIDER_MISSING", "error", MCP_CONFIG_REL, message))
    launcher_effective = effective_launcher(launcher)
    launcher_abs = (
        launcher_effective
        if os.path.isabs(launcher_effective)
        else os.path.join(target_root, launcher_effective)
    )
    launcher_display = launcher_effective.replace(os.sep, "/").replace("\\", "/")
    needs_launcher = any(entry.get("enabled") and entry_uses_launcher(entry) for entry in resolved)
    if needs_launcher and not os.path.isfile(launcher_abs):
        message = "enabled built-in MCP servers require launcher %s" % launcher_display
        if launcher_hint:
            message += " (%s)" % launcher_hint
        findings.append(Finding("MCP_LAUNCHER_MISSING", "error", launcher_display, message))
    return findings


def mcp_output_findings(
    target_root: str,
    resolved: List[Dict[str, Any]],
    launcher: str,
    *,
    sync_command: str = "agents-kit sync",
    source_label: str = ".agents/mcp.json selection",
    source_dir: Optional[str] = None,
    opencode_rel: str = OPENCODE_CONFIG_REL,
    mcp_format: str = "auto",
) -> List[Finding]:
    """Check generated .mcp.json / opencode outputs and optional local leak scan."""
    findings: List[Finding] = []
    sync_hint = "run " + sync_command
    expected_mcp = json.loads(render_mcp_json(resolved, launcher))
    disabled_names = [entry["name"] for entry in resolved if not entry.get("enabled")]

    opencode_path = os.path.join(target_root, *opencode_rel.split("/"))
    existing_opencode, opencode_error = _read_opencode(opencode_path)
    expected_opencode_text: Optional[str] = None
    if opencode_error is not None and opencode_error != "missing":
        findings.append(
            Finding(
                "MCP_DRIFT",
                "error",
                opencode_rel,
                "cannot validate generated opencode config: %s" % sanitize_text(opencode_error),
            )
        )
    else:
        try:
            expected_opencode_text = render_opencode_target(
                target_root, opencode_rel, resolved, launcher, mcp_format=mcp_format
            )
        except ConfigError as exc:
            findings.append(Finding("MCP_DRIFT", "error", opencode_rel, sanitize_text(exc)))
            expected_opencode_text = None

    # .mcp.json consistency
    mcp_path = os.path.join(target_root, MCP_PROJECT_REL)
    mcp_data, mcp_error = _read_json(mcp_path)
    if mcp_error == "missing":
        findings.append(
            Finding(
                "MCP_GENERATED_MISSING",
                "error",
                MCP_PROJECT_REL,
                "generated .mcp.json is missing; %s" % sync_hint,
            )
        )
    elif mcp_error is not None:
        findings.append(
            Finding(
                "MCP_DRIFT",
                "error",
                MCP_PROJECT_REL,
                "generated .mcp.json is invalid: %s; %s" % (sanitize_text(mcp_error), sync_hint),
            )
        )
    else:
        actual_servers = mcp_data.get("mcpServers")
        if not isinstance(actual_servers, dict):
            actual_servers = {}
        if actual_servers != expected_mcp.get("mcpServers"):
            findings.append(
                Finding(
                    "MCP_DRIFT",
                    "error",
                    MCP_PROJECT_REL,
                    "generated .mcp.json does not match %s; %s" % (source_label, sync_hint),
                )
            )
        for name in disabled_names:
            if name in actual_servers:
                findings.append(
                    Finding(
                        "MCP_DISABLED_RESIDUE",
                        "error",
                        MCP_PROJECT_REL,
                        "disabled MCP server %s is still present in generated .mcp.json" % sanitize_text(name),
                    )
                )

    # .opencode/opencode.json consistency
    if opencode_error == "missing":
        findings.append(
            Finding(
                "MCP_GENERATED_MISSING",
                "error",
                opencode_rel,
                "generated %s is missing; %s" % (opencode_rel, sync_hint),
            )
        )
    elif opencode_error is None and expected_opencode_text is not None:
        expected_opencode = json.loads(expected_opencode_text)
        actual_mcp = existing_opencode.get("mcp") if isinstance(existing_opencode, dict) else None
        if not isinstance(actual_mcp, dict):
            actual_mcp = {}
        if actual_mcp != expected_opencode.get("mcp"):
            findings.append(
                Finding(
                    "MCP_DRIFT",
                    "error",
                    opencode_rel,
                    "generated opencode mcp block does not match %s; %s" % (source_label, sync_hint),
                )
            )
        try:
            actual_servers = opencode_server_map(existing_opencode)
        except ConfigError:
            actual_servers = {}
        for name in disabled_names:
            if name in actual_servers:
                findings.append(
                    Finding(
                        "MCP_DISABLED_RESIDUE",
                        "error",
                        opencode_rel,
                        "disabled MCP server %s is still present in opencode mcp block" % sanitize_text(name),
                    )
                )

    if source_dir is not None:
        findings.extend(generated_secret_leak_findings(target_root, source_dir, opencode_rel=opencode_rel))
    return findings


class McpGate(Gate):
    name = "mcp"

    def validate(self, ctx: GateContext) -> List[Finding]:
        options = ctx.options or {}
        pathctx = resolve_path_context(
            ctx.repo,
            source=options.get("source"),
            target_root=options.get("target_root"),
            targets=options.get("targets"),
        )
        target_root = pathctx.target_root
        findings: List[Finding] = []
        catalog = load_catalog()
        config = load_effective_mcp(pathctx)
        if not config.found:
            findings.append(
                Finding(
                    "MCP_CONFIG_MISSING",
                    "error",
                    MCP_CONFIG_REL,
                    "missing .agents/mcp.json (run agents-kit init or create schema 2 config)",
                )
            )
        memory = ctx.config.memory if ctx.config is not None else None
        try:
            config = apply_memory_config(config, memory)
        except ConfigError as exc:
            findings.append(Finding("MEMORY_CONFIG_INVALID", "error", ".agents/targets.json", str(exc)))
            return findings
        resolved = resolve_servers(catalog, config, target_root)
        resolved = annotate_eligibility(resolved, target_root, config.launcher)

        if config.legacy:
            findings.append(
                Finding(
                    "MCP_LEGACY_SCHEMA",
                    "warning",
                    MCP_CONFIG_REL,
                    "legacy MCP schema 1 (mcpServers) detected; run agents-kit adopt --write to migrate to schema 2",
                )
            )

        findings.extend(mcp_resolution_findings(target_root, resolved, config.launcher))
        opencode_rel = opencode_config_rel(ctx.config, target_root)
        findings.extend(
            mcp_output_findings(
                target_root,
                resolved,
                config.launcher,
                source_dir=pathctx.source_dir,
                opencode_rel=opencode_rel,
                mcp_format=opencode_mcp_format_policy(ctx.config),
            )
        )
        return findings
