"""Root marker pairing/content and kit.lock consistency gate."""

from __future__ import annotations

import hashlib
import os
import re
from typing import Any, List, Tuple

from ..adapters.render import expected_adapter_plan, stale_adapter_outputs
from ..config import ConfigError, load_lock
from ..pack_catalog import pack_health
from ..layout import resolve_path_context
from ..model import DEFAULT_ROOT_DOC_MARKERS, ROOT_DOC_ROLES, Finding, RootDocsSpec
from ..transaction import JOURNAL_MANIFEST_REL, load_journal
from ..mcp import apply_memory_config, load_catalog, load_effective_mcp, resolve_servers
from ..mcp.eligibility import annotate_eligibility
from ..render_docs import (
    ROOT_DOCS,
    memory_entries_from_dir,
    render_root_docs,
    skill_entries_from_source,
)
from ..repo_templates import repo_template_findings
from .base import Gate, GateContext

BEGIN_RE = re.compile(r"<!--\s*BEGIN:([A-Za-z0-9_.-]+)\s*-->")
END_RE = re.compile(r"<!--\s*END:([A-Za-z0-9_.-]+)\s*-->")


def _check_markers(
    path: str, display: str, findings: List[Finding], marker_names: Any = None
) -> None:
    managed_names = set(marker_names if marker_names is not None else DEFAULT_ROOT_DOC_MARKERS.values())
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except (OSError, UnicodeDecodeError):
        findings.append(Finding("DRIFT_MARKER_UNREADABLE", "error", display, "cannot read root document"))
        return
    open_markers = {}
    for lineno, line in enumerate(lines, 1):
        m = BEGIN_RE.search(line)
        if m:
            name = m.group(1)
            if name not in managed_names:
                continue
            if name in open_markers:
                findings.append(Finding("DRIFT_MARKER_DUPLICATE", "error", display, "duplicate BEGIN marker %r at line %d" % (name, lineno)))
            open_markers[name] = lineno
            continue
        m = END_RE.search(line)
        if m:
            name = m.group(1)
            if name not in managed_names:
                continue
            if name not in open_markers:
                findings.append(Finding("DRIFT_MARKER_UNPAIRED", "error", display, "END marker %r without matching BEGIN at line %d" % (name, lineno)))
            else:
                del open_markers[name]
    for name, lineno in sorted(open_markers.items()):
        findings.append(Finding("DRIFT_MARKER_UNCLOSED", "error", display, "BEGIN marker %r at line %d has no END marker" % (name, lineno)))


def marker_findings(
    repo: str,
    skills: List[Tuple[str, str]],
    memories: List[Tuple[str, str]],
    memory: Any = None,
    mcp_entries: Any = None,
    root_docs: Any = None,
) -> List[Finding]:
    findings: List[Finding] = []
    spec = root_docs if isinstance(root_docs, RootDocsSpec) else RootDocsSpec()
    managed_roles = [role for role in ROOT_DOC_ROLES if role in set(spec.managed)]
    if not managed_roles:
        return findings
    managed_markers = [spec.markers[role] for role in managed_roles]
    for filename in ROOT_DOCS:
        path = os.path.join(repo, filename)
        if os.path.isfile(path):
            _check_markers(path, filename, findings, managed_markers)
    planned = render_root_docs(
        repo,
        skills,
        memories,
        memory=memory,
        mcp_entries=mcp_entries,
        root_docs=spec,
    )
    for filename in ROOT_DOCS:
        path = os.path.join(repo, filename)
        if not os.path.isfile(path):
            if filename in planned:
                findings.append(
                    Finding(
                        "DRIFT_ROOT_DOC_MISSING",
                        "error",
                        filename,
                        "expected root document with generated markers is missing; run agents-kit sync",
                    )
                )
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                actual = handle.read()
        except (OSError, UnicodeDecodeError):
            if filename in planned:
                findings.append(
                    Finding(
                        "DRIFT_MARKER_UNREADABLE",
                        "error",
                        filename,
                        "cannot read root document",
                    )
                )
            continue
        if filename in planned:
            expected, _ = planned[filename]
            if actual != expected:
                findings.append(
                    Finding(
                        "DRIFT_MARKER_CONTENT",
                        "error",
                        filename,
                        "generated AGENTS marker region differs from .agents/ sources; run agents-kit sync",
                    )
                )
        if spec.max_bytes is not None:
            has_managed_pair = any(
                ("<!-- BEGIN:%s -->" % marker) in actual
                and ("<!-- END:%s -->" % marker) in actual
                for marker in managed_markers
            )
            if (has_managed_pair or filename in planned) and len(actual.encode("utf-8")) > spec.max_bytes:
                findings.append(
                    Finding(
                        "ROOT_DOC_BUDGET_EXCEEDED",
                        "error",
                        filename,
                        "root document is %d bytes, over configured root_docs.max_bytes=%d"
                        % (len(actual.encode("utf-8")), spec.max_bytes),
                    )
                )
    return findings


