"""Small read-only git helpers (shell out to git; no third-party deps)."""

from __future__ import annotations

import os
import subprocess
import tempfile
from contextlib import contextmanager
from typing import Iterator, List, Optional


class GitError(Exception):
    """Raised when a required read-only git operation cannot complete."""


def run_git(repo: str, args: List[str], timeout: int = 10):
    return subprocess.run(
        ["git", "-C", repo] + list(args),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="surrogateescape",
        timeout=timeout,
    )


def _parse_worktree_paths(output: str) -> List[str]:
    """Parse worktree paths from porcelain -z output (legacy newline fallback)."""
    paths: List[str] = []
    if "\x00" in output:
        for token in output.split("\x00"):
            if token.startswith("worktree "):
                paths.append(token[len("worktree "):])
        return paths
    for line in output.splitlines():
        if line.startswith("worktree "):
            paths.append(line[len("worktree "):])
    return paths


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
        proc = run_git(repo, ["worktree", "list", "--porcelain", "-z"])
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []
    return _parse_worktree_paths(proc.stdout or "")


@contextmanager
def index_snapshot(repo: str) -> Iterator[str]:
    """Materialize the Git index into a temporary directory (read-only repo access)."""
    repo_abs = os.path.abspath(repo)
    if not is_git_repo(repo_abs):
        raise GitError("not a git repository: %s" % repo_abs)
    try:
        top_proc = run_git(repo_abs, ["rev-parse", "--show-toplevel"], timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        raise GitError("cannot resolve git worktree: %s" % exc)
    if top_proc.returncode != 0 or not top_proc.stdout.strip():
        raise GitError(top_proc.stderr.strip() or "cannot resolve git worktree root")
    top = os.path.realpath(top_proc.stdout.strip())
    repo_real = os.path.realpath(repo_abs)
    rel = os.path.relpath(repo_real, top)
    if rel == ".." or rel.startswith(".." + os.sep):
        raise GitError("repository is outside the git worktree: %s" % repo_abs)
    with tempfile.TemporaryDirectory(prefix="agents-kit-staged-") as tmp:
        prefix = os.path.abspath(tmp).replace("\\", "/").rstrip("/") + "/"
        try:
            proc = run_git(top, ["checkout-index", "--all", "--force", "--prefix=" + prefix], timeout=60)
        except (OSError, subprocess.SubprocessError) as exc:
            raise GitError("cannot export git index snapshot: %s" % exc)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip() or "git checkout-index failed"
            raise GitError("cannot export git index snapshot: %s" % detail)
        snapshot = tmp if rel == "." else os.path.join(tmp, rel)
        if not os.path.isdir(snapshot):
            raise GitError("staged snapshot is missing repository directory: %s" % rel)
        yield snapshot


def worktree_project_roots(repo: str) -> List[str]:
    """Return the project root path inside every registered Git worktree."""
    repo_abs = os.path.abspath(repo)
    if not is_git_repo(repo_abs):
        raise GitError("not a git repository: %s" % repo_abs)
    try:
        top_proc = run_git(repo_abs, ["rev-parse", "--show-toplevel"], timeout=15)
        wt_proc = run_git(repo_abs, ["worktree", "list", "--porcelain", "-z"], timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        raise GitError("cannot read git worktrees: %s" % exc)
    if top_proc.returncode != 0 or not top_proc.stdout.strip():
        raise GitError(top_proc.stderr.strip() or "cannot resolve git worktree root")
    if wt_proc.returncode != 0:
        raise GitError(wt_proc.stderr.strip() or "cannot list git worktrees")
    top = os.path.realpath(top_proc.stdout.strip())
    repo_real = os.path.realpath(repo_abs)
    rel = os.path.relpath(repo_real, top)
    if rel == ".." or rel.startswith(".." + os.sep):
        raise GitError("repository is outside the git worktree: %s" % repo_abs)
    roots: List[str] = []
    for wt_path in _parse_worktree_paths(wt_proc.stdout or ""):
        if not wt_path:
            continue
        candidate = wt_path if rel == "." else os.path.join(wt_path, rel)
        if not os.path.isdir(candidate):
            continue
        canonical = os.path.realpath(candidate)
        if canonical not in roots:
            roots.append(canonical)
    if not roots:
        raise GitError("no git worktrees found for %s" % repo_abs)
    return roots
