"""Optional resident-context/document size budget gate and inventory renderer."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List

from . import decision_archive
from .model import Finding

_CHUNK_FILE_RE = re.compile(r"^D(\d{4})-D(\d{4})\.md$")
_STATUS_REL = ".agents/memorys/status.md"
_AGENTS_REL = "AGENTS.md"


class BudgetError(Exception):
    """Raised when budget configuration/templates cannot be evaluated."""


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError) as exc:
        raise BudgetError("cannot read %s: %s" % (path, exc))


def _join(root: str, rel: str) -> str:
    return os.path.join(root, *rel.replace("\\", "/").split("/"))


def _size(path: str) -> int:
    return os.path.getsize(path) if os.path.isfile(path) else 0


def _planned_size(root: str, rel: str, overrides: Dict[str, str] = None) -> int:
    rel = rel.replace("\\", "/")
    if overrides and rel in overrides:
        return len(overrides[rel].encode("utf-8"))
    return _size(_join(root, rel))


def _instructions(root: str, spec: Dict[str, Any]) -> List[str]:
    path = _join(root, spec["file"])
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise BudgetError("cannot read instructions file %s: %s" % (spec["file"], exc))
    value = data.get("instructions") if isinstance(data, dict) else None
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise BudgetError("instructions[] in %s must be a list of strings" % spec["file"])
    return value


def _cap_for_doc(rel: str, docs_spec: Dict[str, Any]) -> int:
    for item in docs_spec.get("file_caps") or []:
        if rel == item["path"]:
            return int(item["max_bytes"])
    for item in docs_spec.get("prefix_caps") or []:
        if rel.startswith(item["prefix"]):
            return int(item["max_bytes"])
    return int(docs_spec["default_max_bytes"])


def _find_cap(spec: Dict[str, Any], path: str, fallback: int) -> int:
    for item in spec.get("files") or []:
        if item["path"] == path:
            return int(item["max_bytes"])
    return fallback


def render_budget_inventory(
    root: str, spec: Dict[str, Any], overrides: Dict[str, str] = None
) -> str:
    inventory = spec.get("inventory")
    if not inventory:
        raise BudgetError("budget_lint.inventory is not configured")
    root = os.path.abspath(root)
    instructions = _instructions(root, spec["instructions"])
    rows = []
    total = 0
    for rel in instructions:
        size = _planned_size(root, rel, overrides)
        total += size
        rows.append("| `%s` | %d | always-on | maintainer |" % (rel, size))
    instruction_set = set(instructions)
    rules_root = _join(root, inventory["rules_dir"])
    rule_rows = []
    if os.path.isdir(rules_root):
        for dirpath, _dirs, files in sorted(os.walk(rules_root)):
            for filename in sorted(files):
                if not filename.endswith(".md"):
                    continue
                path = os.path.join(dirpath, filename)
                rel = os.path.relpath(path, root).replace(os.sep, "/")
                state = "always-on" if rel in instruction_set else "on-demand"
                rule_rows.append("| `%s` | %d | %s | maintainer |" % (rel, _size(path), state))
    skills_root = _join(root, inventory["skills_dir"])
    skill_rows = []
    if os.path.isdir(skills_root):
        for name in sorted(os.listdir(skills_root)):
            path = os.path.join(skills_root, name)
            if os.path.isdir(path) and os.path.isfile(os.path.join(path, "SKILL.md")):
                skill_rows.append(
                    "| `%s` | `%s` | on-demand (TRIGGERS owner row) | maintainer |" % (name, name)
                )
    decisions = spec.get("decisions") or {}
    chunks = decision_archive.chunk_files(root)
    active = decision_archive.active_path(root)
    docs = spec.get("docs") or {}
    arch_rel = ""
    arch_cap = 0
    for item in docs.get("file_caps") or []:
        arch_rel, arch_cap = item["path"], int(item["max_bytes"])
        break
    plan_cap = docs.get("default_max_bytes", 0)
    for item in docs.get("prefix_caps") or []:
        if item["prefix"].rstrip("/") == "docs/plans":
            plan_cap = int(item["max_bytes"])
            break
    values = {
        "instructions_total": str(total),
        "instructions_cap": str(spec["instructions"]["max_total_bytes"]),
        "status_size": str(_planned_size(root, _STATUS_REL, overrides)),
        "status_cap": str(_find_cap(spec, _STATUS_REL, 0)),
        "agents_size": str(_planned_size(root, _AGENTS_REL, overrides)),
        "agents_cap": str(_find_cap(spec, _AGENTS_REL, 0)),
        "active_decisions_size": str(_size(str(active)) if active.is_file() else 0),
        "active_decisions_cap": str(decisions.get("active_max_bytes", 0)),
        "chunks_count": str(len(chunks)),
        "chunk_cap": str(decisions.get("chunk_max_bytes", 0)),
        "chunk_entries_cap": str(decisions.get("chunk_max_entries", 0)),
        "architecture_size": str(_size(_join(root, arch_rel)) if arch_rel else 0),
        "architecture_cap": str(arch_cap),
        "doc_cap": str(docs.get("default_max_bytes", 0)),
        "plan_cap": str(plan_cap),
        "instruction_rows": "\n".join(rows),
        "rule_rows": "\n".join(rule_rows),
        "skill_rows": "\n".join(skill_rows),
    }
    template = _read(_join(root, inventory["template"]))
    out = template
    for key, value in values.items():
        out = out.replace("{{%s}}" % key, value)
    return out


def budget_findings(target_root: str, spec: Dict[str, Any]) -> List[Finding]:
    if not spec or spec.get("profile") != "strict":
        return []
    findings: List[Finding] = []
    try:
        instructions = _instructions(target_root, spec["instructions"])
    except BudgetError as exc:
        return [Finding("BUDGET_INSTRUCTIONS_INVALID", "error", ".agents/targets.json", str(exc))]
    total = 0
    for rel in instructions:
        path = _join(target_root, rel)
        if not os.path.isfile(path):
            findings.append(
                Finding("BUDGET_INSTRUCTIONS_MISSING", "error", rel, "mounted instruction missing: %s" % rel)
            )
            continue
        total += _size(path)
    max_total = int(spec["instructions"]["max_total_bytes"])
    if total > max_total:
        findings.append(
            Finding(
                "BUDGET_INSTRUCTIONS_EXCEEDED",
                "error",
                spec["instructions"]["file"],
                "instructions[] total %d > %d" % (total, max_total),
            )
        )
    for item in spec.get("files") or []:
        path = _join(target_root, item["path"])
        if not os.path.isfile(path):
            findings.append(
                Finding("BUDGET_FILE_MISSING", "error", item["path"], "missing %s" % item["path"])
            )
            continue
        if _size(path) > int(item["max_bytes"]):
            findings.append(
                Finding(
                    "BUDGET_FILE_EXCEEDED",
                    "error",
                    item["path"],
                    "%s %d > %d" % (item["path"], _size(path), int(item["max_bytes"])),
                )
            )
    decisions = spec.get("decisions") or {}
    if decisions:
        active = decision_archive.active_path(target_root)
        active_cap = int(decisions["active_max_bytes"])
        if active.is_file() and _size(str(active)) > active_cap:
            findings.append(
                Finding(
                    "BUDGET_ACTIVE_DECISIONS_EXCEEDED",
                    "error",
                    decision_archive.ACTIVE_REL,
                    "active decisions %d > %d" % (_size(str(active)), active_cap),
                )
            )
        chunks = decision_archive.chunk_files(target_root)
        prev_max = 0
        chunk_cap = int(decisions["chunk_max_bytes"])
        entry_cap = int(decisions["chunk_max_entries"])
        for path in chunks:
            size = _size(str(path))
            if size > chunk_cap:
                findings.append(
                    Finding(
                        "BUDGET_CHUNK_EXCEEDED",
                        "error",
                        decision_archive.ARCHIVE_DIR_REL + "/" + path.name,
                        "decision chunk over cap: %s %d > %d" % (path.name, size, chunk_cap),
                    )
                )
            parsed = decision_archive.parse_decisions_text(path.read_text(encoding="utf-8"))
            if not parsed:
                findings.append(
                    Finding(
                        "BUDGET_CHUNK_EMPTY",
                        "error",
                        decision_archive.ARCHIVE_DIR_REL + "/" + path.name,
                        "decision chunk has no D entries: %s" % path.name,
                    )
                )
                continue
            if len(parsed) > entry_cap:
                findings.append(
                    Finding(
                        "BUDGET_CHUNK_ENTRIES_EXCEEDED",
                        "error",
                        decision_archive.ARCHIVE_DIR_REL + "/" + path.name,
                        "decision chunk over entry cap: %s %d > %d" % (path.name, len(parsed), entry_cap),
                    )
                )
            match = _CHUNK_FILE_RE.match(path.name)
            lo, hi = parsed[0][0], parsed[-1][0]
            if match and (int(match.group(1)) != lo or int(match.group(2)) != hi):
                findings.append(
                    Finding(
                        "BUDGET_CHUNK_RANGE",
                        "error",
                        decision_archive.ARCHIVE_DIR_REL + "/" + path.name,
                        "decision chunk range mismatch: %s has D%d-D%d" % (path.name, lo, hi),
                    )
                )
            if lo <= prev_max:
                findings.append(
                    Finding(
                        "BUDGET_CHUNK_OVERLAP",
                        "error",
                        decision_archive.ARCHIVE_DIR_REL + "/" + path.name,
                        "decision chunks overlap/gap at D%d (%s)" % (lo, path.name),
                    )
                )
            prev_max = max(prev_max, hi)
        if chunks:
            idx = decision_archive.archive_dir(target_root) / decision_archive.INDEX_NAME
            idx_rel = decision_archive.ARCHIVE_DIR_REL + "/" + decision_archive.INDEX_NAME
            if not idx.is_file():
                findings.append(Finding("BUDGET_DECISIONS_INDEX_MISSING", "error", idx_rel, "decisions index missing"))
            elif idx.read_text(encoding="utf-8") != decision_archive.render_index(target_root):
                findings.append(
                    Finding("BUDGET_DECISIONS_INDEX_STALE", "error", idx_rel, "decisions index stale")
                )
        if active.is_file():
            active_ids = [
                n for n, _t, _b in decision_archive.parse_decisions_text(active.read_text(encoding="utf-8"))
            ]
            late = [n for n in active_ids if n <= prev_max]
            if late:
                findings.append(
                    Finding(
                        "BUDGET_ACTIVE_TAIL_ORDER",
                        "error",
                        decision_archive.ACTIVE_REL,
                        "active decisions entries must be after archived chunks: %s" % late,
                    )
                )
    docs = spec.get("docs") or {}
    if docs:
        docs_root = _join(target_root, docs["root"])
        if os.path.isdir(docs_root):
            for dirpath, _dirs, files in sorted(os.walk(docs_root)):
                for filename in sorted(files):
                    if not filename.endswith(".md"):
                        continue
                    path = os.path.join(dirpath, filename)
                    rel = os.path.relpath(path, target_root).replace(os.sep, "/")
                    cap = _cap_for_doc(rel, docs)
                    if _size(path) > cap:
                        findings.append(
                            Finding("BUDGET_DOC_EXCEEDED", "error", rel, "doc %s %d > %d" % (rel, _size(path), cap))
                        )
    inventory = spec.get("inventory")
    if inventory:
        try:
            expected = render_budget_inventory(target_root, spec)
        except BudgetError as exc:
            findings.append(
                Finding("BUDGET_INVENTORY_INVALID", "error", ".agents/targets.json", str(exc))
            )
        else:
            path = _join(target_root, inventory["path"])
            if not os.path.isfile(path):
                findings.append(
                    Finding(
                        "BUDGET_INVENTORY_MISSING",
                        "error",
                        inventory["path"],
                        "missing %s (run agents-kit sync)" % inventory["path"],
                    )
                )
            else:
                actual = _read(path)
                if actual != expected:
                    findings.append(
                        Finding(
                            "BUDGET_INVENTORY_STALE",
                            "error",
                            inventory["path"],
                            "%s stale (run agents-kit sync)" % inventory["path"],
                        )
                    )
    return findings
