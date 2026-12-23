"""Command-line interface for AgentsKit."""

from __future__ import annotations

from .dispatch import main
from .parser import build_parser

__all__ = ["main", "build_parser"]
