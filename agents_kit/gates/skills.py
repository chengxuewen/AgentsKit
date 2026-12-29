"""Skills frontmatter/registry and role/team reference gate."""

from __future__ import annotations

import os
import re
from typing import Dict, List, Set, Tuple
from urllib.parse import unquote

from ..frontmatter import as_list, parse_frontmatter, rel_path, strict_frontmatter_errors
from ..layout import resolve_path_context
from ..model import Finding
from .base import Gate, GateContext

SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SKILL_TIERS = ("workflow", "specialist")
FENCE_RE = re.compile(r"```.*?```", re.S)
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
AT_REF_RE = re.compile(
    r"@((?:\./)?[A-Za-z0-9_][A-Za-z0-9_./-]*\.(?:md|py|sh|json|toml|yaml|yml|cjs|mjs|js|ts|txt))"
)
SLASH_SKILL_RE = re.compile(r"`/([a-z][a-z0-9]*(?:-[a-z0-9]+)+)`")
BACKTICK_PATH_RE = re.compile(r"`((?:\./|references/|scripts/|assets/|templates/)[^`\s]+)`")


def _read_text(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError):
        return ""


def _link_target(raw: str) -> str:
    value = raw.strip()
    if value.startswith("<") and ">" in value:
        value = value[1:value.index(">")]
    else:
        parts = value.split()
        value = parts[0] if parts else ""
    return unquote(value.split("#", 1)[0].strip())


