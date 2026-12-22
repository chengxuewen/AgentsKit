"""Read-only validation gates (MCP + lightweight governance gates)."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from ..config import ConfigError, find_targets_path, load_targets_from_path
from ..gates import GATES
from ..gates.base import GateContext
from ..gitutil import GitError, index_snapshot, worktree_project_roots
from ..i18n import Translator
from ..mcp import resolve_path_context


def _path_within(path: str, root: str) -> bool:
    try:
        return os.path.commonpath([os.path.abspath(path), os.path.abspath(root)]) == os.path.abspath(root)
    except ValueError:
        return False


def _run_check_at(
    repo_abs: str,
    tr: Translator,
    source: Optional[str] = None,
    target_root: Optional[str] = None,
    targets: Optional[str] = None,
    nested: bool = False,
) -> Dict[str, Any]:
    pathctx = resolve_path_context(repo_abs, source=source, target_root=target_root, targets=targets)
    if not os.path.isdir(pathctx["target_root"]):
        raise ConfigError(tr.t("err.repo_not_dir", path=pathctx["target_root"]))
    if pathctx["targets_path"]:
        config, targets_file, legacy = load_targets_from_path(pathctx["targets_path"])
    else:
        targets_file = find_targets_path(repo_abs)
        if targets_file is None:
            raise ConfigError(tr.t("err.check_uninitialized", repo=repo_abs))
        config, targets_file, legacy = load_targets_from_path(targets_file)
    ctx = GateContext(
        repo=repo_abs,
        config=config,
        options={
            "source": source,
            "target_root": target_root,
            "targets": targets,
            "nested": bool(nested),
        },
    )
    gate_names: List[str] = ["mcp", "skills", "rules", "memory", "drift"]
    if nested:
        gate_names.append("nested")
    findings_by_gate: Dict[str, List[Dict[str, Any]]] = {}
    all_findings = []
    for name in gate_names:
        results = GATES[name]().validate(ctx)
        finding_dicts = [f.to_dict() for f in results]
        findings_by_gate[name] = finding_dicts
        all_findings.extend(results)
    finding_dicts = [f.to_dict() for f in all_findings]
    errors = len([f for f in all_findings if f.severity == "error"])
    warnings = len([f for f in all_findings if f.severity == "warning"])
    return {
        "repo": repo_abs,
        "target_root": pathctx["target_root"],
        "targets_path": targets_file,
        "legacy_targets": bool(legacy),
        "findings": finding_dicts,
        "gates": findings_by_gate,
        "errors": errors,
        "warnings": warnings,
        "ok": errors == 0,
    }


def run_check(
    repo: str,
    tr: Translator,
    source: Optional[str] = None,
    target_root: Optional[str] = None,
    targets: Optional[str] = None,
    nested: bool = False,
    staged: bool = False,
    worktrees: bool = False,
) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
    if staged and worktrees:
        raise ConfigError(tr.t("err.check_staged_worktrees"))
    if worktrees:
        try:
            roots = worktree_project_roots(repo_abs)
        except GitError as exc:
            raise ConfigError(tr.t("err.worktrees_unavailable", detail=str(exc)))
        results: List[Dict[str, Any]] = []
        flat_findings: List[Dict[str, Any]] = []
        for root in roots:
            result = _run_check_at(
                root,
                tr,
                source=source,
                target_root=target_root,
                targets=targets,
                nested=nested,
            )
            result["staged"] = False
            result["worktree"] = root
            results.append(result)
            for finding in result["findings"]:
                item = dict(finding)
                item["worktree"] = root
                flat_findings.append(item)
        errors = sum(int(item.get("errors") or 0) for item in results)
        warnings = sum(int(item.get("warnings") or 0) for item in results)
        return {
            "repo": repo_abs,
            "staged": False,
            "worktrees": results,
            "findings": flat_findings,
            "errors": errors,
            "warnings": warnings,
            "ok": errors == 0,
        }
    if not staged:
        data = _run_check_at(repo_abs, tr, source=source, target_root=target_root, targets=targets, nested=nested)
        data["staged"] = False
        return data
    for flag, value in (("source", source), ("target-root", target_root), ("targets", targets)):
        if value and os.path.isabs(value):
            raise ConfigError("check --staged requires a repo-relative --%s path" % flag)
    original_pathctx = resolve_path_context(
        repo_abs, source=source, target_root=target_root, targets=targets
    )
    try:
        with index_snapshot(repo_abs) as snapshot_repo:
            snapshot_abs = os.path.abspath(snapshot_repo)
            for flag, value in (("source", source), ("target-root", target_root), ("targets", targets)):
                if not value:
                    continue
                candidate = os.path.abspath(os.path.join(snapshot_abs, value))
                if not _path_within(candidate, snapshot_abs):
                    raise ConfigError(
                        "check --staged path escapes the staged repository: --%s=%s" % (flag, value)
                    )
            data = _run_check_at(
                snapshot_abs,
                tr,
                source=source,
                target_root=target_root,
                targets=targets,
                nested=nested,
            )
    except GitError as exc:
        raise ConfigError(tr.t("err.staged_unavailable", detail=str(exc)))
    data["staged"] = True
    data["repo"] = repo_abs
    data["target_root"] = original_pathctx["target_root"]
    if data.get("targets_path"):
        rel_targets = os.path.relpath(data["targets_path"], snapshot_abs)
        data["targets_path"] = os.path.normpath(os.path.join(repo_abs, rel_targets))
    return data
