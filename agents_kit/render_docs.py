"""Deterministic root document marker rendering (AGENTS.md / AGENTS.zh-CN.md)."""

from __future__ import annotations

import os
import re
from collections import OrderedDict
from typing import Any, Dict, Iterable, List, Tuple

from .frontmatter import parse_frontmatter

SKILL_MARKER = "agents-skills"
MEMORY_MARKER = "agents-memory"
ROOT_DOCS = ("AGENTS.md", "AGENTS.zh-CN.md")
MEMORY_ORDER = ("status.md", "conventions.md", "decisions.md", "pitfalls.md", "backlog.md")


def _decode(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def _description_of(text: str) -> str:
    meta, _ = parse_frontmatter(text)
    if not isinstance(meta, dict):
        return ""
    return str(meta.get("description") or "").strip()


def skill_entries_from_source(source_dir: str) -> List[Tuple[str, str]]:
    skills_dir = os.path.join(source_dir, "skills")
    entries: List[Tuple[str, str]] = []
    if not os.path.isdir(skills_dir) or os.path.islink(skills_dir):
        return entries
    for name in sorted(os.listdir(skills_dir)):
        skill_dir = os.path.join(skills_dir, name)
        if os.path.islink(skill_dir) or not os.path.isdir(skill_dir):
            continue
        skill_md = os.path.join(skill_dir, "SKILL.md")
        if os.path.islink(skill_md) or not os.path.isfile(skill_md):
            continue
        try:
            with open(skill_md, encoding="utf-8") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError):
            continue
        entries.append((name, _description_of(text)))
    return entries


def skill_entries_from_files(files: Dict[str, Any]) -> List[Tuple[str, str]]:
    entries: List[Tuple[str, str]] = []
    for rel in sorted(files):
        parts = rel.split("/")
        if len(parts) != 3 or parts[0] != "skills" or parts[2] != "SKILL.md":
            continue
        text = _decode(files[rel])
        entries.append((parts[1], _description_of(text)))
    return entries


def memory_entries_from_dir(memory_dir: str) -> List[Tuple[str, str]]:
    result: List[Tuple[str, str]] = []
    if not os.path.isdir(memory_dir) or os.path.islink(memory_dir):
        return result
    names: List[str] = [name for name in MEMORY_ORDER if os.path.isfile(os.path.join(memory_dir, name))]
    for name in sorted(os.listdir(memory_dir)):
        if name.endswith(".md") and name not in names:
            names.append(name)
    for name in names:
        path = os.path.join(memory_dir, name)
        if os.path.islink(path) or not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                content = handle.read()
        except (OSError, UnicodeDecodeError):
            continue
        result.append((name, content))
    return result


def _excerpt(content: str, limit: int = 600) -> str:
    lines = [line.rstrip() for line in content.splitlines()]
    start = 0
    if lines and lines[0].strip() == "---":
        try:
            start = lines.index("---", 1) + 1
        except ValueError:
            start = 0
    collected: List[str] = []
    for line in lines[start:]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- ") or stripped.startswith("* "):
            stripped = stripped[2:].strip()
        collected.append(stripped)
        if len(collected) >= 3:
            break
    text = " / ".join(part for part in collected if part)
    if len(text) > limit:
        text = text[: limit - 3].rstrip() + "..."
    return text or "(empty)"


def _escape_cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def render_skills_section(skills: List[Tuple[str, str]], lang: str) -> str:
    zh = lang == "zh-CN"
    heading = "### 技能索引" if zh else "### Skills Index"
    header = "| 技能 | 用途 |" if zh else "| Skill | Purpose |"
    lines = [heading, "", header, "|---|---|"]
    for name, description in skills:
        purpose = _escape_cell(description) or "(no description)" if not zh else (_escape_cell(description) or "（无描述）")
        lines.append("| [`%s`](.agents/skills/%s/SKILL.md) | %s |" % (name, name, purpose))
    if not skills:
        lines.append("| %s | %s |" % (("（无）" if zh else "(none)"), ("暂无技能" if zh else "No skills installed")))
    return "\n".join(lines)


def render_memory_section(memories: List[Tuple[str, str]], lang: str) -> str:
    zh = lang == "zh-CN"
    labels = {
        "status.md": "状态" if zh else "Status",
        "conventions.md": "约定" if zh else "Conventions",
        "decisions.md": "决策" if zh else "Decisions",
        "pitfalls.md": "已知坑" if zh else "Pitfalls",
        "backlog.md": "待办" if zh else "Backlog",
    }
    heading = "### 记忆摘要" if zh else "### Memory Digest"
    lines = [heading, ""]
    for name, content in memories:
        label = labels.get(name, os.path.splitext(name)[0])
        excerpt = _excerpt(content).replace("\n", " ")
        lines.append("- **%s** ([%s](.agents/memorys/%s)): %s" % (label, name, name, excerpt))
    if not memories:
        lines.append("- %s" % ("（无本地记忆文件）" if zh else "(no local memory files)"))
    return "\n".join(lines)


def _marker_re(name: str) -> Tuple[re.Pattern, re.Pattern]:
    return (
        re.compile(r"<!--\s*BEGIN:%s\s*-->" % re.escape(name)),
        re.compile(r"<!--\s*END:%s\s*-->" % re.escape(name)),
    )


def _replace_marker(text: str, name: str, inner: str) -> Tuple[str, bool, bool]:
    """Return (new_text, replaced, valid_pair)."""
    begin_re, end_re = _marker_re(name)
    begins = list(begin_re.finditer(text))
    ends = list(end_re.finditer(text))
    if len(begins) != 1 or len(ends) != 1:
        return text, False, False
    begin, end = begins[0], ends[0]
    if end.start() < begin.end():
        return text, False, False
    replacement = begin.group(0) + "\n" + inner.strip("\n") + "\n" + end.group(0)
    new_text = text[: begin.start()] + replacement + text[end.end():]
    return new_text, new_text != text, True


def _lang_for(filename: str) -> str:
    return "zh-CN" if "zh-CN" in filename else "en"


def render_root_docs(
    repo: str,
    skills: List[Tuple[str, str]],
    memories: List[Tuple[str, str]],
    filenames: Iterable[str] = ROOT_DOCS,
) -> "OrderedDict[str, Tuple[str, bool]]":
    """Return mapping filename -> (expected_content, markers_valid).

    Only existing root docs containing at least one valid marker pair are returned.
    """
    planned: "OrderedDict[str, Tuple[str, bool]]" = OrderedDict()
    for filename in filenames:
        path = os.path.join(repo, filename)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError):
            continue
        lang = _lang_for(filename)
        expected = text
        touched = False
        valid_any = False
        expected, _, pair_ok = _replace_marker(
            expected, SKILL_MARKER, render_skills_section(skills, lang)
        )
        if pair_ok:
            valid_any = True
            touched = True
        expected, _, pair_ok = _replace_marker(
            expected, MEMORY_MARKER, render_memory_section(memories, lang)
        )
        if pair_ok:
            valid_any = True
            touched = True
        if touched:
            planned[filename] = (expected, valid_any)
    return planned
