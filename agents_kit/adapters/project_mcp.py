"""Project-scope MCP adapter (.mcp.json) (skeleton)."""

from .base import Adapter


class ProjectMcpAdapter(Adapter):
    kind = "project"
    capabilities = {"mcp"}
