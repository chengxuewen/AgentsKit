"""Explicit placeholders for service commands not implemented in the skeleton."""

from __future__ import annotations


class ServiceNotImplemented(NotImplementedError):
    """Raised by skeleton services pending real implementation."""


def not_implemented(command: str) -> None:
    raise ServiceNotImplemented(
        "%s is not implemented yet in agents-kit v0.1.0 skeleton; "
        "see PROTOCOL.md and docs/04-architecture.md" % command
    )
