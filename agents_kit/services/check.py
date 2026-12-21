"""Read-only validation gates (MCP + lightweight governance gates)."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from ..config import ConfigError, find_targets_path, load_targets_from_path
from ..gates import GATES
from ..gates.base import GateContext
from ..i18n import Translator
from ..mcp import resolve_path_context


def run_check(
    repo: str,
    tr: Translator,
    source: Optional[str] = None,
    target_root: Optional[str] = None,
    targets: Optional[str] = None,
    nested: bool = False,
) -> Dict[str, Any]:
    repo_abs = os.path.abspath(repo)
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
