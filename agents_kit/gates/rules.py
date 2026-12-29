"""Rules reference and .agents Markdown link gate."""

from __future__ import annotations

import os
import re
from typing import List
from urllib.parse import unquote

from ..config import ConfigError
from ..frontmatter import rel_path
from ..layout import resolve_path_context
from ..mcp import (
    apply_memory_config,
    load_catalog,
    load_effective_mcp,
    opencode_config_rel,
    read_opencode_config,
    resolve_servers,
)
from ..model import Finding
from .base import Gate, GateContext

FENCE_RE = re.compile(r"```.*?```", re.S)
INLINE_CODE_RE = re.compile(r"`[^`]*`")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
REF_RE = re.compile(r"\b(C\d+|D\d+|PIT-\d+)\b")
PATH_TOKEN_RE = re.compile(
    r"`((?:\.agents/|\.opencode/|scripts/|docs/|tests/|packs/|templates/|examples/)[^`\s]+)`"
)
C_HEADING_RE = re.compile(r"^##\s+C(\d+)\b", re.M)
PIT_HEADING_RE = re.compile(r"^##\s+PIT-(\d+)\b", re.M)
D_HEADING_RE = re.compile(r"^##\s+D(\d+):", re.M)


def _local_memory_ids(source_dir: str) -> set:
    ids = set()
    memory_dir = os.path.join(source_dir, "memorys")
    for name, regex, prefix in (
        ("conventions.md", C_HEADING_RE, "C"),
        ("pitfalls.md", PIT_HEADING_RE, "PIT-"),
        ("decisions.md", D_HEADING_RE, "D"),
    ):
        path = os.path.join(memory_dir, name)
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError):
            continue
        for raw in regex.findall(text):
            ids.add("%s%d" % (prefix, int(raw)))
    decisions_dir = os.path.join(memory_dir, "decisions")
    if os.path.isdir(decisions_dir):
        for filename in sorted(os.listdir(decisions_dir)):
            if not filename.endswith(".md") or filename == "INDEX.md":
                continue
            path = os.path.join(decisions_dir, filename)
            try:
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
            except (OSError, UnicodeDecodeError):
                continue
            for raw in D_HEADING_RE.findall(text):
                ids.add("D%d" % int(raw))
    return ids


def _rule_lint_findings(
    ctx: GateContext,
    pathctx,
    source_dir: str,
    target_root: str,
    records: list,
) -> List[Finding]:
    findings: List[Finding] = []
    lint = getattr(ctx.config, "rule_lint", None)
    if getattr(lint, "profile", "off") != "strict" or lint is None:
        return findings
    allow_ids = set(lint.allow_ids)
    allow_paths = set(lint.allow_paths)
    defined_ids = _local_memory_ids(source_dir) | allow_ids
    roots = [os.path.abspath(pathctx.repo_abs), os.path.abspath(target_root)]
    for _path, display, text in records:
        clean = FENCE_RE.sub("", text)
        for token in sorted(set(REF_RE.findall(clean))):
            if token not in defined_ids:
                findings.append(
                    Finding(
                        "RULE_REFERENCE_MISSING",
                        "error",
                        display,
                        "rule reference %s does not resolve to a local memory ID or allowlist" % token,
                    )
                )
        for raw_token in sorted(set(PATH_TOKEN_RE.findall(clean))):
            token = raw_token.rstrip(".,;:")
            if (
                any(ch in token for ch in "<>*{}|$")
                or "..." in token
                or token in allow_paths
                or token == ".agents/mcp.local.json"
            ):
                continue
            candidates = [os.path.join(root, *token.split("/")) for root in roots]
            if token.startswith(".agents/"):
                candidates.append(
                    os.path.join(source_dir, *token[len(".agents/"):].split("/"))
                )
            if not any(os.path.exists(candidate) for candidate in candidates):
                findings.append(
                    Finding(
                        "RULE_PATH_MISSING",
                        "error",
                        display,
                        "backticked repository path does not exist: %s" % token,
                    )
                )

    router_rel = lint.mcp_router_rule
    router_path = None
    router_text = ""
    if router_rel:
        router_path = os.path.join(source_dir, *router_rel.split("/"))
        router_display = rel_path(router_path, target_root)
        if not os.path.isfile(router_path) or os.path.islink(router_path):
            findings.append(
                Finding(
                    "RULE_MCP_ROUTER_MISSING",
                    "error",
                    router_display,
                    "configured MCP router rule is missing",
                )
            )
        else:
            try:
                with open(router_path, encoding="utf-8") as handle:
                    router_text = handle.read()
            except (OSError, UnicodeDecodeError):
                router_text = ""
            clean_router = FENCE_RE.sub("", router_text)
            known_names = set()
            enabled_names = set()
            try:
                mcp_cfg = load_effective_mcp(pathctx)
                if mcp_cfg.found:
                    memory = ctx.config.memory if ctx.config is not None else None
                    mcp_cfg = apply_memory_config(mcp_cfg, memory)
                    entries = resolve_servers(load_catalog(), mcp_cfg, target_root)
                    for entry in entries:
                        name = str(entry.get("name") or "")
                        if not name:
                            continue
                        known_names.add(name)
                        if entry.get("enabled"):
                            enabled_names.add(name)
            except ConfigError:
                known_names = set()
                enabled_names = set()
            for name in sorted(enabled_names):
                if not re.search(
                    r"(?<![A-Za-z0-9_-])%s(?![A-Za-z0-9_-])" % re.escape(name),
                    clean_router,
                ):
                    findings.append(
                        Finding(
                            "RULE_MCP_SERVER_UNROUTED",
                            "error",
                            router_display,
                            "enabled MCP server %s is not named in the MCP router rule" % name,
                        )
                    )
            for token in sorted(set(re.findall(r"\blocal-[a-z0-9-]+\b", clean_router))):
                if token not in known_names:
                    findings.append(
                        Finding(
                            "RULE_MCP_SERVER_UNKNOWN",
                            "error",
                            router_display,
                            "MCP router rule names unknown server %s" % token,
                        )
                    )

    hosts = ctx.config.enabled_hosts() if ctx.config is not None else []
    opencode_hosts = [host for host in hosts if host.kind == "opencode"]
    if opencode_hosts:
        config_rel = opencode_config_rel(ctx.config, pathctx.repo_abs)
        config_path = os.path.join(pathctx.repo_abs, *config_rel.split("/"))
        instructions = []
        if os.path.isfile(config_path):
            try:
                data, _special = read_opencode_config(config_path)
            except ConfigError:
                data = None
            if isinstance(data, dict) and isinstance(data.get("instructions"), list):
                instructions = [str(item) for item in data["instructions"]]
        for entry in instructions:
            text = entry.strip()
            if not text or text.startswith(("http://", "https://")) or any(ch in text for ch in "*?["):
                continue
            target = os.path.join(pathctx.repo_abs, *text.replace("\\", "/").split("/"))
            if not os.path.exists(target):
                findings.append(
                    Finding(
                        "RULE_INSTRUCTION_MISSING",
                        "error",
                        config_rel,
                        "opencode instructions entry does not exist: %s" % text,
                    )
                )
        if router_rel:
            router_repo_rel = rel_path(router_path, pathctx.repo_abs)
            mounted = any(
                os.path.normpath(entry.strip()).replace("\\", "/") == router_repo_rel
                for entry in instructions
                if entry.strip() and not entry.strip().startswith(("http://", "https://"))
            )
            if not mounted:
                findings.append(
                    Finding(
                        "RULE_MCP_ROUTER_NOT_MOUNTED",
                        "error",
                        config_rel,
                        "configured MCP router rule is not mounted in opencode instructions[]: %s"
                        % router_repo_rel,
                    )
                )
    return findings


