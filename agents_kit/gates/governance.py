"""Optional role/team structural lint and generated-tracked check."""

from __future__ import annotations

import os
import re
import subprocess
from typing import List

from ..frontmatter import as_list, parse_frontmatter, rel_path
from ..gitutil import run_git
from ..budget import budget_findings
from ..inventory import inventory_quota_findings
from ..layout import resolve_path_context
from ..model import Finding
from .base import Gate, GateContext

ACCEPTANCE_RE = re.compile(r"(?m)^My acceptance:\s*\S")


def _read_text(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError):
        return ""


def _role_lint(source_dir: str, target_root: str, require_acceptance: bool):
    findings: List[Finding] = []
    roles_dir = os.path.join(source_dir, "agents")
    role_names = set()
    if os.path.isdir(roles_dir) and not os.path.islink(roles_dir):
        for filename in sorted(os.listdir(roles_dir)):
            if not filename.endswith(".md") or filename == "README.md":
                continue
            path = os.path.join(roles_dir, filename)
            if os.path.islink(path) or not os.path.isfile(path):
                continue
            display = rel_path(path, target_root)
            text = _read_text(path)
            meta, body = parse_frontmatter(text)
            if meta is None:
                continue
            role_names.add(filename[:-3])
            for field in ("name", "description", "mode"):
                value = meta.get(field)
                if not isinstance(value, str) or not value.strip():
                    findings.append(
                        Finding(
                            "ROLE_FIELD_MISSING",
                            "error",
                            display,
                            "role missing required frontmatter field: %s" % field,
                        )
                    )
            name = str(meta.get("name", "")).strip()
            if name and name != filename[:-3]:
                findings.append(
                    Finding(
                        "ROLE_NAME_MISMATCH",
                        "error",
                        display,
                        "role name %r must match filename %r" % (name, filename[:-3]),
                    )
                )
            if require_acceptance and not ACCEPTANCE_RE.search(body):
                findings.append(
                    Finding(
                        "ROLE_ACCEPTANCE_MISSING",
                        "error",
                        display,
                        "role must include a non-empty `My acceptance:` line",
                    )
                )
    return findings, role_names


def _team_lint(source_dir: str, target_root: str, role_names: set) -> List[Finding]:
    findings: List[Finding] = []
    teams_dir = os.path.join(source_dir, "teams")
    if not os.path.isdir(teams_dir) or os.path.islink(teams_dir):
        return findings
    for filename in sorted(os.listdir(teams_dir)):
        if not filename.endswith(".md") or filename == "README.md":
            continue
        path = os.path.join(teams_dir, filename)
        if os.path.islink(path) or not os.path.isfile(path):
            continue
        display = rel_path(path, target_root)
        text = _read_text(path)
        meta, _body = parse_frontmatter(text)
        if meta is None:
            continue
        for field in ("name", "description", "lead"):
            value = meta.get(field)
            if not isinstance(value, str) or not value.strip():
                findings.append(
                    Finding(
                        "TEAM_FIELD_MISSING",
                        "error",
                        display,
                        "team missing required frontmatter field: %s" % field,
                    )
                )
        members = as_list(meta.get("members"))
        if not members:
            findings.append(
                Finding(
                    "TEAM_FIELD_MISSING",
                    "error",
                    display,
                    "team missing required frontmatter field: members",
                )
            )
        lead = str(meta.get("lead", "")).strip() if isinstance(meta.get("lead"), str) else ""
        for role in ([lead] if lead else []) + [str(item).strip() for item in members if str(item).strip()]:
            if role not in role_names:
                findings.append(
                    Finding(
                        "TEAM_ROLE_MISSING",
                        "error",
                        display,
                        "team references unknown role: %s" % role,
                    )
                )
    return findings


def _generated_tracked_findings(
    target_root: str,
    git_repo: str,
    paths: List[str],
) -> List[Finding]:
    findings: List[Finding] = []
    try:
        check = run_git(git_repo, ["rev-parse", "--is-inside-work-tree"])
    except (OSError, subprocess.SubprocessError):
        check = None
    if check is None or check.returncode != 0 or check.stdout.strip() != "true":
        return [
            Finding(
                "GENERATED_TRACKED_UNAVAILABLE",
                "error",
                ".agents/targets.json",
                "generated_tracked requires a readable local git worktree (git unavailable or not a repository)",
            )
        ]
    for rel in paths:
        display = rel
        full = os.path.join(target_root, *rel.split("/"))
        if not os.path.exists(full):
            findings.append(
                Finding(
                    "GENERATED_TRACKED_MISSING",
                    "error",
                    display,
                    "generated file does not exist: %s" % rel,
                )
            )
            continue
        git_rel = os.path.relpath(full, git_repo).replace(os.sep, "/")
        tracked = run_git(git_repo, ["ls-files", "--error-unmatch", "--", git_rel])
        if tracked.returncode != 0:
            findings.append(
                Finding(
                    "GENERATED_TRACKED_UNTRACKED",
                    "error",
                    display,
                    "generated file is not tracked by git: %s" % rel,
                )
            )
        ignored = run_git(git_repo, ["check-ignore", "-q", "--", git_rel])
        if ignored.returncode == 0:
            findings.append(
                Finding(
                    "GENERATED_TRACKED_IGNORED",
                    "error",
                    display,
                    "generated file is ignored by git: %s" % rel,
                )
            )
    return findings


class GovernanceGate(Gate):
    name = "governance"

    def validate(self, ctx: GateContext) -> List[Finding]:
        options = ctx.options or {}
        pathctx = resolve_path_context(
            ctx.repo,
            source=options.get("source"),
            target_root=options.get("target_root"),
            targets=options.get("targets"),
        )
        lint = getattr(ctx.config, "governance_lint", None)
        findings: List[Finding] = []
        git_repo = options.get("git_repo") or pathctx.repo_abs
        if lint is not None and getattr(lint, "profile", "off") == "strict":
            role_findings, role_names = _role_lint(
                pathctx.source_dir, pathctx.target_root, bool(lint.require_acceptance)
            )
            findings.extend(role_findings)
            findings.extend(_team_lint(pathctx.source_dir, pathctx.target_root, role_names))
            if lint.generated_tracked:
                findings.extend(
                    _generated_tracked_findings(
                        pathctx.target_root, str(git_repo), list(lint.generated_paths)
                    )
                )
        findings.extend(
            inventory_quota_findings(
                pathctx.target_root,
                str(git_repo),
                getattr(ctx.config, "inventory_lint", {}) or {},
                getattr(ctx.config, "quota_lint", {}) or {},
            )
        )
        findings.extend(
            budget_findings(
                pathctx.target_root,
                getattr(ctx.config, "budget_lint", {}) or {},
            )
        )
        return findings
