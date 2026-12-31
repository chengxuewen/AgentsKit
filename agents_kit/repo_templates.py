"""Template-driven repository documents and marker data sources.

Optional ``targets.json.repo_templates`` maps a safe relative destination path to
an optional template file plus marker renderers (``lines``, ``skills``,
``decisions``). Rendering is deterministic and read-only; sync writes the
planned outputs through the normal guarded transaction and check reports drift.
"""

from __future__ import annotations

import os
import re
import textwrap
from collections import OrderedDict
from typing import Any, Dict, List

from .decision_archive import digest_values_for_paths
from .model import Finding
from .render_docs import skill_entries_from_source

MARKER_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_CJK = re.compile(r"[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uff00-\uffef]+")


class TemplateDocError(Exception):
    """Raised when a configured repository template cannot be rendered."""


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError) as exc:
        raise TemplateDocError("cannot read %s: %s" % (path, exc))


def _join(root: str, rel: str) -> str:
    return os.path.join(root, *rel.replace("\\", "/").split("/"))


def _clean_description(text: str) -> str:
    value = (text or "").strip()
    if value[:1] in ("'", '"'):
        quote = value[0]
        out = []
        i = 1
        while i < len(value):
            ch = value[i]
            if quote == '"' and ch == "\\" and i + 1 < len(value):
                out.append(value[i + 1])
                i += 2
                continue
            if ch == quote:
                if quote == "'" and value[i + 1:i + 2] == "'":
                    out.append("'")
                    i += 2
                    continue
                break
            out.append(ch)
            i += 1
        return "".join(out).strip()
    return value.split(" #", 1)[0].strip()


def _summary(text: str, limit: int, first_sentence: bool = True, strip_cjk: bool = True) -> str:
    value = _clean_description(text)
    if strip_cjk:
        value = _CJK.sub("", value)
    value = re.sub(r"\s{2,}", " ", value).strip()
    value = value.lstrip("-\u2014\u2013:\uff1a| ")
    if first_sentence and ". " in value:
        value = value.split(". ", 1)[0] + "."
    if value:
        value = value[0].upper() + value[1:]
    if len(value) > limit:
        value = value[: limit - 3].rstrip() + "..."
    return value


def _render_lines(target_root: str, spec: Dict[str, Any]) -> str:
    text = _read(_join(target_root, spec["file"]))
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    joined = spec.get("join", ", ").join(lines)
    width = spec.get("width")
    if width:
        return textwrap.fill(
            joined,
            width=int(width),
            break_long_words=False,
            break_on_hyphens=False,
        )
    return joined


def _render_skills(source_dir: str, spec: Dict[str, Any]) -> Dict[str, str]:
    limit = int(spec.get("limit", 110))
    links = bool(spec.get("links", False))
    first_sentence = bool(spec.get("first_sentence", True))
    strip_cjk = bool(spec.get("strip_cjk", True))
    entries = skill_entries_from_source(source_dir)
    rows: List[str] = []
    for name, description, _tier in entries:
        purpose = _summary(description, limit, first_sentence, strip_cjk)
        purpose = purpose.replace("|", "\\|")
        if links:
            rows.append("| [`%s`](.agents/skills/%s/SKILL.md) | %s |" % (name, name, purpose))
        else:
            rows.append("| `%s` | %s |" % (name, purpose))
    return {"rows": "\n".join(rows), "count": str(len(entries))}


def _render_decisions(target_root: str, spec: Dict[str, Any]) -> Dict[str, str]:
    active_rel = spec["active"]
    archive_rel = spec["archive"].rstrip("/")
    active = _join(target_root, active_rel)
    archive = _join(target_root, archive_rel)
    values = {k: str(v) for k, v in digest_values_for_paths(active, archive).items()}
    index_rel = archive_rel + "/INDEX.md"
    values["active_link"] = "[`%s`](%s)" % (active_rel, active_rel)
    values["index_link"] = "[`%s`](%s)" % (index_rel, index_rel)
    return values