def _markdown_link_target(raw: str) -> str:
    value = raw.strip()
    if value.startswith("<") and ">" in value:
        value = value[1:value.index(">")]
    else:
        parts = value.split()
        value = parts[0] if parts else ""
    target = value.split("#", 1)[0].strip()
    return unquote(target)


class RulesGate(Gate):
    name = "rules"

    def validate(self, ctx: GateContext) -> List[Finding]:
        options = ctx.options or {}
        pathctx = resolve_path_context(
            ctx.repo,
            source=options.get("source"),
            target_root=options.get("target_root"),
            targets=options.get("targets"),
        )
        source_dir = pathctx.source_dir
        target_root = pathctx.target_root
        findings: List[Finding] = []
        if not os.path.isdir(source_dir):
            return findings
        rule_records = []
        source_abs = os.path.abspath(source_dir)
        for dirpath, dirnames, filenames in os.walk(source_dir):
            at_source_root = os.path.abspath(dirpath) == source_abs
            dirnames[:] = sorted(
                d for d in dirnames
                if not d.startswith(".")
                and d not in ("node_modules", "__pycache__")
                and not (at_source_root and d == "tmp")
                and not os.path.exists(os.path.join(dirpath, d, ".git"))
            )
            for filename in sorted(filenames):
                if not filename.endswith(".md"):
                    continue
                path = os.path.join(dirpath, filename)
                display = rel_path(path, target_root)
                if os.path.islink(path):
                    findings.append(Finding("RULE_FILE_SYMLINK", "error", display, "rule/source file must not be a symlink"))
                    continue
                try:
                    with open(path, encoding="utf-8") as handle:
                        text = handle.read()
                except (OSError, UnicodeDecodeError):
                    findings.append(Finding("RULE_UNREADABLE", "error", display, "cannot read rule/source Markdown file"))
                    continue
                if not text.strip():
                    findings.append(Finding("RULE_EMPTY", "error", display, "rule/source Markdown file is empty"))
                    continue
                rule_records.append((path, display, text))
                # Check relative Markdown links inside .agents sources (repo-contained).
                root_abs = os.path.abspath(pathctx.repo_abs)
                link_text = INLINE_CODE_RE.sub("", FENCE_RE.sub("", text))
                for match in LINK_RE.finditer(link_text):
                    raw = match.group(1).strip()
                    target = _markdown_link_target(raw)
                    if not target or target.startswith(("http://", "https://", "mailto:", "file:")):
                        continue
                    dest = os.path.normpath(os.path.join(dirpath, target))
                    dest_abs = os.path.abspath(dest)
                    try:
                        contained = os.path.commonpath([root_abs, dest_abs]) == root_abs
                    except ValueError:
                        contained = False
                    if not contained:
                        findings.append(
                            Finding(
                                "RULE_LINK_BROKEN",
                                "error",
                                display,
                                "relative link target escapes the repository: %s" % raw,
                            )
                        )
                        continue
                    if not os.path.exists(dest_abs):
                        findings.append(
                            Finding(
                                "RULE_LINK_BROKEN",
                                "error",
                                display,
                                "relative link target does not exist: %s" % raw,
                            )
                        )
        findings.extend(
            _rule_lint_findings(ctx, pathctx, source_dir, target_root, rule_records)
        )
        return findings
