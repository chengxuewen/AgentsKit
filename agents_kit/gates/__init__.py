"""Gate registry (read-only validators)."""

from .base import Gate, GateContext
from .drift import DriftGate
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
    "nested": NestedGate,
}

__all__ = ["Gate", "GateContext", "GATES"]
