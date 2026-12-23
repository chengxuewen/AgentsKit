"""Workspace CLI operations: list, validate, check, sync, init/adopt, lock, upgrade and memory promotion."""

from __future__ import annotations

from .bootstrap import workspace_adopt, workspace_init
from .check import workspace_check, workspace_list, workspace_validate
from .memory import workspace_promote_memory
from .sync import workspace_sync
from .upgrade import (
    apply_workspace_upgrade,
    plan_workspace_upgrade,
    workspace_lock,
    write_workspace_upgrade_rejects,
)

__all__ = [
    'apply_workspace_upgrade',
    'plan_workspace_upgrade',
    'workspace_adopt',
    'workspace_check',
    'workspace_init',
    'workspace_list',
    'workspace_lock',
    'workspace_promote_memory',
    'workspace_sync',
    'workspace_validate',
    'write_workspace_upgrade_rejects',
]
