"""Qoder adapter (optional; skeleton)."""

from .base import Adapter, AdapterContext
from .common import plan_host


class QoderAdapter(Adapter):
    kind = "qoder"
    capabilities = {"rules", "skills", "agents", "mcp"}

    def plan(self, ctx: AdapterContext):
        return plan_host(ctx, self.kind)
