"""Gate registry (read-only validators)."""

from .base import Gate, GateContext
from .drift import DriftGate
from .governance import GovernanceGate
from .memory import MemoryGate
from .mcp import McpGate
from .nested import NestedGate
from .rules import RulesGate
from .skills import SkillsGate

GATES = {
    "drift": DriftGate,
    "skills": SkillsGate,
    "rules": RulesGate,
    "memory": MemoryGate,
    "mcp": McpGate,
    "governance": GovernanceGate,
    "nested": NestedGate,
}

__all__ = ["Gate", "GateContext", "GATES"]