def journal_findings(repo: str) -> List[Finding]:
    """Report a pending durable transaction journal; read-only."""
    manifest = os.path.join(repo, *JOURNAL_MANIFEST_REL.split("/"))
    if not os.path.lexists(manifest):
        return []
    try:
        data = load_journal(repo)
    except OSError as exc:
        return [
            Finding(
                "TRANSACTION_JOURNAL_INVALID",
                "error",
                JOURNAL_MANIFEST_REL,
                "invalid transaction journal: %s; inspect with agents-kit recover" % exc,
            )
        ]
    if data is None:
        return []
    if data.get("state") == "committed":
        message = (
            "committed transaction journal remains; run agents-kit recover --write to remove leftovers"
        )
    else:
        message = (
            "unfinished transaction journal (state=active); run agents-kit recover --write to restore original files"
        )
    return [Finding("TRANSACTION_JOURNAL_PENDING", "error", JOURNAL_MANIFEST_REL, message)]


def lock_findings(repo: str) -> List[Finding]:
    findings: List[Finding] = []
    try:
        lock = load_lock(repo)
    except ConfigError as exc:
        findings.append(Finding("DRIFT_LOCK_INVALID", "error", ".agents/kit.lock", str(exc)))
        return findings
    if lock is None:
        return findings

    def _check_hash_map(mapping, missing_code, mismatch_code, label):
        for rel_path_value, expected in sorted(mapping.items()):
            if isinstance(expected, dict):
                if expected.get("overridden") is True:
                    continue
                expected = str(expected.get("sha256") or "")
                if not expected:
                    continue
            expected = str(expected)
            path = os.path.join(repo, *rel_path_value.replace("\\", "/").split("/"))
            display = rel_path_value.replace("\\", "/")
            if not os.path.isfile(path):
                findings.append(Finding(missing_code, "error", display, "kit.lock lists a missing %s" % label))
                continue
            try:
                with open(path, "rb") as handle:
                    digest = hashlib.sha256(handle.read()).hexdigest()
            except OSError:
                findings.append(Finding("DRIFT_LOCK_FILE_UNREADABLE", "error", display, "cannot read kit.lock listed file"))
                continue
            if digest != expected:
                findings.append(Finding(mismatch_code, "error", display, "file hash differs from kit.lock"))
    _check_hash_map(lock.files, "DRIFT_LOCK_FILE_MISSING", "DRIFT_LOCK_MISMATCH", "file")
    _check_hash_map(
        (lock.packs or {}).get("files") or {},
        "DRIFT_PACK_FILE_MISSING",
        "DRIFT_PACK_MISMATCH",
        "pack file",
    )
    findings.extend(_pack_source_findings(repo, lock))
    return findings


def _pack_source_findings(repo: str, lock: Any) -> List[Finding]:
    """Warn when current pack sources differ from recorded ledger baselines (ADR-0028)."""
    files_map = (lock.packs or {}).get("files") or {}
    if not files_map:
        return []
    records = {
        str(key).replace("\\", "/"): record
        for key, record in files_map.items()
        if isinstance(record, dict)
    }
    health = pack_health(repo, lock)
    findings: List[Finding] = []
    for dest in health.get("stale") or []:
        record = records.get(dest) or {}
        pack_id = str(record.get("pack") or "")
        findings.append(
            Finding(
                "PACK_SOURCE_UPDATED",
                "warning",
                dest,
                "installed pack file is older than current pack %s source; run agents-kit packs install --declared (or packs install %s)"
                % (pack_id, pack_id),
            )
        )
    for dest in health.get("override_source_updated") or []:
        record = records.get(dest) or {}
        pack_id = str(record.get("pack") or "")
        findings.append(
            Finding(
                "PACK_SOURCE_UPDATED",
                "warning",
                dest,
                "pack %s changed since this override baseline was recorded; run agents-kit packs install --declared (keeps local overrides) or packs install %s --dry-run to review"
                % (pack_id, pack_id),
            )
        )
    for dest in health.get("source_unavailable") or []:
        record = records.get(dest) or {}
        pack_id = str(record.get("pack") or "")
        findings.append(
            Finding(
                "PACK_SOURCE_UNAVAILABLE",
                "warning",
                dest,
                "pack source is unavailable in the current kit (pack %s); refresh packs or verify the installation" % pack_id,
            )
        )
    return findings


