"""Durable transactional multi-file writes/deletes with crash recovery."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from typing import Any, Dict, List, Optional

from .config import LEGACY_TARGETS_RELS
from .fsutil import read_bytes_or_none
from .guard import GuardError, is_forbidden

JOURNAL_REL = ".cache/agents-kit/transaction"
JOURNAL_MANIFEST_REL = JOURNAL_REL + "/journal.json"
JOURNAL_SCHEMA = 1
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_BACKUP_RE = re.compile(r"^backup-[0-9]+\.bin$")
_PROTECTED_DIRS = (".git", ".hg", ".svn")
_PROTECTED_PATHS = (".agents/mcp.local.json", ".agents/kit.local")


def journal_dir(repo: str) -> str:
    return os.path.join(os.path.abspath(repo), *JOURNAL_REL.split("/"))


def journal_manifest_path(repo: str) -> str:
    return os.path.join(os.path.abspath(repo), *JOURNAL_MANIFEST_REL.split("/"))


def _normalize_rel(rel_path: str, label: str = "transaction path") -> str:
    text = str(rel_path).replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    parts = text.split("/") if text else []
    if (
        not text
        or os.path.isabs(text)
        or text == "."
        or ".." in parts
        or any(part in ("", ".") for part in parts)
        or ":" in parts[0]
    ):
        raise GuardError("invalid %s: %s" % (label, rel_path))
    return text


def _reject_protected_path(key: str, label: str = "transaction path") -> None:
    folded = key.casefold()
    if any(part.casefold() in _PROTECTED_DIRS for part in key.split("/")):
        raise GuardError("%s targets protected VCS metadata: %s" % (label, key))
    if folded in _PROTECTED_PATHS:
        raise GuardError("%s targets a protected local-only path: %s" % (label, key))


def _validate_repo_path(repo_abs: str, rel_path: str) -> str:
    key = _normalize_rel(rel_path)
    if key == JOURNAL_REL or key.startswith(JOURNAL_REL + "/"):
        raise GuardError("transaction path collides with journal directory: %s" % key)
    _reject_protected_path(key)
    root_abs = os.path.abspath(repo_abs)
    target_abs = os.path.abspath(os.path.join(root_abs, *key.split("/")))
    try:
        contained = os.path.commonpath([root_abs, target_abs]) == root_abs
    except ValueError:
        contained = False
    if not contained:
        raise GuardError("transaction path escapes root: %s" % rel_path)
    return key


def _fsync_dir(path: str) -> None:
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except (OSError, AttributeError):
        pass
    finally:
        os.close(fd)


def _write_durable(path: str, data: bytes, sync_parent: bool = True) -> None:
    parent = os.path.dirname(path) or "."
    os.makedirs(parent, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".agents-kit-journal-", suffix=".tmp", dir=parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
        if sync_parent:
            _fsync_dir(parent)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _write_backup(path: str, data: bytes) -> None:
    parent = os.path.dirname(path) or "."
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise


def _remove_journal_dir(directory: str) -> None:
    if os.path.islink(directory) or not os.path.lexists(directory):
        return
    if os.path.isdir(directory):
        shutil.rmtree(directory)
    else:
        os.unlink(directory)


def _check_journal_ancestors(repo_abs: str, create: bool = False) -> str:
    parts = JOURNAL_REL.split("/")
    current = repo_abs
    for part in parts:
        current = os.path.join(current, part)
        if os.path.islink(current):
            raise GuardError("refusing to use symlinked transaction journal path: %s" % JOURNAL_REL)
        if os.path.lexists(current) and not os.path.isdir(current):
            raise OSError("transaction journal path is not a directory: %s" % current)
    if create:
        for index in range(1, len(parts) + 1):
            directory = os.path.join(repo_abs, *parts[:index])
            if not os.path.isdir(directory):
                os.mkdir(directory)
    return os.path.join(repo_abs, *parts)


def _validate_journal_data(repo_abs: str, data: Any) -> Dict[str, Any]:
    if not isinstance(data, dict):
        raise OSError("transaction journal must contain a JSON object")
    schema = data.get("schema")
    if not isinstance(schema, int) or isinstance(schema, bool) or schema != JOURNAL_SCHEMA:
        raise OSError("unsupported transaction journal schema: %r" % (schema,))
    txn_id = data.get("transaction_id")
    if not isinstance(txn_id, str) or not txn_id:
        raise OSError("transaction journal transaction_id must be a non-empty string")
    state = data.get("state")
    if state not in ("active", "committed"):
        raise OSError("transaction journal state must be active or committed")
    entries = data.get("entries")
    if not isinstance(entries, list):
        raise OSError("transaction journal entries must be a list")
    seen = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise OSError("transaction journal entry #%d must be an object" % index)
        raw_path = entry.get("path")
        if not isinstance(raw_path, str):
            raise OSError("transaction journal entry #%d path must be a string" % index)
        key = _validate_repo_path(repo_abs, raw_path)
        if key != raw_path.replace("\\", "/"):
            raise OSError("transaction journal entry path is not normalized: %r" % raw_path)
        if key in seen:
            raise OSError("transaction journal has duplicate path: %s" % key)
        seen.add(key)
        kind = entry.get("kind")
        if kind not in ("missing", "file", "symlink", "directory"):
            raise OSError("transaction journal entry %s has unsupported kind: %r" % (key, kind))
        if kind == "file":
            backup = entry.get("backup")
            if not isinstance(backup, str) or not _BACKUP_RE.match(backup):
                raise OSError("transaction journal entry %s has invalid backup name" % key)
            mode = entry.get("mode")
            if not isinstance(mode, int) or isinstance(mode, bool) or mode < 0 or mode > 0o777:
                raise OSError("transaction journal entry %s has invalid mode" % key)
            digest = entry.get("sha256")
            if not isinstance(digest, str) or not _SHA256_RE.match(digest):
                raise OSError("transaction journal entry %s has invalid sha256" % key)
            size = entry.get("size")
            if not isinstance(size, int) or isinstance(size, bool) or size < 0:
                raise OSError("transaction journal entry %s has invalid size" % key)
        elif kind == "symlink":
            if not isinstance(entry.get("link"), str):
                raise OSError("transaction journal entry %s link must be a string" % key)
    created_dirs = data.get("created_dirs", [])
    if not isinstance(created_dirs, list):
        raise OSError("transaction journal created_dirs must be a list")
    seen_dirs = set()
    for raw_dir in created_dirs:
        if not isinstance(raw_dir, str):
            raise OSError("transaction journal created_dirs entries must be strings")
        rel_dir = _normalize_rel(raw_dir, "journal created directory")
        if rel_dir == JOURNAL_REL or rel_dir.startswith(JOURNAL_REL + "/"):
            raise OSError("transaction journal created directory collides with journal path")
        _reject_protected_path(rel_dir, "journal created directory")
        if rel_dir in seen_dirs:
            raise OSError("transaction journal has duplicate created directory: %s" % rel_dir)
        seen_dirs.add(rel_dir)
    directory = _check_journal_ancestors(repo_abs, create=False)
    if state == "active":
        for entry in entries:
            if entry.get("kind") != "file":
                continue
            backup_abs = os.path.join(directory, entry["backup"])
            if os.path.islink(backup_abs) or not os.path.isfile(backup_abs):
                raise OSError("transaction journal backup is missing: %s" % entry["backup"])
            try:
                with open(backup_abs, "rb") as handle:
                    content = handle.read()
            except OSError as exc:
                raise OSError("cannot read transaction journal backup %s: %s" % (entry["backup"], exc))
            if len(content) != entry["size"]:
                raise OSError("transaction journal backup size mismatch: %s" % entry["backup"])
            if hashlib.sha256(content).hexdigest() != entry["sha256"]:
                raise OSError("transaction journal backup hash mismatch: %s" % entry["backup"])
    return data


def load_journal(repo: str) -> Optional[Dict[str, Any]]:
    """Load and validate an existing transaction journal (None when absent)."""
    repo_abs = os.path.abspath(repo)
    manifest = journal_manifest_path(repo_abs)
    if not os.path.lexists(manifest):
        return None
    if os.path.islink(manifest) or not os.path.isfile(manifest):
        raise OSError("transaction journal manifest must be a regular file: %s" % JOURNAL_MANIFEST_REL)
    try:
        with open(manifest, "rb") as handle:
            raw = handle.read()
        data = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise OSError("cannot read transaction journal: %s" % exc)
    try:
        return _validate_journal_data(repo_abs, data)
    except GuardError as exc:
        raise OSError("invalid transaction journal: %s" % exc)


def _validate_parent_chain(repo_abs: str, key: str) -> str:
    target = os.path.join(repo_abs, *key.split("/"))
    parts = key.split("/")[:-1]
    current = repo_abs
    for part in parts:
        current = os.path.join(current, part)
        if os.path.islink(current):
            raise GuardError("refusing to restore through symlink: %s" % key)
        if os.path.lexists(current) and not os.path.isdir(current):
            raise GuardError("refusing to restore under non-directory: %s" % key)
    return target


def _ensure_restore_parent(repo_abs: str, key: str) -> str:
    target = _validate_parent_chain(repo_abs, key)
    parent = os.path.dirname(target)
    missing: List[str] = []
    current = parent
    while current and current != repo_abs and not os.path.isdir(current):
        if os.path.islink(current) or os.path.lexists(current):
            raise GuardError("refusing to restore through non-directory: %s" % key)
        missing.append(current)
        current = os.path.dirname(current)
    for directory in reversed(missing):
        os.mkdir(directory)
    return target


def _restore_file_atomic(target: str, content: bytes, mode: int) -> None:
    parent = os.path.dirname(target) or "."
    fd, tmp = tempfile.mkstemp(prefix=".agents-kit-recover-", suffix=".tmp", dir=parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, int(mode))
        os.replace(tmp, target)
        _fsync_dir(parent)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _restore_journal_entry(repo_abs: str, journal_abs: str, entry: Dict[str, Any]) -> None:
    key = entry["path"]
    kind = entry["kind"]
    if kind == "directory":
        target = _ensure_restore_parent(repo_abs, key)
        if os.path.isdir(target) and not os.path.islink(target):
            return
        if os.path.lexists(target):
            raise OSError("cannot restore directory over non-directory: %s" % key)
        os.mkdir(target)
        return
    target = _validate_parent_chain(repo_abs, key)
    if kind == "missing":
        if os.path.isdir(target) and not os.path.islink(target):
            raise OSError("cannot remove directory restoring missing path: %s" % key)
        if os.path.lexists(target):
            os.unlink(target)
        return
    if kind == "symlink":
        target = _ensure_restore_parent(repo_abs, key)
        if os.path.lexists(target):
            if os.path.isdir(target) and not os.path.islink(target):
                raise OSError("cannot restore symlink over directory: %s" % key)
            os.unlink(target)
        os.symlink(entry["link"], target)
        return
    if kind == "file":
        backup_abs = os.path.join(journal_abs, entry["backup"])
        try:
            with open(backup_abs, "rb") as handle:
                content = handle.read()
        except OSError as exc:
            raise OSError("cannot read backup for %s: %s" % (key, exc))
        if hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise OSError("backup hash mismatch for %s" % key)
        target = _ensure_restore_parent(repo_abs, key)
        _restore_file_atomic(target, content, int(entry["mode"]))
        return
    raise OSError("unsupported journal entry kind for %s" % key)


def _recovery_forbidden_paths(repo_abs: str) -> List[str]:
    """Read valid project forbidden_paths for defense-in-depth recovery checks."""
    for rel in LEGACY_TARGETS_RELS:
        path = os.path.join(repo_abs, *rel.split("/"))
        if not os.path.isfile(path) or os.path.islink(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, UnicodeDecodeError, ValueError):
            return []
        if not isinstance(data, dict):
            return []
        raw = data.get("forbidden_paths") or []
        if isinstance(raw, list) and all(isinstance(item, str) for item in raw):
            return list(raw)
        return []
    return []


def _validate_recovery_paths(repo_abs: str, entries: List[Dict[str, Any]], created_dirs: List[str]) -> None:
    forbidden = _recovery_forbidden_paths(repo_abs)
    for entry in entries:
        key = str(entry.get("path") or "")
        if is_forbidden(key, forbidden):
            raise GuardError("transaction journal targets forbidden path: %s" % key)
    for rel_dir in created_dirs:
        if is_forbidden(str(rel_dir), forbidden):
            raise GuardError("transaction journal targets forbidden directory: %s" % rel_dir)


def recover_transaction(repo: str, write: bool = False) -> Dict[str, Any]:
    """Inspect or restore a pending durable transaction journal."""
    repo_abs = os.path.abspath(repo)
    manifest = journal_manifest_path(repo_abs)
    directory = journal_dir(repo_abs)
    _check_journal_ancestors(repo_abs, create=False)
    result: Dict[str, Any] = {
        "schema": JOURNAL_SCHEMA,
        "repo": repo_abs,
        "journal_path": JOURNAL_MANIFEST_REL,
        "present": False,
        "write": bool(write),
        "ok": True,
        "transaction_id": "",
        "state": "",
        "entries": [],
        "created_dirs": [],
        "would_restore": [],
        "would_remove_dirs": [],
        "restored": [],
        "removed_dirs": [],
        "cleaned": False,
        "orphan_cleaned": False,
        "would_clean_orphan": False,
    }
    if not os.path.lexists(manifest):
        if os.path.isdir(directory) and not os.path.islink(directory):
            result["would_clean_orphan"] = True
            if write:
                _remove_journal_dir(directory)
                result["orphan_cleaned"] = True
        result["ok"] = True
        return result
    data = load_journal(repo_abs)
    if data is None:
        raise OSError("transaction journal manifest is missing")
    state = str(data["state"])
    entries = list(data.get("entries") or [])
    created_dirs = list(data.get("created_dirs") or [])
    _validate_recovery_paths(repo_abs, entries, created_dirs)
    result["present"] = True
    result["transaction_id"] = str(data["transaction_id"])
    result["state"] = state
    result["entries"] = [
        {
            "path": str(entry["path"]),
            "kind": str(entry["kind"]),
            "action": (
                "cleanup"
                if state == "committed"
                else ("remove" if entry["kind"] == "missing" else "restore")
            ),
        }
        for entry in entries
    ]
    result["created_dirs"] = [str(item) for item in created_dirs]
    if state == "committed":
        result["would_cleanup"] = True
        if write:
            if os.path.lexists(directory):
                _remove_journal_dir(directory)
            result["cleaned"] = True
        return result
    result["would_restore"] = [
        str(entry["path"]) for entry in entries if entry["kind"] != "directory"
    ]
    result["would_remove_dirs"] = [str(item) for item in created_dirs]
    if not write:
        return result
    errors: List[str] = []
    restored: List[str] = []
    for entry in reversed(entries):
        try:
            _restore_journal_entry(repo_abs, directory, entry)
        except (OSError, GuardError) as exc:
            errors.append("%s: %s" % (entry.get("path", "?"), exc))
        else:
            if entry.get("kind") != "directory":
                restored.append(str(entry["path"]))
    removed_dirs: List[str] = []
    for rel_dir in reversed(created_dirs):
        full = os.path.join(repo_abs, *str(rel_dir).split("/"))
        try:
            if os.path.isdir(full) and not os.path.islink(full) and not os.listdir(full):
                os.rmdir(full)
                removed_dirs.append(str(rel_dir))
        except OSError as exc:
            errors.append("%s: %s" % (rel_dir, exc))
    if errors:
        raise OSError("transaction recovery incomplete: %s" % "; ".join(errors))
    try:
        _remove_journal_dir(directory)
    except OSError as exc:
        raise OSError("cannot remove transaction journal: %s" % exc)
    result["restored"] = list(reversed(restored))
    result["removed_dirs"] = list(reversed(removed_dirs))
    result["cleaned"] = True
    return result


class ApplyTransaction:
    """Write-ahead snapshot journal plus rollback on caught failures.

    Original targets are copied into a repo-local durable journal
    (``.cache/agents-kit/transaction``) and the manifest is fsynced before the
    first mutation. Normal commit marks the manifest committed and removes the
    journal; caught failures roll back immediately; process death leaves an
    active journal that ``agents-kit recover --write`` can restore.
    """

    def __init__(self, repo: str):
        self.repo = os.path.abspath(repo)
        self.backup_dir: Optional[str] = None
        self._manifest = journal_manifest_path(self.repo)
        self._journal_dir = journal_dir(self.repo)
        self._states: Dict[str, Dict[str, Any]] = {}
        self._order: List[str] = []
        self._created_dirs: List[str] = []
        self._created_dirs_set = set()
        self._backup_seq = 0
        self._txn_id = ""
        self._journal_active = False
        if os.path.lexists(self._manifest):
            raise OSError(
                "unfinished transaction journal found at %s; run agents-kit recover --write"
                % JOURNAL_MANIFEST_REL
            )

    def _key(self, rel_path: str) -> str:
        return _validate_repo_path(self.repo, rel_path)

    def _target(self, key: str) -> str:
        return os.path.join(self.repo, *key.split("/"))

    def _backup_abs(self, name: str) -> str:
        return os.path.join(self._journal_dir, name)

    def _journal_data(self) -> Dict[str, Any]:
        return {
            "schema": JOURNAL_SCHEMA,
            "transaction_id": self._txn_id,
            "state": "active",
            "entries": [self._states[key] for key in self._order],
            "created_dirs": list(self._created_dirs),
        }

    def _write_manifest(self, data: Dict[str, Any]) -> None:
        payload = (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
        _write_durable(self._manifest, payload)

    def _ensure_journal(self) -> None:
        if self._journal_active:
            return
        if os.path.lexists(self._manifest):
            raise OSError(
                "unfinished transaction journal found at %s; run agents-kit recover --write"
                % JOURNAL_MANIFEST_REL
            )
        self._journal_dir = _check_journal_ancestors(self.repo, create=False)
        if os.path.lexists(self._journal_dir):
            raise OSError(
                "orphan transaction journal directory found at %s; run agents-kit recover --write"
                % JOURNAL_REL
            )
        parent = os.path.dirname(self._journal_dir)
        if os.path.lexists(parent) and (os.path.islink(parent) or not os.path.isdir(parent)):
            raise OSError(
                "transaction journal parent is not a directory: %s" % parent
            )
        os.makedirs(parent, exist_ok=True)
        try:
            os.mkdir(self._journal_dir)
        except FileExistsError:
            raise OSError(
                "orphan transaction journal directory found at %s; run agents-kit recover --write"
                % JOURNAL_REL
            )
        self._txn_id = os.urandom(8).hex()
        self._backup_seq = 0
        self._journal_active = True
        try:
            self._write_manifest(self._journal_data())
        except BaseException:
            self._journal_active = False
            self._txn_id = ""
            try:
                _remove_journal_dir(self._journal_dir)
            except OSError:
                pass
            raise

    def _capture_state(self, key: str, sync_backup_dir: bool = True) -> Dict[str, Any]:
        target = self._target(key)
        if os.path.islink(target):
            return {"path": key, "kind": "symlink", "link": os.readlink(target)}
        if os.path.isfile(target):
            try:
                with open(target, "rb") as handle:
                    content = handle.read()
                mode = os.stat(target).st_mode & 0o777
            except OSError as exc:
                raise OSError("cannot snapshot %s: %s" % (key, exc))
            backup = "backup-%d.bin" % self._backup_seq
            self._backup_seq += 1
            backup_abs = self._backup_abs(backup)
            _write_backup(backup_abs, content)
            if sync_backup_dir:
                _fsync_dir(self._journal_dir)
            return {
                "path": key,
                "kind": "file",
                "backup": backup,
                "mode": mode,
                "sha256": hashlib.sha256(content).hexdigest(),
                "size": len(content),
            }
        if os.path.isdir(target):
            return {"path": key, "kind": "directory"}
        if os.path.lexists(target):
            raise OSError("unsupported transaction target (not a regular file, symlink or directory): %s" % key)
        return {"path": key, "kind": "missing"}

    def _missing_parents(self, key: str) -> List[str]:
        parts = key.split("/")[:-1]
        current = self.repo
        missing: List[str] = []
        for index, part in enumerate(parts):
            current = os.path.join(current, part)
            rel_dir = "/".join(parts[: index + 1])
            if os.path.islink(current):
                raise GuardError("refusing to write through symlink: %s" % key)
            if os.path.lexists(current) and not os.path.isdir(current):
                raise GuardError("refusing to write under non-directory: %s" % key)
            if not os.path.isdir(current):
                missing.append(rel_dir)
        return missing

    def _prepare_new_entries(self, keys: List[str]) -> None:
        new_keys = [key for key in keys if key not in self._states]
        if not new_keys:
            return
        self._ensure_journal()
        had_entries = bool(self._order)
        new_states: List[Dict[str, Any]] = []
        backup_paths: List[str] = []
        new_dirs: List[str] = []
        try:
            for key in new_keys:
                state = self._capture_state(key, sync_backup_dir=False)
                new_states.append(state)
                if state["kind"] == "file":
                    backup_paths.append(self._backup_abs(state["backup"]))
                for rel_dir in self._missing_parents(key):
                    if rel_dir not in self._created_dirs_set and rel_dir not in new_dirs:
                        new_dirs.append(rel_dir)
            temp_order = list(self._order) + new_keys
            temp_states = dict(self._states)
            for state in new_states:
                temp_states[state["path"]] = state
            data = {
                "schema": JOURNAL_SCHEMA,
                "transaction_id": self._txn_id,
                "state": "active",
                "entries": [temp_states[key] for key in temp_order],
                "created_dirs": list(self._created_dirs) + new_dirs,
            }
            if backup_paths:
                _fsync_dir(self._journal_dir)
            self._write_manifest(data)
        except BaseException:
            for backup_abs in backup_paths:
                try:
                    os.unlink(backup_abs)
                except OSError:
                    pass
            if not had_entries:
                try:
                    _remove_journal_dir(self._journal_dir)
                except OSError:
                    pass
                self._journal_active = False
                self._txn_id = ""
                self._backup_seq = 0
            raise
        for state in new_states:
            self._states[state["path"]] = state
        self._order.extend(new_keys)
        for rel_dir in new_dirs:
            self._created_dirs.append(rel_dir)
            self._created_dirs_set.add(rel_dir)

    def prepare(self, rel_paths: List[str]) -> None:
        """Durably snapshot all paths before the first mutation."""
        keys: List[str] = []
        for rel_path in rel_paths:
            key = self._key(rel_path)
            if key not in self._states and key not in keys:
                keys.append(key)
        if keys:
            self._prepare_new_entries(keys)

    def snapshot(self, rel_path: str) -> None:
        key = self._key(rel_path)
        if key in self._states:
            return
        self._prepare_new_entries([key])

    def ensure_parent(self, rel_path: str) -> None:
        key = self._key(rel_path)
        missing = self._missing_parents(key)
        for rel_dir in missing:
            if rel_dir not in self._created_dirs_set:
                self._ensure_journal()
                data = self._journal_data()
                data["created_dirs"] = list(self._created_dirs) + [rel_dir]
                self._write_manifest(data)
                self._created_dirs.append(rel_dir)
                self._created_dirs_set.add(rel_dir)
            full = os.path.join(self.repo, *rel_dir.split("/"))
            if not os.path.isdir(full):
                os.mkdir(full)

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
        prefix = ".agents-kit-%s-" % (self._txn_id or "txn")
        fd, tmp = tempfile.mkstemp(prefix=prefix, suffix=".tmp", dir=parent or ".")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(tmp, final_mode)
            os.replace(tmp, target)
            _fsync_dir(parent or ".")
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
            _fsync_dir(os.path.dirname(target) or ".")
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
            _fsync_dir(os.path.dirname(target) or ".")

    def delete_tree(self, rel_path: str) -> List[str]:
        """Snapshot and remove a directory tree without following symlinks."""
        key = self._key(rel_path)
        target = self._target(key)
        if os.path.islink(target) or not os.path.isdir(target):
            raise GuardError("refusing to delete non-directory tree: %s" % key)
        dirs: List[str] = [key]
        files: List[str] = []

        def _walk(directory: str, rel: str) -> None:
            try:
                entries = sorted(os.scandir(directory), key=lambda item: item.name)
            except OSError as exc:
                raise OSError("cannot read directory %s: %s" % (rel, exc))
            for entry in entries:
                child_rel = rel + "/" + entry.name
                if entry.is_symlink():
                    files.append(child_rel)
                elif entry.is_dir(follow_symlinks=False):
                    dirs.append(child_rel)
                    _walk(entry.path, child_rel)
                elif entry.is_file(follow_symlinks=False):
                    files.append(child_rel)
                else:
                    raise GuardError("refusing to delete unsupported entry: %s" % child_rel)

        _walk(target, key)
        removed_files: List[str] = []
        for child_rel in files:
            self.delete(child_rel)
            removed_files.append(child_rel)
        for dir_rel in reversed(dirs):
            full = self._target(dir_rel)
            self.snapshot(dir_rel)
            try:
                os.rmdir(full)
            except OSError as exc:
                raise OSError("cannot remove directory %s: %s" % (dir_rel, exc))
            _fsync_dir(os.path.dirname(full) or ".")
        return removed_files

    def _restore(self, key: str, state: Dict[str, Any]) -> None:
        target = self._target(key)
        kind = state.get("kind")
        if kind == "missing":
            if os.path.islink(target) or os.path.isfile(target):
                os.unlink(target)
            elif os.path.lexists(target):
                raise OSError("cannot restore missing path over non-file: %s" % key)
            return
        if kind == "symlink":
            if os.path.islink(target) and os.readlink(target) == state["link"]:
                return
            self.ensure_parent(key)
            if os.path.lexists(target):
                if os.path.isdir(target) and not os.path.islink(target):
                    raise OSError("cannot restore symlink over directory: %s" % key)
                os.unlink(target)
            os.symlink(state["link"], target)
            return
        if kind == "file":
            backup_abs = self._backup_abs(state["backup"])
            try:
                with open(backup_abs, "rb") as handle:
                    content = handle.read()
            except OSError as exc:
                raise OSError("cannot read transaction backup for %s: %s" % (key, exc))
            mode = int(state.get("mode", 0o644))
            if os.path.isfile(target) and not os.path.islink(target):
                try:
                    current = read_bytes_or_none(target)
                    current_mode = os.stat(target).st_mode & 0o777
                except OSError:
                    current = None
                    current_mode = -1
                if current == content and current_mode == (mode & 0o777):
                    return
            self.ensure_parent(key)
            _restore_file_atomic(target, content, mode)
            return
        if kind == "directory":
            if os.path.isdir(target) and not os.path.islink(target):
                return
            self.ensure_parent(key)
            if os.path.lexists(target):
                raise OSError("cannot restore directory over non-directory: %s" % key)
            os.mkdir(target)
            return
        raise OSError("unsupported snapshot state for %s" % key)

    def rollback(self) -> List[str]:
        errors: List[str] = []
        for key in reversed(self._order):
            try:
                self._restore(key, self._states[key])
            except (OSError, GuardError, NotImplementedError) as exc:
                errors.append("%s: %s" % (key, exc))
        for rel_dir in reversed(self._created_dirs):
            full = os.path.join(self.repo, *rel_dir.split("/"))
            try:
                if os.path.isdir(full) and not os.path.islink(full) and not os.listdir(full):
                    os.rmdir(full)
            except OSError:
                pass
        if errors:
            # Keep journal/backups intact so recovery can retry.
            return errors
        if self._journal_active and os.path.lexists(self._journal_dir):
            try:
                _remove_journal_dir(self._journal_dir)
            except OSError as exc:
                errors.append("journal: %s" % exc)
        if not errors:
            self._reset()
        return errors

    def commit(self) -> None:
        if not self._journal_active:
            self._reset()
            return
        data = self._journal_data()
        data["state"] = "committed"
        try:
            self._write_manifest(data)
        except OSError:
            # Keep the active journal intact so recovery can restore the
            # transaction; never report success or delete the journal.
            raise
        try:
            _remove_journal_dir(self._journal_dir)
        except OSError:
            # The committed manifest is durable; a leftover journal can be
            # cleaned by recover --write on the next explicit run.
            pass
        self._reset()

    def _reset(self) -> None:
        self._states = {}
        self._order = []
        self._created_dirs = []
        self._created_dirs_set = set()
        self._backup_seq = 0
        self._txn_id = ""
        self._journal_active = False
