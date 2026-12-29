"""Memory template presence/emptiness gate and optional structured lint (no storage engine)."""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from ..frontmatter import rel_path
from ..layout import resolve_path_context
from ..model import Finding
from .base import Gate, GateContext

REQUIRED_MEMORY_FILES = ("status.md", "conventions.md", "decisions.md", "pitfalls.md", "backlog.md")
OPTIONAL_MEMORY_FILES = ("history-archive.md",)

C_HEADING_RE = re.compile(r"^##\s+C(\d+)\b", re.M)
PIT_HEADING_RE = re.compile(r"^##\s+PIT-(\d+)\b", re.M)
D_HEADING_RE = re.compile(r"^##\s+D(\d+):", re.M)
CHUNK_FILE_RE = re.compile(r"^D(\d+)-D(\d+)\.md$")
REF_RE = re.compile(r"\b(C\d+|D\d+|PIT-\d+)\b")
CLAIM_RE = re.compile(
    r"(?i)\b(covered by|stays covered|remains covered|is tested|are tested|tested by|"
    r"verified by|proven by|is checked by|are checked by)\b"
)
EVIDENCE_RE = re.compile(r"`[^`]+`|\b(?:bash|python|python3|cmake|pytest|unittest)\b|\bscripts/|\btests/")
FENCE_RE = re.compile(r"```.*?```", re.S)


def _read(path: str) -> Optional[str]:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError):
        return None


def _strip_code(text: str) -> str:
    text = FENCE_RE.sub("", text)
    return re.sub(r"`[^`\n]*`", "", text)