def pack_declaration_findings(repo: str, declared_packs: List[str]) -> List[Finding]:
    """Check targets.json.packs against kit.lock selected pack ids when a pack ledger exists."""
    if not declared_packs:
        return []
    try:
        lock = load_lock(repo)
    except ConfigError:
        return []
    if lock is None or not lock.packs:
        return []
    selected = set(str(x) for x in (lock.packs.get("selected") or []))
    findings: List[Finding] = []
    for pack_id in declared_packs:
        if pack_id not in selected:
            findings.append(
                Finding(
                    "PACK_DECLARATION_MISSING",
                    "warning",
                    ".agents/targets.json",
                    "declared pack %r is not recorded in kit.lock packs.selected; run agents-kit packs install --adopt (or packs install) for it"
                    % pack_id,
                )
            )
    return findings


def adapter_output_findings(
    target_root: str,
    planned: List[Any],
    sync_command: str = "agents-kit sync",
) -> List[Finding]:
    """Check planned adapter outputs on disk (shared by drift gate and workspace check)."""
    findings: List[Finding] = []
    sync_hint = "run " + sync_command
    for item in planned:
        full = os.path.join(target_root, *item.path.split("/"))
        if item.policy == "symlink":
            if not os.path.lexists(full):
                findings.append(
                    Finding(
                        "ADAPTER_GENERATED_MISSING",
                        "error",
                        item.path,
                        "generated host link is missing; %s" % sync_hint,
                    )
                )
            elif not os.path.islink(full) or os.readlink(full) != item.content:
                findings.append(
                    Finding(
                        "ADAPTER_DRIFT",
                        "error",
                        item.path,
                        "generated host link does not match adapter plan; %s" % sync_hint,
                    )
                )
            continue
        if not os.path.isfile(full):
            findings.append(
                Finding(
                    "ADAPTER_GENERATED_MISSING",
                    "error",
                    item.path,
                    "generated host file is missing; %s" % sync_hint,
                )
            )
            continue
        try:
            with open(full, "rb") as handle:
                actual_bytes = handle.read()
        except OSError:
            findings.append(Finding("ADAPTER_DRIFT", "error", item.path, "cannot read generated host file"))
            continue
        expected_bytes = item.content if isinstance(item.content, bytes) else item.content.encode("utf-8")
        if actual_bytes != expected_bytes:
            findings.append(
                Finding(
                    "ADAPTER_DRIFT",
                    "error",
                    item.path,
                    "generated host file does not match adapter plan; %s" % sync_hint,
                )
            )
    return findings


class DriftGate(Gate):
    name = "drift"

    def validate(self, ctx: GateContext) -> List[Finding]:
        options = ctx.options or {}
        pathctx = resolve_path_context(
            ctx.repo,
            source=options.get("source"),
            target_root=options.get("target_root"),
            targets=options.get("targets"),
        )
        target_root = pathctx.target_root
        source_dir = pathctx.source_dir
        skills = skill_entries_from_source(source_dir)
        memories = memory_entries_from_dir(os.path.join(source_dir, "memorys"))
        router_entries = []
        try:
            mcp_cfg = load_effective_mcp(pathctx)
            if mcp_cfg.found:
                mcp_cfg = apply_memory_config(mcp_cfg, ctx.config.memory if ctx.config is not None else None)
                router_entries = resolve_servers(load_catalog(), mcp_cfg, target_root)
                router_entries = annotate_eligibility(router_entries, target_root, mcp_cfg.launcher)
        except ConfigError:
            router_entries = []
        findings: List[Finding] = marker_findings(
            target_root,
            skills,
            memories,
            memory=ctx.config.memory,
            mcp_entries=router_entries,
            root_docs=ctx.config.root_docs,
        )
        findings.extend(lock_findings(target_root))
        findings.extend(journal_findings(target_root))
        findings.extend(pack_declaration_findings(target_root, list(ctx.config.packs or [])))
        try:
            adapter_files, adapter_warnings = expected_adapter_plan(
                target_root, ctx.config, source_dir
            )
            stale_findings, _ = stale_adapter_outputs(target_root, ctx.config, adapter_files)
        except ConfigError as exc:
            findings.append(Finding("ADAPTER_CONFIG_INVALID", "error", ".agents/targets.json", str(exc)))
            adapter_files = []
            adapter_warnings = []
            stale_findings = []
        findings.extend(adapter_warnings)
        findings.extend(stale_findings)
        findings.extend(adapter_output_findings(target_root, adapter_files))
        findings.extend(
            repo_template_findings(target_root, source_dir, ctx.config.repo_templates)
        )
        return findings
