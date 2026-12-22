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
    dump_json,
    effective_launcher,
    entry_uses_launcher,
    expected_generated_files,
    has_sensitive_env,
    load_catalog,
    load_effective_mcp,
    mcap_provider_satisfied,
    render_mcp_json,
    render_opencode_config,
    resolve_path_context,
    resolve_servers,
)
from ..model import Finding
from .base import Gate, GateContext


def _rel(path: str, root: str) -> str:
    try:
        return os.path.relpath(path, root).replace(os.sep, "/")
    except ValueError:
        return path.replace(os.sep, "/")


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
        mcp_map = data.get("mcpServers") if rel_path == MCP_PROJECT_REL else data.get("mcp")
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
                            "generated MCP server %r contains secret-like env values; use .agents/mcp.local.json at runtime" % name,
                        )
                    )


def generated_secret_leak_findings(target_root: str, source_dir: str) -> List[Finding]:
    """Read-only secret leakage checks on generated MCP outputs (shared by workspace check)."""
    findings: List[Finding] = []
    local_paths = [
        os.path.join(target_root, MCP_LOCAL_REL),
        os.path.join(source_dir, "mcp.local.json"),
    ]
    secrets = _load_local_override(local_paths)
    for rel_path in (MCP_PROJECT_REL, OPENCODE_CONFIG_REL):
        abs_path = os.path.join(target_root, rel_path)
        text = ""
        data = None
        if os.path.isfile(abs_path):
            try:
                with open(abs_path, encoding="utf-8") as handle:
                    text = handle.read()
            except OSError:
                text = ""
            parsed, err = _read_json(abs_path)
            if err is None:
                data = parsed
        _check_secret_leak(findings, rel_path, text, data, secrets)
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
        target_root = pathctx["target_root"]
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

        if config.legacy:
            findings.append(
                Finding(
                    "MCP_LEGACY_SCHEMA",
                    "warning",
                    MCP_CONFIG_REL,
                    "legacy MCP schema 1 (mcpServers) detected; run agents-kit adopt --write to migrate to schema 2",
                )
            )

        for entry in resolved:
            if entry.get("error"):
                findings.append(
                    Finding(
                        "MCP_UNKNOWN_SERVER",
                        "error",
                        MCP_CONFIG_REL,
                        str(entry.get("error")),
                    )
                )
            if (
                entry.get("name") == "local-mcap"
                and entry.get("enabled")
                and not mcap_provider_satisfied(entry)
            ):
                detail = ""
                deps = entry.get("dependencies") or {}
                if isinstance(deps.get("provider"), dict):
                    detail = str(deps["provider"].get("detail") or "")
                findings.append(
                    Finding(
                        "MCP_PROVIDER_MISSING",
                        "error",
                        MCP_CONFIG_REL,
                        "local-mcap is enabled but has no provider implementation and no explicit command%s"
                        % ((" (%s)" % detail) if detail else " (expected e.g. scripts/agents/mcp-mcap.py)"),
                    )
                )

        launcher = config.launcher
        launcher_effective = effective_launcher(launcher)
        launcher_abs = (
            launcher_effective
            if os.path.isabs(launcher_effective)
            else os.path.join(target_root, launcher_effective)
        )
        launcher_display = launcher_effective.replace(os.sep, "/").replace("\\", "/")
        needs_launcher = any(entry.get("enabled") and entry_uses_launcher(entry) for entry in resolved)
        if needs_launcher and not os.path.isfile(launcher_abs):
            findings.append(
                Finding(
                    "MCP_LAUNCHER_MISSING",
                    "error",
                    launcher_display,
                    "enabled built-in MCP servers require launcher %s (run agents-kit init or restore the launcher)" % launcher_display,
                )
            )

        expected_mcp = json.loads(render_mcp_json(resolved, config.launcher))
        expected_opencode_text: Optional[str] = None
        opencode_path = os.path.join(target_root, OPENCODE_CONFIG_REL)
        existing_opencode, opencode_error = _read_json(opencode_path)
        if opencode_error is not None and opencode_error != "missing":
            findings.append(
                Finding(
                    "MCP_DRIFT",
                    "error",
                    OPENCODE_CONFIG_REL,
                    "cannot validate generated opencode config: %s" % opencode_error,
                )
            )
        else:
            try:
                expected_opencode_text = render_opencode_config(existing_opencode, resolved, config.launcher)
            except ConfigError as exc:
                findings.append(Finding("MCP_DRIFT", "error", OPENCODE_CONFIG_REL, str(exc)))
                expected_opencode_text = None

        disabled_names = [entry["name"] for entry in resolved if not entry.get("enabled")]

        # .mcp.json consistency
        mcp_path = os.path.join(target_root, MCP_PROJECT_REL)
        mcp_data, mcp_error = _read_json(mcp_path)
        if mcp_error == "missing":
            findings.append(
                Finding(
                    "MCP_GENERATED_MISSING",
                    "error",
                    MCP_PROJECT_REL,
                    "generated .mcp.json is missing; run agents-kit sync",
                )
            )
        elif mcp_error is not None:
            findings.append(
                Finding(
                    "MCP_DRIFT",
                    "error",
                    MCP_PROJECT_REL,
                    "generated .mcp.json is invalid: %s; run agents-kit sync" % mcp_error,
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
                        "generated .mcp.json does not match .agents/mcp.json selection; run agents-kit sync",
                    )
                )
            for name in disabled_names:
                if name in actual_servers:
                    findings.append(
                        Finding(
                            "MCP_DISABLED_RESIDUE",
                            "error",
                            MCP_PROJECT_REL,
                            "disabled MCP server %r is still present in generated .mcp.json" % name,
                        )
                    )

        # .opencode/opencode.json consistency
        if opencode_error == "missing":
            findings.append(
                Finding(
                    "MCP_GENERATED_MISSING",
                    "error",
                    OPENCODE_CONFIG_REL,
                    "generated .opencode/opencode.json is missing; run agents-kit sync",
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
                        OPENCODE_CONFIG_REL,
                        "generated opencode mcp block does not match .agents/mcp.json selection; run agents-kit sync",
                    )
                )
            for name in disabled_names:
                if name in actual_mcp:
                    findings.append(
                        Finding(
                            "MCP_DISABLED_RESIDUE",
                            "error",
                            OPENCODE_CONFIG_REL,
                            "disabled MCP server %r is still present in opencode mcp block" % name,
                        )
                    )

        # Secret leakage checks on generated files.
        findings.extend(generated_secret_leak_findings(target_root, pathctx["source_dir"]))
        return findings