def _structured_findings(
    ctx: GateContext,
    pathctx: Any,
    memory_dir: str,
    target_root: str,
    file_contents: Dict[str, str],
) -> List[Finding]:
    findings: List[Finding] = []
    lint = getattr(ctx.config, "memory_lint", None)
    profile = getattr(lint, "profile", "off")
    if profile != "structured" or lint is None:
        return findings
    allow = set(str(item) for item in lint.allow_ids)

    def display(path: str) -> str:
        return rel_path(path, target_root)

    seen: Dict[str, Dict[int, str]] = {"C": {}, "D": {}, "PIT": {}}
    defined: Set[str] = set(allow)

    def add_ids(kind: str, text: str, path: str, regex: Any) -> List[int]:
        ids: List[int] = []
        for raw in regex.findall(text):
            value = int(raw)
            ids.append(value)
            token = "%s%s" % (kind, value) if kind != "PIT" else "PIT-%d" % value
            defined.add(token)
            if value in seen[kind]:
                findings.append(
                    Finding(
                        "MEMORY_DUPLICATE_ID",
                        "error",
                        display(path),
                        "duplicate %s id %s" % (kind, token),
                    )
                )
            else:
                seen[kind][value] = display(path)
        return ids

    conventions = file_contents.get("conventions.md", "")
    pitfalls = file_contents.get("pitfalls.md", "")
    decisions = file_contents.get("decisions.md", "")
    add_ids("C", conventions, os.path.join(memory_dir, "conventions.md"), C_HEADING_RE)
    add_ids("PIT", pitfalls, os.path.join(memory_dir, "pitfalls.md"), PIT_HEADING_RE)
    active_d_ids = add_ids("D", decisions, os.path.join(memory_dir, "decisions.md"), D_HEADING_RE)

    decisions_dir = os.path.join(memory_dir, "decisions")
    chunk_entries: List[Tuple[str, List[int], str]] = []
    decision_texts: List[Tuple[str, str]] = [("decisions.md", decisions)]
    if os.path.isdir(decisions_dir) and not os.path.islink(decisions_dir):
        for filename in sorted(os.listdir(decisions_dir)):
            if not filename.endswith(".md") or filename == "INDEX.md":
                continue
            path = os.path.join(decisions_dir, filename)
            if os.path.islink(path) or not os.path.isfile(path):
                continue
            content = _read(path)
            if content is None:
                continue
            file_contents[os.path.join("decisions", filename)] = content
            decision_texts.append((os.path.join("decisions", filename), content))
            match = CHUNK_FILE_RE.match(filename)
            if not match:
                continue
            lo, hi = int(match.group(1)), int(match.group(2))
            ids = [int(raw) for raw in D_HEADING_RE.findall(content)]
            if lo > hi:
                findings.append(
                    Finding(
                        "MEMORY_CHUNK_RANGE",
                        "error",
                        display(path),
                        "decision chunk filename range is inverted: %s" % filename,
                    )
                )
            for value in ids:
                token = "D%d" % value
                defined.add(token)
                if value < lo or value > hi:
                    findings.append(
                        Finding(
                            "MEMORY_CHUNK_RANGE",
                            "error",
                            display(path),
                            "decision %s is outside chunk filename range D%d-D%d" % (token, lo, hi),
                        )
                    )
                if value in seen["D"]:
                    findings.append(
                        Finding(
                            "MEMORY_DUPLICATE_ID",
                            "error",
                            display(path),
                            "duplicate D id %s" % token,
                        )
                    )
                else:
                    seen["D"][value] = display(path)
            if len(ids) > lint.max_chunk_entries:
                findings.append(
                    Finding(
                        "MEMORY_SIZE_EXCEEDED",
                        "error",
                        display(path),
                        "decision chunk has %d entries, over max_chunk_entries=%d"
                        % (len(ids), lint.max_chunk_entries),
                    )
                )
            chunk_entries.append((filename, ids, content))

    # Chunk/index freshness: an existing index (or any chunk) must reference every chunk and decision ID.
    index_path = os.path.join(decisions_dir, "INDEX.md")
    if os.path.isfile(index_path) or chunk_entries:
        index_text = _read(index_path)
        if index_text is None:
            findings.append(
                Finding(
                    "MEMORY_INDEX_STALE",
                    "error",
                    display(index_path),
                    "decisions/INDEX.md is missing or reads as non-UTF-8; regenerate the decision index",
                )
            )
        else:
            missing: List[str] = []
            for filename, _ids, _content in chunk_entries:
                if filename not in index_text:
                    missing.append(filename)
            for value in sorted(seen["D"]):
                if not re.search(r"\bD%d\b" % value, index_text):
                    missing.append("D%d" % value)
            if missing:
                findings.append(
                    Finding(
                        "MEMORY_INDEX_STALE",
                        "error",
                        display(index_path),
                        "decision index is stale or incomplete: %s" % ", ".join(missing),
                    )
                )

    # Size bounds.
    for name, content in file_contents.items():
        path = os.path.join(memory_dir, *name.split("/"))
        rel = display(path)
        size = len(content.encode("utf-8"))
        limit = lint.max_status_bytes if name == "status.md" else lint.max_file_bytes
        if size > limit:
            findings.append(
                Finding(
                    "MEMORY_SIZE_EXCEEDED",
                    "error",
                    rel,
                    "memory file is %d bytes, over configured limit %d" % (size, limit),
                )
            )

    # Local citation resolution (active memory files + chunks, excluding generated index).
    for name in sorted(file_contents):
        if name == "decisions/INDEX.md":
            continue
        content = file_contents[name]
        path = os.path.join(memory_dir, *name.split("/"))
        rel = display(path)
        clean = _strip_code(content)
        reported = set()
        for match in REF_RE.finditer(clean):
            token = match.group(1)
            if token in defined or token in allow or token in reported:
                continue
            reported.add(token)
            findings.append(
                Finding(
                    "MEMORY_DANGLING_REFERENCE",
                    "error",
                    rel,
                    "memory reference %s does not resolve to a local ID or allowlist" % token,
                )
            )

    # Optional evidence-claim lint on decision entries.
    if lint.evidence_lint:
        for rel_name, content in decision_texts:
            path = os.path.join(memory_dir, *rel_name.split("/"))
            blocks = re.split(r"(?m)^(?=##\s+D\d+:)", content)
            for block in blocks:
                sentences = re.split(r"(?<=[.!?])\s+", " ".join(block.split()))
                for sentence in sentences:
                    if CLAIM_RE.search(sentence) and not EVIDENCE_RE.search(sentence):
                        findings.append(
                            Finding(
                                "MEMORY_UNEVIDENCED_CLAIM",
                                "error",
                                display(path),
                                "claim names no command/test evidence: %s" % sentence[:160],
                            )
                        )

    # Digest consistency with the generated root document memory marker (Task 1 digest modes).
    root_docs = getattr(ctx.config, "root_docs", None)
    if root_docs is not None and "memory" in list(getattr(root_docs, "managed", [])):
        from ..render_docs import ROOT_DOCS, memory_entries_from_dir, render_memory_section

        memories = memory_entries_from_dir(memory_dir)
        marker = root_docs.markers.get("memory", "agents-memory")
        marker_re = re.compile(
            r"<!--\s*BEGIN:%s\s*-->\n?(.*?)\n?<!--\s*END:%s\s*-->" % (re.escape(marker), re.escape(marker)),
            re.S,
        )
        memory_cfg = getattr(ctx.config, "memory", None)
        omitted = memory_cfg is None or not bool(getattr(memory_cfg, "configured", False))
        memory_active = bool(
            memory_cfg is not None
            and getattr(memory_cfg, "configured", False)
            and getattr(memory_cfg, "backend", "none") not in ("none", "", None)
        )
        for filename in ROOT_DOCS:
            path = os.path.join(target_root, filename)
            text = _read(path)
            if text is None:
                continue
            match = marker_re.search(text)
            if not match:
                continue
            current = match.group(1).strip("\n")
            if omitted and not memory_active and not current.strip():
                expected = ""
            else:
                expected = render_memory_section(memories, "zh-CN" if "zh-CN" in filename else "en", memory=memory_cfg)
            if current != expected.strip("\n"):
                findings.append(
                    Finding(
                        "MEMORY_DIGEST_STALE",
                        "error",
                        filename,
                        "memory digest marker content is stale for current memory/digest mode; run agents-kit sync",
                    )
                )
    return findings


