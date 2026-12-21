"""Qoder adapter (optional; skeleton)."""

from .base import Adapter


class QoderAdapter(Adapter):
    kind = "qoder"
    capabilities = {"rules", "skills", "agents"}
