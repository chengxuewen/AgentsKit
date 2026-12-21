"""Memory numbering / ownership / quota gate (skeleton; no storage engine)."""

from .base import Gate


class MemoryGate(Gate):
    name = "memory"
