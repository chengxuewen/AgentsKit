"""Repository inventory, skill/role parsing and overlap/risk scanning."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set

from agents_kit.frontmatter import as_list, parse_frontmatter

from .common import (
    collect_files,
    detect_license,
    git_info,
    overlap_for_skill,
    read_text,
    rel_posix,
)
from .constants import (
    MANIFEST_PATHS,
    MAX_FILES,
    MAX_FINDINGS,
    MAX_SCAN_BYTES,
    MAX_TEXT_SCAN,
    PLUGIN_SIGNAL_PREFIXES,
    RISK_PATTERNS,
    SCRIPT_EXTS,
    SKIP_DIRS,
    SKIP_FILENAMES,
    TEXT_EXTS,
)


def _directory_roots(rel_files: Iterable[str], segment_names: Sequence[str], exclude_docs: bool = False) -> List[str]:
    roots = set()
    for rel in rel_files:
        parts = rel.split("/")
        if exclude_docs and "docs" in parts[:-1]:
            continue
        for index, part in enumerate(parts[:-1]):
            if part in segment_names:
                roots.add("/".join(parts[:index + 1]))
    return sorted(roots)


def _skill_extra_files(full_path: str) -> int:
    parent = os.path.dirname(full_path)
    count = 0
    for dirpath, dirnames, filenames in os.walk(parent, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not os.path.islink(os.path.join(dirpath, d)))
        for name in filenames:
            full = os.path.join(dirpath, name)
            if os.path.islink(full):
                continue
            if os.path.abspath(full) == os.path.abspath(full_path):
                continue
            count += 1
    return count


def _parse_skill(full: str, root: str, catalog: Dict[str, Any]) -> Dict[str, Any]:
    text, truncated = read_text(full)
    meta, body = parse_frontmatter(text)
    meta = meta if isinstance(meta, dict) else {}
    parent = os.path.dirname(full)
    name = str(meta.get("name") or os.path.basename(parent))
    description = str(meta.get("description") or "").strip()
    disabled = meta.get("disable-model-invocation") is True
    invocation = "user-invoked" if disabled else "model-invoked"
    overlap = overlap_for_skill(name, description, catalog)
    return {
        "name": name,
        "path": rel_posix(full, root),
        "description_length": len(description),
        "body_lines": len(body.splitlines()),
        "body_chars": len(body),
        "invocation": invocation,
        "license": str(meta.get("license") or ""),
        "extra_files": _skill_extra_files(full),
        "overlap": overlap,
        "truncated": truncated,
    }


def _parse_role_markdown(full: str, root: str) -> Optional[Dict[str, Any]]:
    text, _ = read_text(full)
    meta, body = parse_frontmatter(text)
    if not isinstance(meta, dict):
        return None
    if not any(key in meta for key in ("name", "description", "mode", "read_only", "tools", "skills")):
        return None
    return {
        "name": str(meta.get("name") or os.path.splitext(os.path.basename(full))[0]),
        "path": rel_posix(full, root),
        "description_length": len(str(meta.get("description") or "")),
        "read_only": bool(meta.get("read_only")),
        "skills": [str(item) for item in as_list(meta.get("skills"))],
        "body_lines": len(body.splitlines()),
    }


def _detect_manifest_signals(root: str, rel_files: Set[str]) -> List[str]:
    signals = []
    for prefix, label in PLUGIN_SIGNAL_PREFIXES:
        if prefix in ("hooks", ".agents", ".opencode"):
            if any(rel == prefix or rel.startswith(prefix + "/") for rel in rel_files):
                signals.append(label)
        else:
            if os.path.exists(os.path.join(root, prefix)):
                signals.append(label)
    return sorted(set(signals))


def scan_repository(root: str, catalog: Dict[str, Any]) -> Dict[str, Any]:
    files, file_list_truncated = collect_files(root)
    rel_files = [rel_posix(full, root) for full in files]
    rel_set = set(rel_files)

    # SKILL.md inventory.
    skill_files = [full for full in files if os.path.basename(full) == "SKILL.md"]
    skills = [_parse_skill(full, root, catalog) for full in sorted(skill_files)]

    agents = []
    agent_code_files = []
    teams = []
    command_files = []
    rule_files = []
    markdown_files = []
    script_files = []
    docs_markdown = []
    for full, rel in zip(files, rel_files):
        parts = rel.split("/")
        parents = parts[:-1]
        in_docs = "docs" in parents
        base = os.path.basename(rel)
        ext = os.path.splitext(base)[1].lower()
        if ext in (".md", ".mdx"):
            markdown_files.append(full)
            if in_docs:
                docs_markdown.append(rel)
        if "agents" in parents and ext == ".md" and not in_docs and base not in ("AGENTS.md", "README.md", "CLAUDE.md"):
            role = _parse_role_markdown(full, root)
            if role is not None:
                agents.append(role)
        if (
            "agents" in parents
            and not in_docs
            and ext in (".ts", ".js", ".py")
            and ".test." not in base
            and base not in ("index.ts", "index.js", "AGENTS.md")
        ):
            agent_code_files.append(rel)
        if "teams" in parents and ext == ".md" and not in_docs and base != "README.md":
            meta, _ = parse_frontmatter(read_text(full)[0])
            if isinstance(meta, dict) and any(key in meta for key in ("lead", "members", "name", "description")):
                teams.append({
                    "name": str(meta.get("name") or os.path.splitext(base)[0]),
                    "path": rel,
                    "lead": str(meta.get("lead") or ""),
                    "members": [str(item) for item in as_list(meta.get("members"))],
                })
        if ("command" in parents or "commands" in parents) and not in_docs and ext in (".md", ".ts", ".js", ".py", ".sh"):
            command_files.append(rel)
        if "rules" in parents and not in_docs and ext == ".md" and base not in ("README.md", "AGENTS.md"):
            rule_files.append(rel)
        try:
            mode = os.stat(full).st_mode
        except OSError:
            mode = 0
        executable = bool(mode & 0o111)
        in_script_dir = any(part in ("scripts", "hooks", "bin") for part in parents)
        if ext in SCRIPT_EXTS and (in_script_dir or ext in (".sh", ".bash", ".zsh", ".cmd", ".bat", ".ps1") or executable):
            script_files.append({"path": rel, "executable": executable, "extension": ext})
        elif (in_script_dir and ext in (".js", ".mjs", ".cjs", ".ts")) or base in ("index.js", "index.mjs", "index.ts", "index.cjs"):
            script_files.append({"path": rel, "executable": executable, "extension": ext})

    skill_roots = _directory_roots(rel_files, ("skills",), exclude_docs=True)
    agent_roots = _directory_roots(rel_files, ("agents",), exclude_docs=True)
    team_roots = _directory_roots(rel_files, ("teams",), exclude_docs=True)
    rule_roots = _directory_roots(rel_files, ("rules",), exclude_docs=True)

    # Manifests and plugin ecosystem signals.
    manifests = [rel for rel in MANIFEST_PATHS if rel in rel_set]
    package_meta = {}  # type: Dict[str, Any]
    if "package.json" in rel_set:
        try:
            parsed = json.loads(read_text(os.path.join(root, "package.json"))[0] or "{}")
            if isinstance(parsed, dict):
                package_meta = {
                    "name": parsed.get("name", ""),
                    "version": parsed.get("version", ""),
                    "license": parsed.get("license", ""),
                    "dependency_count": len(parsed.get("dependencies") or {}),
                    "dev_dependency_count": len(parsed.get("devDependencies") or {}),
                    "script_names": sorted((parsed.get("scripts") or {}).keys()),
                    "has_skills_field": bool(parsed.get("pi") or parsed.get("skills")),
                }
        except ValueError:
            pass
    signals = _detect_manifest_signals(root, rel_set)
    hooks_files = [rel for rel in rel_files if rel.startswith("hooks/")]
    readme_path = ""
    for candidate in ("README.md", "readme.md", "Readme.md"):
        if candidate in rel_set:
            readme_path = candidate
            break

    # Risk scan over prioritized text files (no code execution).
    scan_candidates = []  # type: List[str]
    seen = set()
    priority = []
    priority.extend(os.path.join(root, rel) for rel in manifests)
    priority.extend(sorted(skill_files))
    priority.extend(os.path.join(root, rel) for rel in command_files[:100])
    priority.extend(os.path.join(root, rel) for rel in rule_files[:200])
    priority.extend(os.path.join(root, entry["path"]) for entry in script_files[:300])
    priority.extend(os.path.join(root, rel) for rel in hooks_files[:100])
    priority.extend(sorted(markdown_files[:1000]))
    for full in priority + files:
        if full in seen:
            continue
        seen.add(full)
        base = os.path.basename(full)
        if base in SKIP_FILENAMES or base.endswith(".min.js") or base.endswith(".map"):
            continue
        ext = os.path.splitext(base)[1].lower()
        if ext not in TEXT_EXTS:
            continue
        scan_candidates.append(full)
        if len(scan_candidates) >= MAX_TEXT_SCAN:
            break
    findings = []  # type: List[Dict[str, Any]]
    findings_truncated = False
    finding_counts = {"high": 0, "review": 0, "info": 0}
    for full in scan_candidates:
        text, _ = read_text(full, MAX_SCAN_BYTES)
        if not text:
            continue
        rel = rel_posix(full, root)
        lower_rel = rel.lower()
        base_lower = os.path.basename(lower_rel)
        if base_lower.startswith("readme") or lower_rel.startswith("docs/") or "/docs/" in lower_rel:
            risk_scope = "doc"
        elif base_lower == "skill.md" or "/skills/" in lower_rel or lower_rel.startswith("skills/") or "agents/" in lower_rel or "commands/" in lower_rel or "rules/" in lower_rel:
            risk_scope = "skill-prompt"
        elif os.path.splitext(base_lower)[1] in SCRIPT_EXTS or "/scripts/" in lower_rel or lower_rel.startswith("scripts/") or lower_rel.startswith("hooks/") or base_lower in ("index.js", "index.mjs", "index.cjs", "index.ts"):
            risk_scope = "script"
        else:
            risk_scope = "other"
        for pattern_id, severity, regex, message in RISK_PATTERNS:
            effective_severity = severity
            if risk_scope == "doc" and severity == "high":
                effective_severity = "review"
            for match in regex.finditer(text):
                finding_counts[effective_severity] = finding_counts.get(effective_severity, 0) + 1
                if len(findings) < MAX_FINDINGS:
                    line_no = text.count("\n", 0, match.start()) + 1
                    findings.append({
                        "id": pattern_id,
                        "severity": effective_severity,
                        "path": rel,
                        "line": line_no,
                        "scope": risk_scope,
                        "message": message,
                    })
                else:
                    findings_truncated = True

    # Asset counts and samples.
    skills_by_class = {"duplicate": 0, "alias": 0, "near-overlap": 0, "new-candidate": 0}
    skill_quality = {
        "missing_description": 0,
        "description_over_1024": 0,
        "body_over_300_lines": 0,
        "user_invoked": 0,
        "model_invoked": 0,
        "with_extra_files": 0,
    }
    for skill in skills:
        cls = skill["overlap"]["classification"]
        skills_by_class[cls] = skills_by_class.get(cls, 0) + 1
        if skill["description_length"] == 0:
            skill_quality["missing_description"] += 1
        if skill["description_length"] > 1024:
            skill_quality["description_over_1024"] += 1
        if skill["body_lines"] > 300:
            skill_quality["body_over_300_lines"] += 1
        if skill["invocation"] == "user-invoked":
            skill_quality["user_invoked"] += 1
        else:
            skill_quality["model_invoked"] += 1
        if skill["extra_files"]:
            skill_quality["with_extra_files"] += 1
    recommendations = []  # type: List[str]
    if file_list_truncated:
        recommendations.append("files-truncated: file inventory hit the %d-file cap; narrow the source" % MAX_FILES)
    if len(scan_candidates) >= MAX_TEXT_SCAN:
        recommendations.append("risk-scan-truncated: risk scan capped at %d text files" % MAX_TEXT_SCAN)
    license_info = detect_license(root)
    if license_info.get("requires_review"):
        recommendations.append("license-review: %s (manual license compatibility check required)" % license_info["detected"])
    if finding_counts.get("high", 0):
        recommendations.append("security-review: %d high-severity pattern finding(s)" % finding_counts["high"])
    if finding_counts.get("review", 0):
        recommendations.append("inspect-review-findings: %d review-level pattern finding(s)" % finding_counts["review"])
    new_skills = [s["name"] for s in skills if s["overlap"]["classification"] == "new-candidate"]
    near_skills = [s["name"] for s in skills if s["overlap"]["classification"] == "near-overlap"]
    alias_skills = [s["name"] for s in skills if s["overlap"]["classification"] == "alias"]
    duplicate_skills = [s["name"] for s in skills if s["overlap"]["classification"] == "duplicate"]
    if new_skills:
        recommendations.append("evaluate-new-skills: %d (e.g. %s)" % (len(new_skills), ", ".join(new_skills[:6])))
    if near_skills:
        recommendations.append("merge-into-existing: %d (e.g. %s)" % (len(near_skills), ", ".join(near_skills[:6])))
    if alias_skills or duplicate_skills:
        recommendations.append("compare-existing: %d alias / %d exact overlap(s)" % (len(alias_skills), len(duplicate_skills)))
    if script_files:
        recommendations.append("inspect-scripts: %d script-like file(s) before adopting anything" % len(script_files))
    if any(signal in signals for signal in ("claude-plugin", "codex-plugin", "opencode-plugin", "opencode")):
        recommendations.append("review-plugin-signals: %s" % ", ".join(signals[:6]))
    if not skills and not agents and not teams and not rule_files:
        recommendations.append("no-skill-assets: no SKILL.md/agents/teams/rules detected (may be a runtime/plugin repo)")

    return {
        "ok": True,
        "path": root,
        "revision": git_info(root),
        "license": license_info,
        "signals": {
            "plugin_signals": signals,
            "manifests": manifests,
            "skill_roots": skill_roots,
            "agent_roots": agent_roots,
            "team_roots": team_roots,
            "rule_roots": rule_roots,
            "readme": readme_path,
            "hooks_files": hooks_files[:50],
            "package": package_meta,
        },
        "counts": {
            "skills": len(skills),
            "skill_classes": skills_by_class,
            "skill_quality": skill_quality,
            "agents": len(agents),
            "agent_code_files": len(agent_code_files),
            "teams": len(teams),
            "rules": len(rule_files),
            "commands": len(command_files),
            "docs_markdown": len(docs_markdown),
            "markdown_files": len(markdown_files),
            "scripts": len(script_files),
            "executable_scripts": len([item for item in script_files if item["executable"]]),
            "manifests": len(manifests),
            "files": len(files),
            "risk_findings": len(findings),
            "risk_counts": finding_counts,
        },
        "skills": skills,
        "agents": agents,
        "agent_code_files": agent_code_files[:100],
        "teams": teams,
        "rules": {"files": rule_files[:100], "roots": rule_roots},
        "commands": {"count": len(command_files), "samples": command_files[:50]},
        "scripts": {"count": len(script_files), "samples": script_files[:100]},
        "markdown_docs": {"count": len(docs_markdown), "samples": docs_markdown[:30]},
        "findings": findings,
        "findings_truncated": findings_truncated,
        "scan_truncated": {"files": file_list_truncated, "risk_scan": len(scan_candidates) >= MAX_TEXT_SCAN},
        "recommendations": recommendations,
    }
