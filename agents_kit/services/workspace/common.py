"""Shared workspace helpers (paths, aggregate adapter plans, root config)."""

from __future__ import annotations

import os
import tempfile
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from ...adapters.render import expected_adapter_plan
from ...config import ConfigError, find_targets_path, load_targets_from_path
from ...i18n import Translator
from ...model import Finding, ProjectConfig


def _member_display(member_path: str, rel: str) -> str:
    if member_path == ".":
        return rel
    return member_path.rstrip("/") + "/" + rel


def _findings_counts(findings: List[Finding]):
    errors = len([f for f in findings if f.severity == "error"])
    warnings = len([f for f in findings if f.severity == "warning"])
    return errors, warnings


@contextmanager
def _aggregate_source_dir(files: Dict[str, Any], modes: Optional[Dict[str, int]] = None):
    modes = modes or {}
    with tempfile.TemporaryDirectory(prefix="agents-kit-ws-") as tmp:
        source_dir = os.path.join(tmp, ".agents")
        os.makedirs(source_dir)
        for rel, content in sorted(files.items()):
            target = os.path.join(source_dir, *rel.split("/"))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            data = content if isinstance(content, bytes) else str(content).encode("utf-8")
            with open(target, "wb") as handle:
                handle.write(data)
            if rel in modes:
                try:
                    os.chmod(target, modes[rel])
                except OSError:
                    pass
        yield source_dir


def _reject_symlink_delivery(config: ProjectConfig) -> None:
    for host in config.enabled_hosts():
        delivery = host.extra.get("delivery")
        if isinstance(delivery, dict):
            for surface, mode in delivery.items():
                if str(mode).strip().lower() == "symlink":
                    raise ConfigError(
                        "workspace aggregated source does not support symlink delivery (host %s surface %s)"
                        % (host.label, surface)
                    )
        for key, value in host.extra.items():
            if key.endswith("_delivery") and str(value).strip().lower() == "symlink":
                raise ConfigError(
                    "workspace aggregated source does not support symlink delivery (host %s %s)" % (host.label, key)
                )


def _adapter_plan(root_abs: str, config: ProjectConfig, files: Dict[str, Any], modes: Optional[Dict[str, int]] = None):
    _reject_symlink_delivery(config)
    with _aggregate_source_dir(files, modes) as source_dir:
        return expected_adapter_plan(root_abs, config, source_dir)


def _root_config(model, tr: Translator, required: bool = True):
    root_member = model.by_id.get(model.root_id) if model.root_id else None
    if root_member is None:
        if required:
            raise ConfigError(tr.t("err.workspace_invalid", detail="workspace root member is missing"))
        return None, None, None
    targets_path = os.path.join(root_member.abs_path, ".agents", "targets.json")
    if os.path.islink(targets_path):
        error = "root targets.json must not be a symlink"
        if required:
            raise ConfigError(error)
        return root_member, None, error
    if not os.path.isfile(targets_path):
        if required:
            raise ConfigError(tr.t("err.workspace_root_targets", repo=model.root))
        return root_member, None, None
    try:
        config, _, _ = load_targets_from_path(targets_path)
    except ConfigError as exc:
        if required:
            raise
        return root_member, None, str(exc)
    return root_member, config, None


def _root_config_findings(root_member, root_error):
    findings: List[Finding] = []
    if root_error:
        findings.append(
            Finding(
                "WORKSPACE_TARGETS_INVALID",
                "error",
                _member_display(root_member.path if root_member else ".", ".agents/targets.json"),
                "cannot load root targets.json: %s" % root_error,
            )
        )
    return findings


def _root_forbidden_paths(root_abs: str) -> List[str]:
    targets_path = find_targets_path(root_abs)
    if targets_path is None:
        return []
    try:
        config, _, _ = load_targets_from_path(targets_path)
    except ConfigError:
        return []
    return list(config.forbidden_paths or [])

