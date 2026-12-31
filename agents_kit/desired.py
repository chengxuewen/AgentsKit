"""Single DesiredState builder and apply helper shared by sync paths.

Both single-project ``sync`` and ``workspace sync`` assemble the generated
layer from the same sequence (MCP outputs, memory assets, adapter outputs and
root documents) so drift between the two engines is prevented by construction.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from .adapters.render import prune_stale_entries, stale_adapter_outputs, validate_stale_entries
from .config import ConfigError
from .i18n import Translator
from .mcp import expected_generated_files
from .memory import MemoryAssetError, memory_generated_files, prune_memory_cache
from .model import Finding, PlannedFile, ProjectConfig, RenderPlan
from .plan import apply_plan, plan_diff
from .transaction import ApplyTransaction
from .mcp.eligibility import router_warnings
from .render_docs import RootMarkerError, render_root_docs
from .budget import BudgetError, render_budget_inventory
from .repo_templates import TemplateDocError, render_repo_templates


@dataclass
class DesiredState:
    plan: RenderPlan
    stale_findings: List[Finding]
    stale_entries: List[Any]
    adapter_warnings: List[Any]
    memory_warnings: List[Any]
    mcp_warnings: List[Any]


def build_desired_state(
    target_root: str,
    tr: Translator,
    *,
    targets_cfg: ProjectConfig,
    mcp_config: Any,
    resolved: List[Dict[str, Any]],
    opencode_rel: str,
    mcp_format: str,
    memory_source_dir: str,
    adapter_files: List[PlannedFile],
    adapter_warnings: List[Any],
    skills: Any,
    memories: Any,
    ensure_path: Callable[[str], None],
) -> DesiredState:
    """Build the deterministic RenderPlan for the generated layer at ``target_root``."""
    files = expected_generated_files(
        target_root,
        mcp_config,
        resolved,
        opencode_rel=opencode_rel,
        mcp_format=mcp_format,
    )
    plan = RenderPlan()
    planned_paths = set()
    for rel_path, content in files.items():
        normalized = rel_path.replace(os.sep, "/")
        ensure_path(normalized)
        plan.files.append(PlannedFile(normalized, content, source="mcp"))
        planned_paths.add(normalized)
    memory_warnings: List[Any] = []
    try:
        memory_files = memory_generated_files(
            target_root, memory_source_dir, targets_cfg.memory, warnings=memory_warnings
        )
    except MemoryAssetError as exc:
        raise ConfigError(tr.t("err.memory_asset_missing", detail=str(exc)))
    for item in memory_files:
        normalized = item.path.replace(os.sep, "/")
        ensure_path(normalized)
        if normalized in planned_paths:
            raise ConfigError("memory generated file collides with generated output: %s" % normalized)
        plan.files.append(
            PlannedFile(
                normalized,
                item.content,
                policy=item.policy,
                source=item.source or "memory",
                mode=item.mode,
            )
        )
        planned_paths.add(normalized)
    stale_findings, stale_entries = stale_adapter_outputs(target_root, targets_cfg, adapter_files)
    for item in adapter_files:
        normalized = item.path.replace(os.sep, "/")
        ensure_path(normalized)
        if normalized in planned_paths:
            raise ConfigError("generated output path collision: %s" % normalized)
        plan.files.append(
            PlannedFile(
                normalized,
                item.content,
                policy=item.policy,
                source=item.source or "adapter",
                mode=getattr(item, "mode", None),
            )
        )
        planned_paths.add(normalized)
    mcp_warnings = router_warnings(resolved, tr.t)
    try:
        docs = render_root_docs(
            target_root,
            skills,
            memories,
            memory=targets_cfg.memory,
            mcp_entries=resolved,
            strict=True,
            root_docs=targets_cfg.root_docs,
        )
    except RootMarkerError as exc:
        raise ConfigError(str(exc))
    doc_contents: Dict[str, str] = {}
    for filename, (content, _) in docs.items():
        normalized = filename.replace(os.sep, "/")
        ensure_path(normalized)
        if normalized in planned_paths:
            raise ConfigError("root document collides with generated output: %s" % normalized)
        plan.files.append(PlannedFile(normalized, content, source="docs"))
        planned_paths.add(normalized)
        doc_contents[normalized] = content
    try:
        template_docs = render_repo_templates(
            target_root,
            memory_source_dir,
            targets_cfg.repo_templates,
            base_texts=doc_contents,
        )
    except TemplateDocError as exc:
        raise ConfigError(str(exc))
    for rel_path, content in template_docs.items():
        normalized = rel_path.replace(os.sep, "/")
        ensure_path(normalized)
        existing = next((i for i in plan.files if i.path == normalized), None)
        if existing is not None:
            if existing.source != "docs":
                raise ConfigError("template document collides with generated output: %s" % normalized)
            existing.content = content
            existing.source = "template"
            continue
        plan.files.append(PlannedFile(normalized, content, source="template"))
        planned_paths.add(normalized)
    if targets_cfg.budget_lint.get("inventory"):
        overrides = {
            item.path: item.content if isinstance(item.content, str) else ""
            for item in plan.files
            if isinstance(item.content, str)
        }
        try:
            inventory = render_budget_inventory(
                target_root, targets_cfg.budget_lint, overrides=overrides
            )
        except BudgetError as exc:
            raise ConfigError(str(exc))
        normalized = targets_cfg.budget_lint["inventory"]["path"]
        ensure_path(normalized)
        existing = next((i for i in plan.files if i.path == normalized), None)
        if existing is not None:
            existing.content = inventory
            existing.source = "budget"
        else:
            plan.files.append(PlannedFile(normalized, inventory, source="budget"))
            planned_paths.add(normalized)
    return DesiredState(
        plan=plan,
        stale_findings=stale_findings,
        stale_entries=stale_entries,
        adapter_warnings=adapter_warnings,
        memory_warnings=memory_warnings,
        mcp_warnings=mcp_warnings,
    )


def apply_desired_state(
    target_root: str,
    state: DesiredState,
    *,
    memory_spec: Any,
    forbidden_paths: List[str],
    dry_run: bool,
    show_diff: bool,
    prune: bool,
    stamp_callback: Optional[Callable[[ApplyTransaction], Any]] = None,
    report_callback: Optional[Callable[[ApplyTransaction], Any]] = None,
) -> Dict[str, Any]:
    """Emit diff/outputs for a built desired state using the shared write guardrails."""
    diff_text = plan_diff(target_root, state.plan) if show_diff else ""
    if prune and state.stale_entries:
        validate_stale_entries(target_root, state.stale_entries, forbidden_paths)
    planned_paths = [item.path for item in state.plan.files]
    cache_candidates = prune_memory_cache(
        target_root,
        memory_spec,
        planned_paths,
        dry_run=True,
        forbidden_paths=forbidden_paths,
    )
    if dry_run:
        written = apply_plan(
            target_root,
            state.plan,
            forbidden_paths=forbidden_paths,
            dry_run=True,
        )
        return {
            "diff": diff_text,
            "written": written,
            "pruned": [],
            "cache_pruned": [],
            "cache_would_prune": cache_candidates,
            "would_prune": [rel for rel, _ in state.stale_entries] if prune else [],
        }
    txn = ApplyTransaction(target_root)
    try:
        written = apply_plan(
            target_root,
            state.plan,
            forbidden_paths=forbidden_paths,
            dry_run=False,
            transaction=txn,
        )
        pruned: List[str] = []
        if prune and state.stale_entries:
            pruned = prune_stale_entries(
                target_root,
                state.stale_entries,
                forbidden_paths,
                transaction=txn,
            )
        cache_pruned = prune_memory_cache(
            target_root,
            memory_spec,
            planned_paths,
            dry_run=False,
            forbidden_paths=forbidden_paths,
            transaction=txn,
        )
        if stamp_callback is not None:
            stamp_callback(txn)
        if report_callback is not None:
            report_callback(txn)
    except BaseException as exc:
        errors = txn.rollback()
        if errors:
            raise OSError("sync apply failed: %s; rollback incomplete: %s" % (exc, "; ".join(errors)))
        raise
    txn.commit()
    return {
        "diff": diff_text,
        "written": written,
        "pruned": pruned,
        "cache_pruned": cache_pruned,
        "cache_would_prune": [],
        "would_prune": [],
    }