class MemoryGate(Gate):
    name = "memory"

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
        memory_dir = os.path.join(source_dir, "memorys")
        findings: List[Finding] = []
        file_contents: Dict[str, str] = {}
        memory = getattr(ctx.config, "memory", None) if ctx.config is not None else None
        memory_active = bool(
            memory is not None
            and getattr(memory, "configured", False)
            and getattr(memory, "backend", "none") not in ("none", "", None)
        )
        if os.path.islink(memory_dir):
            findings.append(
                Finding("MEMORY_DIR_SYMLINK", "error", rel_path(memory_dir, target_root), "memory directory must not be a symlink")
            )
            return findings
        if not os.path.isdir(memory_dir):
            if memory_active:
                findings.append(
                    Finding(
                        "MEMORY_DIR_MISSING",
                        "error",
                        rel_path(memory_dir, target_root),
                        "configured memory backend requires canonical memory templates; run agents-kit packs install "
                        "memorys/status memorys/conventions memorys/decisions memorys/pitfalls memorys/backlog",
                    )
                )
            return findings
        for name in REQUIRED_MEMORY_FILES:
            path = os.path.join(memory_dir, name)
            display = rel_path(path, target_root)
            if os.path.islink(path):
                findings.append(
                    Finding("MEMORY_FILE_SYMLINK", "error", display, "memory file must not be a symlink")
                )
                continue
            if not os.path.isfile(path):
                findings.append(Finding("MEMORY_FILE_MISSING", "error", display, "required memory file is missing"))
                continue
            try:
                with open(path, encoding="utf-8") as handle:
                    content = handle.read()
            except (OSError, UnicodeDecodeError):
                findings.append(Finding("MEMORY_FILE_UNREADABLE", "error", display, "cannot read memory file"))
                continue
            if not content.strip():
                findings.append(Finding("MEMORY_FILE_EMPTY", "error", display, "memory file is empty"))
            file_contents[name] = content
        for name in OPTIONAL_MEMORY_FILES:
            path = os.path.join(memory_dir, name)
            if os.path.islink(path) or not os.path.isfile(path):
                continue
            content = _read(path)
            if content is not None:
                file_contents[name] = content
        findings.extend(_structured_findings(ctx, pathctx, memory_dir, target_root, file_contents))
        return findings
