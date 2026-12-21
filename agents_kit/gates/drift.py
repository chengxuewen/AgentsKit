"""Root marker pairing and kit.lock consistency gate."""

from __future__ import annotations

import hashlib
import os
import re
from typing import List

from ..adapters.render import expected_adapter_plan
from ..config import ConfigError, load_lock
from ..frontmatter import rel_path
from ..mcp import resolve_path_context
from ..model import Finding
from .base import Gate, GateContext

BEGIN_RE = re.compile(r"<!--\s*BEGIN:([A-Za-z0-9_.-]+)\s*-->")
END_RE = re.compile(r"<!--\s*END:([A-Za-z0-9_.-]+)\s*-->")


def _check_markers(path: str, display: str, findings: List[Finding]) -> None:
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
            if name in open_markers:
                findings.append(Finding("DRIFT_MARKER_DUPLICATE", "error", display, "duplicate BEGIN marker %r at line %d" % (name, lineno)))
            open_markers[name] = lineno
            continue
        m = END_RE.search(line)
        if m:
            name = m.group(1)
            if name not in open_markers:
                findings.append(Finding("DRIFT_MARKER_UNPAIRED", "error", display, "END marker %r without matching BEGIN at line %d" % (name, lineno)))
            else:
                del open_markers[name]
    for name, lineno in sorted(open_markers.items()):
        findings.append(Finding("DRIFT_MARKER_UNCLOSED", "error", display, "BEGIN marker %r at line %d has no END marker" % (name, lineno)))


class DriftGate(Gate):
    name = "drift"

    def validate(self, ctx: GateContext) -> List[Finding]:
        findings: List[Finding] = []
        for filename in ("AGENTS.md", "AGENTS.zh-CN.md"):
            path = os.path.join(ctx.repo, filename)
            if os.path.isfile(path):
                _check_markers(path, filename, findings)
        try:
            lock = load_lock(ctx.repo)
        except ConfigError as exc:
            findings.append(Finding("DRIFT_LOCK_INVALID", "error", ".agents/kit.lock", str(exc)))
            lock = None
        if lock is not None:
            for rel_path_value, expected in sorted(lock.files.items()):
                path = os.path.join(ctx.repo, *rel_path_value.replace("\\", "/").split("/"))
                display = rel_path_value.replace("\\", "/")
                if not os.path.isfile(path):
                    findings.append(Finding("DRIFT_LOCK_FILE_MISSING", "error", display, "kit.lock lists a missing file"))
                    continue
                with open(path, "rb") as handle:
                    digest = hashlib.sha256(handle.read()).hexdigest()
                if digest != expected:
                    findings.append(Finding("DRIFT_LOCK_MISMATCH", "error", display, "file hash differs from kit.lock"))
        options = ctx.options or {}
        pathctx = resolve_path_context(
            ctx.repo,
            source=options.get("source"),
            target_root=options.get("target_root"),
            targets=options.get("targets"),
        )
        target_root = pathctx["target_root"]
        try:
            adapter_files, adapter_warnings = expected_adapter_plan(
                target_root, ctx.config, pathctx["source_dir"]
            )
        except ConfigError as exc:
            findings.append(Finding("ADAPTER_CONFIG_INVALID", "error", ".agents/targets.json", str(exc)))
            adapter_files = []
            adapter_warnings = []
        findings.extend(adapter_warnings)
        for item in adapter_files:
            full = os.path.join(target_root, *item.path.split("/"))
            if item.policy == "symlink":
                if not os.path.lexists(full):
                    findings.append(
                        Finding("ADAPTER_GENERATED_MISSING", "error", item.path, "generated host link is missing; run agents-kit sync")
                    )
                elif not os.path.islink(full) or os.readlink(full) != item.content:
                    findings.append(
                        Finding("ADAPTER_DRIFT", "error", item.path, "generated host link does not match adapter plan; run agents-kit sync")
                    )
                continue
            if not os.path.isfile(full):
                findings.append(
                    Finding("ADAPTER_GENERATED_MISSING", "error", item.path, "generated host file is missing; run agents-kit sync")
                )
                continue
            try:
                with open(full, encoding="utf-8") as handle:
                    actual = handle.read()
            except (OSError, UnicodeDecodeError):
                findings.append(Finding("ADAPTER_DRIFT", "error", item.path, "cannot read generated host file"))
                continue
            if actual != item.content:
                findings.append(
                    Finding("ADAPTER_DRIFT", "error", item.path, "generated host file does not match adapter plan; run agents-kit sync")
                )
        return findings
