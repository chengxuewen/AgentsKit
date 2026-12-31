"""Optional inventory and quota lint gates for hand-maintained governance docs."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List

from .gitutil import run_git
from .model import Finding

_FENCE_RE = re.compile(r"```[^\n]*\n(.*?)```", re.S)


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="ignore") as handle:
            return handle.read()
    except OSError:
        return ""


def _join(root: str, rel: str) -> str:
    return os.path.join(root, *rel.replace("\\", "/").split("/"))


def _word(text: str, token: str) -> bool:
    return bool(re.search(r"(?<![\w.-])%s(?![\w-])" % re.escape(token), text))


def _fenced_tree(text: str) -> str:
    return "\n".join(_FENCE_RE.findall(text))


def _inventory_findings(target_root: str, git_repo: str, spec: Dict[str, Any]) -> List[Finding]:
    findings: List[Finding] = []
    structure = spec.get("structure") or {}
    directories = spec.get("directories") or []
    if not structure and not directories:
        return findings
    tracked: List[str] = []
    if structure:
        try:
            proc = run_git(git_repo, ["ls-files", "-z"])
        except (OSError, Exception) as exc:
            return [
                Finding(
                    "INVENTORY_UNAVAILABLE",
                    "error",
                    ".agents/targets.json",
                    "inventory_lint requires a readable local git worktree: %s" % exc,
                )
            ]
        if proc.returncode != 0:
            return [
                Finding(
                    "INVENTORY_UNAVAILABLE",
                    "error",
                    ".agents/targets.json",
                    "inventory_lint requires a readable local git worktree (git ls-files failed)",
                )
            ]
        tracked = [item for item in proc.stdout.split("\0") if item]
        rel = structure["file"]
        path = _join(target_root, rel)
        if not os.path.isfile(path):
            findings.append(
                Finding("INVENTORY_STRUCTURE_MISSING", "error", rel, "structure document is missing")
            )
        else:
            text = _read(path)
            section = structure["section"]
            match = re.search(
                r"^##\s+%s\s*$(.*?)(?=^## |\Z)" % re.escape(section),
                text,
                re.M | re.S,
            )
            if not match:
                findings.append(
                    Finding(
                        "INVENTORY_STRUCTURE_MISSING",
                        "error",
                        rel,
                        "%s lacks a %s section" % (rel, section),
                    )
                )
            else:
                tree = _fenced_tree(match.group(1))
                tops = sorted({item.split("/", 1)[0] for item in tracked if item})
                for top in tops:
                    if not _word(tree, top):
                        findings.append(
                            Finding(
                                "INVENTORY_STRUCTURE_OMITS",
                                "error",
                                rel,
                                "%s STRUCTURE tree omits tracked top-level entry: %s" % (rel, top),
                            )
                        )
    for directory in directories:
        readme_rel = directory["readme"]
        root_rel = directory["root"]
        readme = _join(target_root, readme_rel)
        if not os.path.isfile(readme):
            findings.append(
                Finding(
                    "INVENTORY_README_MISSING",
                    "error",
                    readme_rel,
                    "inventory README is missing",
                )
            )
            continue
        text = _read(readme)
        rules_root = _join(target_root, root_rel)
        actual: List[str] = []
        for sub in directory.get("flat_sections") or []:
            base = os.path.join(rules_root, sub)
            if os.path.isdir(base):
                actual.extend(sorted(
                    name for name in os.listdir(base)
                    if name.endswith(".md") and os.path.isfile(os.path.join(base, name))
                ))
        for name in actual:
            if not _word(text, name):
                findings.append(
                    Finding(
                        "INVENTORY_OMITS_FILE",
                        "error",
                        readme_rel,
                        "%s omits rule file: %s" % (readme_rel, name),
                    )
                )
        flat_sections = set(directory.get("flat_sections") or [])
        if os.path.isdir(rules_root):
            for name in sorted(os.listdir(rules_root)):
                path = os.path.join(rules_root, name)
                if not os.path.isdir(path) or name in flat_sections:
                    continue
                if not re.search(r"(?<![\w.-])%s/?(?![\w-])" % re.escape(name), text):
                    findings.append(
                        Finding(
                            "INVENTORY_OMITS_DIR",
                            "error",
                            readme_rel,
                            "%s omits directory: %s/" % (readme_rel, name),
                        )
                    )
        tree = _fenced_tree(text)
        listed = set(re.findall(r"\b([a-z0-9][a-z0-9_-]*\.md)\b", tree))
        known = set(actual)
        placeholders = set(directory.get("placeholders") or [])
        for name in sorted(listed):
            if name not in known and name not in placeholders:
                findings.append(
                    Finding(
                        "INVENTORY_ABSENT_FILE",
                        "error",
                        readme_rel,
                        "%s lists absent rule file: %s" % (readme_rel, name),
                    )
                )
    return findings


def _parse_caps(path: str, section: str) -> Dict[str, int]:
    if not os.path.isfile(path):
        return {}
    text = _read(path)
    match = re.search(
        r"^##\s+%s.*?(?=\n## |\Z)" % re.escape(section), text, re.M | re.S
    )
    caps: Dict[str, int] = {}
    if not match:
        return caps
    for line in match.group(0).splitlines():
        m = re.match(r"^\|\s*([^|]+?)\s*\|\s*(\d+)\s*\|", line)
        if m:
            caps[m.group(1).strip().lower()] = int(m.group(2))
    return caps


def _quota_findings(target_root: str, spec: Dict[str, Any]) -> List[Finding]:
    findings: List[Finding] = []
    caps_file = spec["caps_file"]
    caps = _parse_caps(_join(target_root, caps_file), spec["caps_section"])
    if not caps:
        return [
            Finding(
                "QUOTA_CONFIG_MISSING",
                "error",
                caps_file,
                "quota table missing/unparseable in %s" % caps_file,
            )
        ]
    roles_dir = _join(target_root, spec["roles_dir"])
    roles = 0
    if os.path.isdir(roles_dir):
        roles = len([
            name for name in os.listdir(roles_dir)
            if name.endswith(".md") and os.path.isfile(os.path.join(roles_dir, name))
        ])
    mcp_file = spec["mcp_file"]
    mcp_file_abs = _join(target_root, mcp_file)
    mcp = 0
    if os.path.isfile(mcp_file_abs):
        try:
            with open(mcp_file_abs, encoding="utf-8") as handle:
                data = json.load(handle)
            if not isinstance(data, dict) or data.get("schema") != 2:
                raise ValueError("%s must be schema 2" % mcp_file)
            mcp = sum(
                1 for item in (data.get("servers") or {}).values()
                if isinstance(item, dict) and item.get("enabled")
            )
        except (OSError, ValueError) as exc:
            findings.append(
                Finding("QUOTA_CONFIG_INVALID", "error", mcp_file, str(exc))
            )
    teams_dir = _join(target_root, spec["teams_dir"])
    teams_ignore = set(spec.get("teams_ignore") or [])
    teams: Dict[str, int] = {}
    if os.path.isdir(teams_dir):
        for name in sorted(os.listdir(teams_dir)):
            if not name.endswith(".md") or name in teams_ignore:
                continue
            path = os.path.join(teams_dir, name)
            if not os.path.isfile(path):
                continue
            text = _read(path)
            match = re.search(r"##\s+Members[^\n]*\n(.*?)(?=\n## |\Z)", text, re.S)
            teams[name] = len(re.findall(r"^-\s+`?[a-z0-9-]+`?", match.group(1), re.M)) if match else 0
    cap_roles = next((v for k, v in caps.items() if "role" in k), None)
    cap_mcp = next((v for k, v in caps.items() if "mcp" in k), None)
    cap_team = next((v for k, v in caps.items() if "team" in k), None)
    if cap_roles is not None and roles > cap_roles:
        findings.append(
            Finding(
                "QUOTA_ROLES_EXCEEDED",
                "error",
                caps_file,
                "roles %d > cap %d" % (roles, cap_roles),
            )
        )
    if cap_mcp is not None and mcp > cap_mcp:
        findings.append(
            Finding(
                "QUOTA_MCP_EXCEEDED",
                "error",
                caps_file,
                "MCP servers %d > cap %d" % (mcp, cap_mcp),
            )
        )
    for name, count in sorted(teams.items()):
        if cap_team is not None and count > cap_team:
            findings.append(
                Finding(
                    "QUOTA_TEAM_MEMBERS_EXCEEDED",
                    "error",
                    "%s/%s" % (spec["teams_dir"].rstrip("/"), name),
                    "team %s has %d members > cap %d" % (name, count, cap_team),
                )
            )
    return findings


def inventory_quota_findings(
    target_root: str,
    git_repo: str,
    inventory_spec: Dict[str, Any],
    quota_spec: Dict[str, Any],
) -> List[Finding]:
    findings: List[Finding] = []
    if inventory_spec.get("profile") == "strict":
        findings.extend(_inventory_findings(target_root, git_repo, inventory_spec))
    if quota_spec.get("profile") == "strict":
        findings.extend(_quota_findings(target_root, quota_spec))
    return findings
