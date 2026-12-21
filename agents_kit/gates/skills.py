"""Skills frontmatter/registry and role/team reference gate."""

from __future__ import annotations

import os
import re
from typing import Dict, List, Set

from ..frontmatter import as_list, parse_frontmatter, rel_path
from ..mcp import resolve_path_context
from ..model import Finding
from .base import Gate, GateContext

SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _read_text(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError):
        return ""


class SkillsGate(Gate):
    name = "skills"

    def validate(self, ctx: GateContext) -> List[Finding]:
        options = ctx.options or {}
        pathctx = resolve_path_context(
            ctx.repo,
            source=options.get("source"),
            target_root=options.get("target_root"),
            targets=options.get("targets"),
        )
        source_dir = pathctx["source_dir"]
        target_root = pathctx["target_root"]
        findings: List[Finding] = []
        skills_dir = os.path.join(source_dir, "skills")
        names: Dict[str, str] = {}
        if os.path.isdir(skills_dir):
            for entry in sorted(os.listdir(skills_dir)):
                skill_dir = os.path.join(skills_dir, entry)
                if not os.path.isdir(skill_dir):
                    continue
                skill_md = os.path.join(skill_dir, "SKILL.md")
                display = rel_path(skill_md, target_root)
                if not os.path.isfile(skill_md):
                    findings.append(Finding("SKILL_FILE_MISSING", "error", display, "skill directory has no SKILL.md"))
                    continue
                text = _read_text(skill_md)
                meta, body = parse_frontmatter(text)
                if meta is None:
                    findings.append(Finding("SKILL_FRONTMATTER_MISSING", "error", display, "SKILL.md must start with YAML frontmatter delimited by ---"))
                    continue
                name = str(meta.get("name", "")).strip()
                description = str(meta.get("description", "")).strip()
                if not name:
                    findings.append(Finding("SKILL_NAME_MISSING", "error", display, "SKILL.md frontmatter requires name"))
                else:
                    if name != entry:
                        findings.append(Finding("SKILL_NAME_MISMATCH", "error", display, "skill name %r must match directory %r" % (name, entry)))
                    if not SKILL_NAME_RE.match(name) or len(name) > 64:
                        findings.append(Finding("SKILL_NAME_INVALID", "error", display, "skill name must be lowercase letters/digits/hyphens <= 64 chars: %r" % name))
                    if name in names:
                        findings.append(Finding("SKILL_DUPLICATE", "error", display, "duplicate skill name %r (also %s)" % (name, names[name])))
                    else:
                        names[name] = display
                if not description:
                    findings.append(Finding("SKILL_DESCRIPTION_MISSING", "error", display, "SKILL.md frontmatter requires description"))
                elif len(description) > 1024:
                    findings.append(Finding("SKILL_DESCRIPTION_TOO_LONG", "error", display, "skill description exceeds 1024 chars"))
                if not body.strip():
                    findings.append(Finding("SKILL_BODY_EMPTY", "error", display, "SKILL.md body is empty"))
        # Validate role and team skill references when those directories exist.
        for kind, folder, label in (("agent", "agents", "AGENT"), ("team", "teams", "TEAM")):
            directory = os.path.join(source_dir, folder)
            if not os.path.isdir(directory):
                continue
            for filename in sorted(os.listdir(directory)):
                if not filename.endswith(".md") or filename == "README.md":
                    continue
                path = os.path.join(directory, filename)
                display = rel_path(path, target_root)
                meta, _ = parse_frontmatter(_read_text(path))
                if meta is None:
                    findings.append(Finding(label + "_FRONTMATTER_MISSING", "error", display, "%s source must have YAML frontmatter" % kind))
                    continue
                for ref in as_list(meta.get("skills")):
                    if ref not in names:
                        findings.append(
                            Finding(
                                label + "_SKILL_REF_MISSING",
                                "error",
                                display,
                                "%s references unknown skill %r" % (kind, ref),
                            )
                        )
        return findings
