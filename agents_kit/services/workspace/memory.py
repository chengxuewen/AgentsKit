"""Workspace explicit memory promotion command."""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional

from ...config import ConfigError, load_targets_from_path
from ...guard import check_write_target, is_forbidden
from ...i18n import Translator
from ...model import PlannedFile, RenderPlan
from ...plan import apply_plan, plan_diff
from ...workspace import validate_workspace

from .common import _root_forbidden_paths


def _parse_memory_file_names(value: Optional[str], tr: Translator) -> List[str]:
    if value is None or not str(value).strip():
        raise ConfigError(tr.t("err.workspace_memory_files_required"))
    names: List[str] = []
    for part in str(value).split(","):
        item = part.strip()
        if not item:
            continue
        if "/" in item or "\\" in item or ":" in item or item in (".", ".."):
            raise ConfigError(tr.t("err.workspace_memory_file_invalid", value=item))
        if not item.endswith(".md"):
            item += ".md"
        if item == ".md" or item.startswith(".") or not re.match(r"^[A-Za-z0-9][A-Za-z0-9_.-]*\.md$", item):
            raise ConfigError(tr.t("err.workspace_memory_file_invalid", value=item))
        if item not in names:
            names.append(item)
    if not names:
        raise ConfigError(tr.t("err.workspace_memory_files_required"))
    return names


def _member_memory_rel(member, name: str) -> str:
    prefix = "" if member.path == "." else member.path.rstrip("/") + "/"
    return prefix + ".agents/memorys/" + name


def _merge_memory_text(existing: str, source: str) -> str:
    if source in existing:
        return existing
    if not existing:
        return source
    if existing.endswith("\n\n"):
        separator = ""
    elif existing.endswith("\n"):
        separator = "\n"
    else:
        separator = "\n\n"
    merged = existing + separator + source
    if not merged.endswith("\n"):
        merged += "\n"
    return merged