def _apply_placeholders(template: str, values: Dict[str, str]) -> str:
    out = template
    for key, value in values.items():
        out = out.replace("{{%s}}" % key, value)
    return out


def _render_marker(
    marker_name: str,
    spec: Dict[str, Any],
    target_root: str,
    source_dir: str,
) -> str:
    kind = spec["kind"]
    if kind == "lines":
        return _render_lines(target_root, spec)
    if kind == "skills":
        values = _render_skills(source_dir, spec)
    elif kind == "decisions":
        values = _render_decisions(target_root, spec)
    else:
        raise TemplateDocError("unknown marker kind for %s: %s" % (marker_name, kind))
    template = spec.get("template")
    if not template:
        if "rows" in values:
            return values["rows"]
        raise TemplateDocError("marker %s kind %s requires a template" % (marker_name, kind))
    return _apply_placeholders(_read(_join(target_root, template)), values)


def _replace_marker(text: str, marker_name: str, inner: str, display: str) -> str:
    begin = "<!-- BEGIN:%s -->" % marker_name
    end = "<!-- END:%s -->" % marker_name
    if not MARKER_NAME_RE.match(marker_name):
        raise TemplateDocError("invalid marker name for %s: %s" % (display, marker_name))
    if text.count(begin) != 1 or text.count(end) != 1:
        raise TemplateDocError("marker %s missing/duplicate in %s" % (marker_name, display))
    start = text.index(begin)
    end_pos = text.index(end, start) + len(end)
    block = begin + "\n" + inner.rstrip("\n") + "\n" + end
    return text[:start] + block + text[end_pos:]


def render_repo_templates(
    target_root: str,
    source_dir: str,
    config: Dict[str, Any],
    base_texts: Any = None,
) -> "OrderedDict[str, str]":
    """Return destination path -> expected content for configured repo templates."""
    planned: "OrderedDict[str, str]" = OrderedDict()
    for dest, spec in sorted((config or {}).items()):
        template_path = spec.get("template")
        if template_path:
            content = _read(_join(target_root, template_path))
        elif base_texts and dest in base_texts:
            content = base_texts[dest]
        else:
            path = _join(target_root, dest)
            if not os.path.isfile(path):
                raise TemplateDocError("destination missing for marker-only template doc: %s" % dest)
            content = _read(path)
        for marker_name, marker_cfg in sorted((spec.get("markers") or {}).items()):
            inner = _render_marker(marker_name, marker_cfg, target_root, source_dir)
            content = _replace_marker(content, marker_name, inner, dest)
        planned[dest] = content
    return planned


def repo_template_findings(
    target_root: str,
    source_dir: str,
    config: Dict[str, Any],
) -> List[Finding]:
    if not config:
        return []
    findings: List[Finding] = []
    try:
        planned = render_repo_templates(target_root, source_dir, config)
    except TemplateDocError as exc:
        return [
            Finding(
                "TEMPLATE_DOC_INVALID",
                "error",
                ".agents/targets.json",
                str(exc),
            )
        ]
    for rel, expected in planned.items():
        path = _join(target_root, rel)
        if not os.path.isfile(path) or os.path.islink(path):
            findings.append(
                Finding(
                    "TEMPLATE_DOC_MISSING",
                    "error",
                    rel,
                    "template-generated document is missing; run agents-kit sync",
                )
            )
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                actual = handle.read()
        except (OSError, UnicodeDecodeError):
            findings.append(
                Finding("TEMPLATE_DOC_DRIFT", "error", rel, "cannot read template-generated document")
            )
            continue
        if actual != expected:
            findings.append(
                Finding(
                    "TEMPLATE_DOC_DRIFT",
                    "error",
                    rel,
                    "template-generated document differs from .agents template sources; run agents-kit sync",
                )
            )
    return findings
