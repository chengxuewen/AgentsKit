"""Rules reference and .agents Markdown link gate."""

from __future__ import annotations

import os
import re
from typing import List
from urllib.parse import unquote

from ..frontmatter import rel_path
from ..layout import resolve_path_context
from ..model import Finding
from .base import Gate, GateContext

FENCE_RE = re.compile(r"```.*?```", re.S)
INLINE_CODE_RE = re.compile(r"`[^`]*`")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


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
        return findings
