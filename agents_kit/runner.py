"""Resolve which AgentsKit implementation runs; enforce dev-override policy."""

from __future__ import annotations

import os
import subprocess
from typing import Optional

from . import __version__, TOOL_NAME
from .model import KitInfo


class DevOverrideRefused(RuntimeError):
    """Raised when AGENTS_KIT_FORBID_DEV=1 blocks a dev override."""


def dev_override_requested(kit_bin: Optional[str] = None) -> bool:
    return bool(kit_bin or os.environ.get("AGENTS_KIT_DEV") or os.environ.get("AGENTS_KIT_BIN"))


def forbid_dev() -> bool:
    return os.environ.get("AGENTS_KIT_FORBID_DEV", "").strip() == "1"


def check_dev_policy(kit_bin: Optional[str] = None) -> None:
    if forbid_dev() and dev_override_requested(kit_bin):
        raise DevOverrideRefused(
            "AGENTS_KIT_FORBID_DEV=1 forbids AGENTS_KIT_DEV / AGENTS_KIT_BIN / --kit-bin overrides"
        )


def _git_state(checkout: str):
    try:
        rev = subprocess.run(
            ["git", "-C", checkout, "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="surrogateescape",
            timeout=3,
        )
        if rev.returncode != 0:
            return None, None
        status = subprocess.run(
            ["git", "-C", checkout, "status", "--porcelain"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="surrogateescape",
            timeout=3,
        )
        dirty = bool(status.stdout.strip()) if status.returncode == 0 else None
        return rev.stdout.strip(), dirty
    except (OSError, subprocess.SubprocessError):
        return None, None


def tool_info(kit_bin: Optional[str] = None) -> KitInfo:
    """Resolve current tool identity and dev/source state.

    The full shim resolution chain (vendor/cache/installed) lands with the
    launcher implementation; this skeleton covers explicit dev overrides.
    """
    check_dev_policy(kit_bin)
    env_bin = os.environ.get("AGENTS_KIT_BIN")
    dev_path = os.environ.get("AGENTS_KIT_DEV")
    path = kit_bin or env_bin or dev_path
    if path:
        version = __version__
        dirty: Optional[bool] = None
        checkout = dev_path or os.path.dirname(os.path.dirname(os.path.abspath(path)))
        if checkout and os.path.isdir(checkout):
            sha, dirty = _git_state(checkout)
            if sha:
                version = "%s-dev+git.%s" % (__version__, sha)
        return KitInfo(name=TOOL_NAME, version=version, source="dev", path=path, dirty=dirty)
    return KitInfo(name=TOOL_NAME, version=__version__, source="installed")


def dev_banner(info: KitInfo) -> Optional[str]:
    if info.source != "dev":
        return None
    dirty = "unknown" if info.dirty is None else ("true" if info.dirty else "false")
    return "[agents-kit DEV] %s (%s) dirty=%s" % (info.version, info.path or "-", dirty)
