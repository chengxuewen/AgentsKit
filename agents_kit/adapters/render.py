"""Collect host-adapter plans for sync and check."""

from __future__ import annotations

from collections import OrderedDict
from typing import List, Tuple

from ..config import ConfigError
from ..model import Finding, PlannedFile, ProjectConfig
from . import get_adapter
from .base import AdapterContext
from .common import DEFAULT_SURFACES


def expected_adapter_plan(
    target_root: str,
    config: ProjectConfig,
    source_dir: str,
) -> Tuple[List[PlannedFile], List[Finding]]:
    files: "OrderedDict[str, PlannedFile]" = OrderedDict()
    warnings: List[Finding] = []
    for host in config.enabled_hosts():
        if host.kind in ("project", "mcp"):
            continue
        adapter = get_adapter(host.kind)
        if adapter is None:
            if host.kind in DEFAULT_SURFACES:
                continue
            warnings.append(
                Finding(
                    "ADAPTER_UNKNOWN_HOST",
                    "warning",
                    ".agents/targets.json",
                    "enabled host %s has unknown kind %r; skipped" % (host.label, host.kind),
                )
            )
            continue
        ctx = AdapterContext(
            repo=target_root,
            config=config,
            target=host,
            source_dir=source_dir,
            stage="worktree",
            extra={"warnings": warnings},
        )
        try:
            planned = adapter.plan(ctx)
        except ConfigError as exc:
            raise ConfigError("host %s adapter: %s" % (host.label, exc))
        for item in planned:
            existing = files.get(item.path)
            if existing is not None and (existing.content != item.content or existing.policy != item.policy):
                raise ConfigError("adapter output path collision: %s" % item.path)
            files[item.path] = item
    return sorted(files.values(), key=lambda item: item.path), warnings


def expected_adapter_files(
    target_root: str,
    config: ProjectConfig,
    source_dir: str,
) -> List[PlannedFile]:
    files, _ = expected_adapter_plan(target_root, config, source_dir)
    return files
