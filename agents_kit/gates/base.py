"""Gate contract: read-only, no network, no project code execution."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from ..model import Finding, ProjectConfig


@dataclass
class GateContext:
    repo: str
    config: ProjectConfig
    options: dict = field(default_factory=dict)


class Gate:
    name = "base"

    def validate(self, ctx: GateContext) -> List[Finding]:
        raise NotImplementedError("gate %s is not implemented yet" % self.name)