def _skill_lint_findings(
    ctx: GateContext,
    skills_dir: str,
    target_root: str,
    names: Dict[str, str],
    records: List[Tuple[str, str, str, str]],
) -> List[Finding]:
    findings: List[Finding] = []
    lint = getattr(ctx.config, "skill_lint", None)
    profile = getattr(lint, "profile", "off")
    if profile != "strict" or lint is None:
        return findings
    allow_commands = set(lint.allow_commands)
    allow_paths = set(lint.allow_paths)
    for name, skill_dir, display, text in records:
        for error in strict_frontmatter_errors(text):
            findings.append(Finding("SKILL_FRONTMATTER_INVALID", "error", display, error))
        prose = FENCE_RE.sub("", text)
        for ref in AT_REF_RE.findall(prose):
            candidate = ref[2:] if ref.startswith("./") else ref
            if (
                not os.path.exists(os.path.join(skill_dir, candidate))
                and ref not in allow_paths
                and candidate not in allow_paths
            ):
                findings.append(
                    Finding(
                        "SKILL_REFERENCE_MISSING",
                        "error",
                        display,
                        "dangling @reference `@%s`" % ref,
                    )
                )
        for command in SLASH_SKILL_RE.findall(prose):
            if command not in names and command not in allow_commands:
                findings.append(
                    Finding(
                        "SKILL_COMMAND_REF_MISSING",
                        "error",
                        display,
                        "references absent skill command `/%s`" % command,
                    )
                )
        for match in LINK_RE.finditer(prose):
            target = _link_target(match.group(1))
            if (
                not target
                or target.startswith(("http://", "https://", "mailto:", "#", "/"))
                or any(ch in target for ch in "<>*{}|$")
                or "..." in target
            ):
                continue
            normalized = target[2:] if target.startswith("./") else target
            if target in allow_paths or normalized in allow_paths:
                continue
            if not os.path.exists(os.path.join(skill_dir, normalized)):
                findings.append(
                    Finding(
                        "SKILL_LINK_BROKEN",
                        "error",
                        display,
                        "broken relative link `%s`" % target,
                    )
                )
        for token in BACKTICK_PATH_RE.findall(prose):
            if any(ch in token for ch in "<>*{}|$") or "..." in token:
                continue
            normalized = token[2:] if token.startswith("./") else token
            if token in allow_paths or normalized in allow_paths:
                continue
            if not os.path.exists(os.path.join(skill_dir, normalized)):
                findings.append(
                    Finding(
                        "SKILL_PATH_MISSING",
                        "error",
                        display,
                        "missing relative path `%s`" % token,
                    )
                )

    if lint.triggers_file:
        triggers_path = os.path.join(skills_dir, *lint.triggers_file.split("/"))
        triggers_display = rel_path(triggers_path, target_root)
        if not os.path.isfile(triggers_path) or os.path.islink(triggers_path):
            findings.append(
                Finding(
                    "SKILL_TRIGGERS_FILE_MISSING",
                    "error",
                    triggers_display,
                    "configured skill trigger matrix file is missing",
                )
            )
        else:
            triggers_text = _read_text(triggers_path)
            owners: List[str] = []
            for line in triggers_text.splitlines():
                if not line.startswith("|"):
                    continue
                cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
                if len(cells) < 3:
                    continue
                match = re.search(r"`([a-z0-9-]+)`", cells[2])
                if match:
                    owners.append(match.group(1))
            severity = lint.triggers_severity
            seen_owners: Set[str] = set()
            for owner in owners:
                if owner not in names:
                    findings.append(
                        Finding(
                            "SKILL_TRIGGER_OWNER_UNKNOWN",
                            severity,
                            triggers_display,
                            "trigger matrix names absent skill `%s`" % owner,
                        )
                    )
                if owner in seen_owners:
                    findings.append(
                        Finding(
                            "SKILL_TRIGGER_DUPLICATE_OWNER",
                            severity,
                            triggers_display,
                            "skill `%s` owns more than one trigger row" % owner,
                        )
                    )
                seen_owners.add(owner)
            for skill_name in sorted(names):
                if skill_name not in seen_owners:
                    findings.append(
                        Finding(
                            "SKILL_TRIGGER_UNROUTED",
                            severity,
                            triggers_display,
                            "skill `%s` has no trigger matrix row" % skill_name,
                        )
                    )
            for command in SLASH_SKILL_RE.findall(triggers_text):
                if command not in names and command not in allow_commands:
                    findings.append(
                        Finding(
                            "SKILL_COMMAND_REF_MISSING",
                            "error",
                            triggers_display,
                            "trigger matrix references absent skill command `/%s`" % command,
                        )
                    )
    return findings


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
        source_dir = pathctx.source_dir
        target_root = pathctx.target_root
        findings: List[Finding] = []
        skills_dir = os.path.join(source_dir, "skills")
        names: Dict[str, str] = {}
        skill_tiers: Dict[str, str] = {}
        skill_requires: Dict[str, List[str]] = {}
        skill_records: List[Tuple[str, str, str, str]] = []
        extra_skills = set(str(x) for x in (options.get("extra_skills") or []))
        if os.path.isdir(skills_dir):
            try:
                skill_entries = sorted(os.listdir(skills_dir))
            except OSError:
                findings.append(
                    Finding(
                        "SKILLS_DIR_UNREADABLE",
                        "error",
                        rel_path(skills_dir, target_root),
                        "cannot list skills directory",
                    )
                )
                skill_entries = []
            for entry in skill_entries:
                skill_dir = os.path.join(skills_dir, entry)
                if os.path.islink(skill_dir):
                    findings.append(
                        Finding(
                            "SKILL_DIR_SYMLINK",
                            "error",
                            rel_path(skill_dir, target_root),
                            "skill directory must not be a symlink",
                        )
                    )
                    continue
                if not os.path.isdir(skill_dir):
                    continue
                skill_md = os.path.join(skill_dir, "SKILL.md")
                display = rel_path(skill_md, target_root)
                if os.path.islink(skill_md):
                    findings.append(Finding("SKILL_FILE_SYMLINK", "error", display, "SKILL.md must not be a symlink"))
                    continue
                if not os.path.isfile(skill_md):
                    findings.append(Finding("SKILL_FILE_MISSING", "error", display, "skill directory has no SKILL.md"))
                    continue
                text = _read_text(skill_md)
                meta, body = parse_frontmatter(text)
                if meta is None:
                    findings.append(Finding("SKILL_FRONTMATTER_MISSING", "error", display, "SKILL.md must start with YAML frontmatter delimited by ---"))
                    continue
                skill_records.append((entry, skill_dir, display, text))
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
                elif len(body.splitlines()) > 500:
                    findings.append(
                        Finding("SKILL_BODY_TOO_LONG", "warning", display, "SKILL.md body exceeds 500 lines; consider references/")
                    )
                tier_raw = meta.get("tier", "specialist")
                tier = str(tier_raw).strip() if isinstance(tier_raw, str) else ""
                if tier not in SKILL_TIERS:
                    findings.append(
                        Finding("SKILL_TIER_INVALID", "error", display, "tier must be workflow or specialist: %r" % tier_raw)
                    )
                    tier = "specialist"
                elif name:
                    skill_tiers[name] = tier
                requires_raw = meta.get("requires")
                if requires_raw is not None:
                    if not isinstance(requires_raw, list) or not all(
                        isinstance(item, str) and item.strip() for item in requires_raw
                    ):
                        findings.append(
                            Finding("SKILL_REQUIRES_INVALID", "error", display, "requires must be a list of skill names")
                        )
                    else:
                        requires = [item.strip() for item in requires_raw]
                        if len(requires) != len(set(requires)):
                            findings.append(
                                Finding("SKILL_REQUIRES_INVALID", "error", display, "requires contains duplicate skill names")
                            )
                        if tier != "workflow":
                            findings.append(
                                Finding("SKILL_REQUIRES_ON_NON_WORKFLOW", "error", display, "only workflow skills may declare requires")
                            )
                        elif not requires:
                            findings.append(
                                Finding("SKILL_REQUIRES_EMPTY", "error", display, "workflow skills must declare at least one required specialist skill")
                            )
                        if name:
                            skill_requires[name] = requires
                elif tier == "workflow":
                    findings.append(
                        Finding("SKILL_REQUIRES_MISSING", "error", display, "workflow skills must declare requires")
                    )
                if "compatibility" in meta and meta.get("compatibility") is not None:
                    compat = meta.get("compatibility")
                    if not isinstance(compat, str) or not compat.strip() or len(compat) > 500:
                        findings.append(
                            Finding("SKILL_COMPATIBILITY_INVALID", "error", display, "compatibility must be a non-empty string <= 500 chars")
                        )
                if "license" in meta and meta.get("license") is not None:
                    lic = meta.get("license")
                    if not isinstance(lic, str) or not lic.strip():
                        findings.append(Finding("SKILL_LICENSE_INVALID", "error", display, "license must be a non-empty string"))
                if "metadata" in meta and meta.get("metadata") is not None:
                    metadata = meta.get("metadata")
                    if not isinstance(metadata, dict) or not all(
                        isinstance(k, str) and isinstance(v, str) for k, v in metadata.items()
                    ):
                        findings.append(Finding("SKILL_METADATA_INVALID", "error", display, "metadata must map string keys to string values"))
                if "allowed-tools" in meta and meta.get("allowed-tools") is not None:
                    allowed_raw = meta.get("allowed-tools")
                    if isinstance(allowed_raw, list):
                        allowed_items = [str(x) for x in allowed_raw]
                    elif isinstance(allowed_raw, str):
                        allowed_items = allowed_raw.split()
                    else:
                        allowed_items = []
                        findings.append(
                            Finding("SKILL_ALLOWED_TOOLS_INVALID", "error", display, "allowed-tools must be a space-separated string")
                        )
                    risky = sorted(
                        set(tool.lower() for tool in allowed_items if tool.lower() in ("shell", "bash", "exec", "execute", "write", "edit"))
                    )
                    if risky:
                        findings.append(
                            Finding(
                                "SKILL_ALLOWED_TOOLS_RISKY",
                                "warning",
                                display,
                                "allowed-tools pre-approves write/exec tools: %s" % ", ".join(risky),
                            )
                        )
        for owner, requires in sorted(skill_requires.items()):
            owner_display = names.get(owner, owner)
            for req in requires:
                if req == owner:
                    findings.append(Finding("SKILL_REQUIRES_SELF", "error", owner_display, "skill %r requires itself" % owner))
                elif req not in names and req not in extra_skills:
                    findings.append(
                        Finding("SKILL_REQUIRES_UNKNOWN", "error", owner_display, "skill %r requires unknown skill %r" % (owner, req))
                    )
                elif req in names and skill_tiers.get(req, "specialist") == "workflow":
                    findings.append(
                        Finding(
                            "SKILL_WORKFLOW_DEPTH",
                            "error",
                            owner_display,
                            "workflow %r must require specialist skills only (found workflow %r)" % (owner, req),
                        )
                    )
        # Validate role and team skill references when those directories exist.
        for kind, folder, label in (("agent", "agents", "AGENT"), ("team", "teams", "TEAM")):
            directory = os.path.join(source_dir, folder)
            if not os.path.isdir(directory):
                continue
            try:
                directory_entries = sorted(os.listdir(directory))
            except OSError:
                findings.append(
                    Finding(
                        label + "_DIR_UNREADABLE",
                        "error",
                        rel_path(directory, target_root),
                        "cannot list %s directory" % folder,
                    )
                )
                continue
            for filename in directory_entries:
                if not filename.endswith(".md") or filename == "README.md":
                    continue
                path = os.path.join(directory, filename)
                display = rel_path(path, target_root)
                if os.path.islink(path):
                    findings.append(
                        Finding(
                            label + "_FILE_SYMLINK",
                            "error",
                            display,
                            "%s source must not be a symlink" % kind,
                        )
                    )
                    continue
                meta, _ = parse_frontmatter(_read_text(path))
                if meta is None:
                    findings.append(Finding(label + "_FRONTMATTER_MISSING", "error", display, "%s source must have YAML frontmatter" % kind))
                    continue
                for ref in as_list(meta.get("skills")):
                    if ref not in names and ref not in extra_skills:
                        findings.append(
                            Finding(
                                label + "_SKILL_REF_MISSING",
                                "error",
                                display,
                                "%s references unknown skill %r" % (kind, ref),
                            )
                        )
        findings.extend(
            _skill_lint_findings(ctx, skills_dir, target_root, names, skill_records)
        )
        return findings
