"""OpenCode host adapter (skeleton).

Targets:
  - .opencode/opencode.json: instructions[] validation, mcp{} generation, agents/ rendering
  - .opencode/agents/<role>.md from .agents/agents/<role>.md
Skills are read natively from .agents/skills (no symlink layer required).
"""

from .base import Adapter


class OpenCodeAdapter(Adapter):
    kind = "opencode"
    capabilities = {"instructions", "mcp", "agents"}
