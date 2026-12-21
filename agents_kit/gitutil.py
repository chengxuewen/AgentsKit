"""Small read-only git helpers (shell out to git; no third-party deps)."""

from __future__ import annotations

import subprocess
from typing import List, Optional


def run_git(repo: str, args: List[str], timeout: int = 10):
    return subprocess.run(
        ["git", "-C", repo] + list(args),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def is_git_repo(repo: str) -> bool:
    try:
        return run_git(repo, ["rev-parse", "--is-inside-work-tree"]).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def head_sha(repo: str) -> Optional[str]:
    try:
        proc = run_git(repo, ["rev-parse", "--short", "HEAD"])
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout.strip() if proc.returncode == 0 else None


def worktrees(repo: str) -> List[str]:
    try:
        proc = run_git(repo, ["worktree", "list", "--porcelain"])
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []
    paths: List[str] = []
    for line in proc.stdout.splitlines():
        if line.startswith("worktree "):
            paths.append(line[len("worktree "):])
    return paths