def workspace_promote_memory(
    repo: str,
    tr: Translator,
    source_member: Optional[str],
    target_member: Optional[str],
    files: Optional[str],
    mode: str = "merge",
    force: bool = False,
    write: bool = False,
    show_diff: bool = False,
) -> Dict[str, Any]:
    root_abs = os.path.abspath(repo)
    if not os.path.isdir(root_abs):
        raise ConfigError(tr.t("err.repo_not_dir", path=root_abs))
    if not source_member or not target_member:
        raise ConfigError(tr.t("err.workspace_memory_members_required"))
    mode_value = str(mode or "merge").strip().lower()
    if mode_value not in ("merge", "copy"):
        raise ConfigError(tr.t("err.workspace_memory_mode_invalid", value=mode))
    model = validate_workspace(root_abs)
    if model.has_errors():
        detail = "; ".join(f.message for f in model.findings if f.severity == "error")
        raise ConfigError(tr.t("err.workspace_invalid", detail=detail))
    source = model.by_id.get(str(source_member))
    if source is None:
        raise ConfigError(tr.t("err.workspace_unknown_node", node=source_member))
    target = model.by_id.get(str(target_member))
    if target is None:
        raise ConfigError(tr.t("err.workspace_unknown_node", node=target_member))
    if source.id == target.id:
        raise ConfigError(tr.t("err.workspace_memory_same_member", node=source.id))
    names = _parse_memory_file_names(files, tr)
    root_forbidden = _root_forbidden_paths(root_abs)
    target_forbidden: List[str] = []
    target_targets = os.path.join(target.abs_path, ".agents", "targets.json")
    if os.path.isfile(target_targets):
        target_config, _, _ = load_targets_from_path(target_targets)
        target_forbidden = list(target_config.forbidden_paths or [])
    entries: List[Dict[str, Any]] = []
    conflicts: List[Dict[str, Any]] = []
    plan_files: List[PlannedFile] = []
    counts = {"create": 0, "update": 0, "unchanged": 0, "conflict": 0}
    for name in names:
        member_memory_rel = ".agents/memorys/" + name
        source_rel = _member_memory_rel(source, name)
        target_rel = _member_memory_rel(target, name)
        source_abs = os.path.join(source.abs_path, ".agents", "memorys", name)
        if os.path.islink(source_abs) or not os.path.isfile(source_abs):
            raise ConfigError(tr.t("err.workspace_memory_source_missing", path=source_rel))
        try:
            with open(source_abs, "rb") as handle:
                source_text = handle.read().decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise ConfigError(
                tr.t("err.workspace_memory_source_read", path=source_rel, detail=str(exc))
            )
        if not source_text.strip():
            raise ConfigError(tr.t("err.workspace_memory_source_empty", path=source_rel))
        if is_forbidden(member_memory_rel, target_forbidden):
            raise ConfigError(tr.t("err.workspace_memory_forbidden", path=target_rel))
        check_write_target(root_abs, target_rel, root_forbidden)
        target_abs = os.path.join(target.abs_path, ".agents", "memorys", name)
        if os.path.islink(target_abs) or (os.path.lexists(target_abs) and not os.path.isfile(target_abs)):
            entry = {
                "name": name,
                "source_path": source_rel,
                "target_path": target_rel,
                "action": "conflict",
                "reason": "target memory path is not a regular file",
            }
            entries.append(entry)
            conflicts.append(
                {"name": name, "path": target_rel, "reason": entry["reason"]}
            )
            counts["conflict"] += 1
            continue
        existing_text: Optional[str] = None
        if os.path.isfile(target_abs):
            try:
                with open(target_abs, "rb") as handle:
                    existing_text = handle.read().decode("utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                entry = {
                    "name": name,
                    "source_path": source_rel,
                    "target_path": target_rel,
                    "action": "conflict",
                    "reason": "target memory file is not readable UTF-8 text: %s" % exc,
                }
                entries.append(entry)
                conflicts.append(
                    {"name": name, "path": target_rel, "reason": entry["reason"]}
                )
                counts["conflict"] += 1
                continue
        action = "unchanged"
        new_text = existing_text
        reason = ""
        if mode_value == "copy":
            if existing_text is None:
                action = "create"
                new_text = source_text
            elif existing_text == source_text:
                action = "unchanged"
                new_text = existing_text
            elif force:
                action = "update"
                new_text = source_text
            else:
                action = "conflict"
                reason = "target memory file differs; use --force to overwrite in copy mode"
        else:
            if existing_text is None:
                action = "create"
                new_text = source_text
            elif source_text in existing_text:
                action = "unchanged"
                new_text = existing_text
            else:
                action = "update"
                new_text = _merge_memory_text(existing_text, source_text)
        entry: Dict[str, Any] = {
            "name": name,
            "source_path": source_rel,
            "target_path": target_rel,
            "action": action,
        }
        if reason:
            entry["reason"] = reason
        entries.append(entry)
        counts[action] = counts.get(action, 0) + 1
        if action == "conflict":
            conflicts.append({"name": name, "path": target_rel, "reason": reason})
        elif action in ("create", "update") and new_text is not None:
            plan_files.append(
                PlannedFile(target_rel, new_text, source="workspace-memory-promote")
            )
    ok = not conflicts
    plan = RenderPlan(files=plan_files if ok else [])
    diff_text = plan_diff(root_abs, plan) if show_diff and ok and plan.files else ""
    would_write: List[str] = []
    written: List[str] = []
    if ok:
        would_write = [item.path for item in plan.files]
        if write and plan.files:
            written = apply_plan(
                root_abs,
                plan,
                forbidden_paths=root_forbidden,
                dry_run=False,
            )
            would_write = []
    return {
        "repo": root_abs,
        "from": source.id,
        "to": target.id,
        "mode": mode_value,
        "force": bool(force),
        "write": bool(write),
        "ok": ok,
        "applied": bool(write and ok),
        "files": entries,
        "counts": counts,
        "conflicts": conflicts,
        "diff": diff_text,
        "would_write": would_write,
        "written": written,
    }

