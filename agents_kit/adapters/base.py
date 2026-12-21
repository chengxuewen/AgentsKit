"""Adapter contract: pure planning/validation, never performs I/O writes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Set

from ..model import Finding, PlannedFile, ProjectConfig, TargetSpec

CAPABILITIES: Set[str] = {"rules", "skills", "agents", "mcp", "instructions"}


@dataclass
class AdapterContext:
    repo: str
    config: ProjectConfig
    target: TargetSpec
    source_dir: str = ".agents"
    stage: str = "worktree"  # worktree | index
    extra: dict = field(default_factory=dict)


class Adapter:
    """Base class for host adapters."""

    kind = "base"
    capabilities: Set[str] = set()

    def plan(self, ctx: AdapterContext) -> List[PlannedFile]:
        """Return deterministic planned files for this host."""
        raise NotImplementedError("adapter %s plan() is not implemented yet" % self.kind)

    def validate(self, ctx: AdapterContext) -> List[Finding]:
        """Return read-only findings for this host."""
        return []
