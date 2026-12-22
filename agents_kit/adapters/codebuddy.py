"""CodeBuddy adapter (optional; skeleton).

Renders .codebuddy/rules/*.md (with block-list paths), skills links/copies, agents cards.
Disabled by default until explicitly enabled in targets.json.
"""

from .base import Adapter, AdapterContext
from .common import plan_host


class CodeBuddyAdapter(Adapter):
    kind = "codebuddy"
    capabilities = {"rules", "skills", "agents", "mcp"}

    def plan(self, ctx: AdapterContext):
        return plan_host(ctx, self.kind)
