"""Host adapter registry."""

from .base import Adapter, AdapterContext, CAPABILITIES
from .codebuddy import CodeBuddyAdapter
from .opencode import OpenCodeAdapter
from .project_mcp import ProjectMcpAdapter
from .qoder import QoderAdapter

ADAPTERS = {
    "opencode": OpenCodeAdapter,
    "project": ProjectMcpAdapter,
    "mcp": ProjectMcpAdapter,
    "codebuddy": CodeBuddyAdapter,
    "qoder": QoderAdapter,
}

DISABLED_FUTURE_KINDS = ("claude", "cursor", "codex")


def get_adapter(kind: str):
    cls = ADAPTERS.get(kind)
    return cls() if cls else None


__all__ = [
    "Adapter",
    "AdapterContext",
    "CAPABILITIES",
    "ADAPTERS",
    "DISABLED_FUTURE_KINDS",
    "get_adapter",
]
