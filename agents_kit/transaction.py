"""Transactional multi-file writes/deletes with backup snapshots and rollback."""

from __future__ import annotations

import os
import shutil
import tempfile
from typing import Any, Dict, List, Optional

from .guard import GuardError


class ApplyTransaction:
    """Snapshot original targets to a private backup dir and roll back on error.

    Each snapshot is captured before the first mutation of a repository-relative
    path. Writes use temp-file + atomic replace in the target directory; rollback
    restores files/symlinks/modes (or removes newly created files and empty
    directories) in reverse order. This protects against caught/interruptible IO
    failures during apply; it is not a durable crash journal for process death.
    """

    def __init__(self, repo: str):
        self.repo = os.path.abspath(repo)
        self.backup_dir: Optional[str] = None
        self._states: Dict[str, Dict[str, Any]] = {}
        self._order: List[str] = []
        self._created_dirs: List[str] = []

    def _key(self, rel_path: str) -> str:
        return str(rel_path).replace("\\", "/")

    def _target(self, rel_path: str) -> str:
        return os.path.join(self.repo, *self._key(rel_path).split("/"))

    def _ensure_backup_dir(self) -> str:
        if self.backup_dir is None:
            self.backup_dir = tempfile.mkdtemp(prefix="agents-kit-txn-")
        return self.backup_dir

    def snapshot(self, rel_path: str) -> None:
        key = self._key(rel_path)
        if key in self._states:
            return
        target = self._target(key)
        state: Dict[str, Any]
        if os.path.islink(target):
            state = {"kind": "symlink", "link": os.readlink(target)}
        elif os.path.isfile(target):
            backup_path = os.path.join(
                self._ensure_backup_dir(), "backup-%d.bin" % len(self._states)
            )
            shutil.copyfile(target, backup_path)
            state = {
                "kind": "file",
                "backup": backup_path,
                "mode": os.stat(target).st_mode & 0o777,
            }
        elif os.path.isdir(target):
            state = {"kind": "directory"}
        elif os.path.lexists(target):
            state = {"kind": "other"}
        else:
            state = {"kind": "missing"}
        self._states[key] = state
        self._order.append(key)

    def ensure_parent(self, rel_path: str) -> None:
        parent = os.path.dirname(self._target(rel_path))
        missing: List[str] = []
        current = parent
        while current and current != self.repo and not os.path.isdir(current):
            missing.append(current)
            current = os.path.dirname(current)
        for directory in reversed(missing):
            os.mkdir(directory)
            self._created_dirs.append(directory)

    def write_bytes(self, rel_path: str, data: bytes, mode: Optional[int] = None) -> None:
        key = self._key(rel_path)
        target = self._target(key)
        self.snapshot(key)
        self.ensure_parent(key)
        final_mode = 0o644
        if os.path.isfile(target) and not os.path.islink(target):
            try:
                final_mode = os.stat(target).st_mode & 0o777
            except OSError:
                pass
        if mode is not None:
            final_mode = mode & 0o777
        parent = os.path.dirname(target)
        fd, tmp = tempfile.mkstemp(prefix=".agents-kit-", suffix=".tmp", dir=parent or ".")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.chmod(tmp, final_mode)
            os.replace(tmp, target)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def write_symlink(self, rel_path: str, link_target: str) -> None:
        key = self._key(rel_path)
        target = self._target(key)
        self.snapshot(key)
        self.ensure_parent(key)
        if os.path.lexists(target):
            if os.path.isdir(target) and not os.path.islink(target):
                raise GuardError("refusing to replace directory with symlink: %s" % key)
            os.unlink(target)
        try:
            os.symlink(link_target, target)
        except (OSError, NotImplementedError) as exc:
            raise GuardError("cannot create symlink %s: %s" % (key, exc))

    def delete(self, rel_path: str) -> None:
        key = self._key(rel_path)
        target = self._target(key)
        self.snapshot(key)
        if os.path.lexists(target):
            if os.path.isdir(target) and not os.path.islink(target):
                raise GuardError("refusing to delete directory: %s" % key)
            os.unlink(target)

    def _restore(self, key: str, state: Dict[str, Any]) -> None:
        target = self._target(key)
        kind = state.get("kind")
        if kind == "missing":
            if os.path.islink(target) or os.path.isfile(target):
                os.unlink(target)
            return
        if kind == "symlink":
            self.ensure_parent(key)
            if os.path.lexists(target):
                if os.path.isdir(target) and not os.path.islink(target):
                    raise OSError("cannot restore symlink over directory: %s" % key)
                os.unlink(target)
            os.symlink(state["link"], target)
            return
        if kind == "file":
            self.ensure_parent(key)
            parent = os.path.dirname(target)
            fd, tmp = tempfile.mkstemp(prefix=".agents-kit-", suffix=".tmp", dir=parent or ".")
            try:
                with open(state["backup"], "rb") as source, os.fdopen(fd, "wb") as dest:
                    shutil.copyfileobj(source, dest)
                os.chmod(tmp, int(state.get("mode", 0o644)))
                os.replace(tmp, target)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
            return
        if kind == "directory":
            return
        raise OSError("unsupported snapshot state for %s" % key)

    def rollback(self) -> List[str]:
        errors: List[str] = []
        for key in reversed(self._order):
            try:
                self._restore(key, self._states[key])
            except (OSError, NotImplementedError) as exc:
                errors.append("%s: %s" % (key, exc))
        for directory in reversed(self._created_dirs):
            try:
                if os.path.isdir(directory) and not os.listdir(directory):
                    os.rmdir(directory)
            except OSError:
                pass
        self._cleanup()
        return errors

    def commit(self) -> None:
        self._cleanup()

    def _cleanup(self) -> None:
        self._states = {}
        self._order = []
        self._created_dirs = []
        if self.backup_dir:
            shutil.rmtree(self.backup_dir, ignore_errors=True)
            self.backup_dir = None
