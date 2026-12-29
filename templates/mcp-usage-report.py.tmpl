#!/usr/bin/env python3
"""Read-only advisory MCP usage report for local OpenCode session data.

Standalone Python 3.8+ standard-library script; never imports agents_kit.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.parse
from typing import Any, Dict, Iterable, List, Optional, Tuple

SCHEMA_VERSION = 1
DEFAULT_MAX_DB_BYTES = 2 * 1024 * 1024 * 1024
DEFAULT_MAX_WAL_BYTES = 512 * 1024 * 1024
DEFAULT_MAX_ROWS = 1000000
DEFAULT_MAX_VALUE_BYTES = 1024 * 1024
DEFAULT_TIMEOUT_SECONDS = 60
DEFAULT_SINCE = "7d"
TEMP_PREFIX = "agents-kit-mcp-report-"
REPORT_SOURCE_NAME = "sqlite-snapshot"
ABSENT_SHA256 = "ABSENT"
ALLOWED_REASON_CODES = {
    "MCP_PROVIDER_MISSING",
    "MCP_LAUNCHER_MISSING",
    "MCP_PIXI_MANIFEST_MISSING",
    "MCP_PIXI_TASK_MISSING",
    "MCP_UNKNOWN_SERVER",
    "MCP_INELIGIBLE",
}

# Test seam: replaceable in tests to simulate low disk space.
disk_usage = shutil.disk_usage


class ReportError(Exception):
    def __init__(self, code: str, message: str, exit_code: int = 2):
        Exception.__init__(self, message)
        self.code = code
        self.message = message
        self.exit_code = exit_code


class UsageSource:
    name = ""

    def collect(self, args: Any, config: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError


class SqliteSnapshotSource(UsageSource):
    name = REPORT_SOURCE_NAME

    def collect(self, args: Any, config: Dict[str, Any]) -> Dict[str, Any]:
        return _collect_sqlite(args, config)


# Static allowlist registry; never dynamically import adapters or run commands.
USAGE_SOURCES: Dict[str, Any] = {REPORT_SOURCE_NAME: SqliteSnapshotSource}


def _sanitize_text(value: Any, max_len: int = 300) -> str:
    text = str(value)
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text)
    text = re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", text)
    text = " ".join(text.split())
    home = os.path.expanduser("~")
    if home and home != "~" and home in text:
        text = text.replace(home, "~")
    if len(text) > max_len:
        text = text[: max(0, max_len - 3)].rstrip() + "..."
    return text


def _redact_path(path: Optional[str]) -> str:
    if not path:
        return "-"
    return _sanitize_text(path)


def _parse_bytes(value: Any, label: str) -> int:
    if value is None:
        raise ReportError("USAGE_INVALID", "missing %s" % label)
    text = str(value).strip().upper()
    match = re.match(r"^(\d+)([KMGT]?)I?B?$", text)
    if not match:
        raise ReportError("USAGE_INVALID", "invalid %s value" % label)
    number = int(match.group(1))
    if number <= 0:
        raise ReportError("USAGE_INVALID", "invalid %s value" % label)
    suffix = match.group(2)
    factor = {"": 1, "K": 1024, "M": 1024 ** 2, "G": 1024 ** 3, "T": 1024 ** 4}[suffix]
    return number * factor


def _parse_positive_int(value: Any, label: str) -> int:
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        raise ReportError("USAGE_INVALID", "invalid %s value" % label)
    if number <= 0:
        raise ReportError("USAGE_INVALID", "invalid %s value" % label)
    return number


def _parse_duration_seconds(value: str) -> int:
    text = str(value or "").strip().lower()
    match = re.match(r"^(\d+)([smhd])$", text)
    if not match:
        raise ReportError("USAGE_INVALID", "invalid --since duration")
    number = int(match.group(1))
    if number <= 0:
        raise ReportError("USAGE_INVALID", "invalid --since duration")
    unit = {"s": 1, "m": 60, "h": 3600, "d": 86400}[match.group(2)]
    return number * unit


def _parse_iso8601_utc(value: str, label: str = "--now") -> _dt.datetime:
    text = str(value or "").strip()
    if not text:
        raise ReportError("USAGE_INVALID", "invalid %s timestamp" % label)
    if text.endswith("Z") or text.endswith("z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = _dt.datetime.fromisoformat(text)
    except ValueError:
        raise ReportError("USAGE_INVALID", "invalid %s timestamp" % label)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=_dt.timezone.utc)
    return parsed.astimezone(_dt.timezone.utc)


def _format_iso(value: _dt.datetime) -> str:
    return value.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _iso_from_timestamp(value: Any) -> Optional[str]:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number <= 0:
        return None
    # OpenCode stores epoch milliseconds; tolerate seconds in older/synthetic data.
    if number > 100000000000:
        number = number / 1000.0
    try:
        dt = _dt.datetime.fromtimestamp(number, tz=_dt.timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None
    return _format_iso(dt)


def normalize_path_for_scope(path: str, platform: Optional[str] = None) -> str:
    """Normalize a path for project-scope matching; platform testable on POSIX."""
    text = str(path or "").replace("\\", "/")
    text = re.sub(r"/+", "/", text)
    if len(text) > 1:
        text = text.rstrip("/")
    if platform is None:
        platform = "windows" if os.name == "nt" else "posix"
    if platform == "windows":
        text = text.lower()
    return text


def _path_in_scope(session_dir: str, repo: str) -> bool:
    if not session_dir or not repo:
        return False
    s = normalize_path_for_scope(os.path.realpath(session_dir))
    r = normalize_path_for_scope(os.path.realpath(repo))
    if s == r:
        return True
    return s.startswith(r.rstrip("/") + "/")


def _resolve_data_dir(env: Dict[str, str]) -> str:
    if os.name == "nt":
        home = env.get("USERPROFILE") or env.get("HOME") or os.path.expanduser("~")
        return os.path.join(home, ".local", "share", "opencode")
    xdg = env.get("XDG_DATA_HOME")
    if xdg:
        return os.path.join(xdg, "opencode")
    home = env.get("HOME") or os.path.expanduser("~")
    return os.path.join(home, ".local", "share", "opencode")


def _discover_via_opencode() -> str:
    try:
        proc = subprocess.run(
            ["opencode", "debug", "paths", "db"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except Exception:
        raise ReportError("DB_DISCOVERY_FAILED", "opencode path discovery failed")
    lines = [line.strip() for line in (proc.stdout or "").splitlines() if line.strip()]
    if proc.returncode != 0 or len(lines) != 1:
        raise ReportError("DB_DISCOVERY_FAILED", "opencode path discovery returned invalid output")
    return lines[0]


def _resolve_db_path(args: Any, env: Dict[str, str]) -> str:
    raw: Optional[str] = None
    if args.db:
        raw = str(args.db)
    elif env.get("OPENCODE_DB"):
        raw = env.get("OPENCODE_DB")
        if raw.strip() == ":memory:":
            raise ReportError("DB_UNSUPPORTED", "in-memory OpenCode database is not readable")
        if not os.path.isabs(raw):
            raw = os.path.join(_resolve_data_dir(env), raw)
    elif args.discover_db_via_opencode:
        raw = _discover_via_opencode()
    else:
        raw = os.path.join(_resolve_data_dir(env), "opencode.db")
    if not raw:
        raise ReportError("DB_NOT_FOUND", "OpenCode database path could not be resolved")
    if raw.strip() == ":memory:":
        raise ReportError("DB_UNSUPPORTED", "in-memory OpenCode database is not readable")
    return raw


def _validate_db_path(path: str, max_db: int, max_wal: int) -> Tuple[str, List[Tuple[str, str]]]:
    if not os.path.exists(path):
        raise ReportError("DB_NOT_FOUND", "OpenCode database was not found")
    canonical = os.path.realpath(path)
    if not os.path.isfile(canonical):
        raise ReportError("DB_INVALID", "OpenCode database path is not a regular file")
    try:
        size = os.path.getsize(canonical)
    except OSError:
        raise ReportError("DB_UNREADABLE", "OpenCode database cannot be read")
    if size > max_db:
        raise ReportError("DB_TOO_LARGE", "OpenCode database exceeds configured size bound")
    sidecars: List[Tuple[str, str]] = []
    for suffix, cap in (("-wal", max_wal), ("-shm", max_wal), ("-journal", max_wal)):
        sidecar = canonical + suffix
        if not os.path.exists(sidecar):
            continue
        real = os.path.realpath(sidecar)
        if not os.path.isfile(real):
            raise ReportError("DB_INVALID", "OpenCode database sidecar is not a regular file")
        try:
            ssize = os.path.getsize(real)
        except OSError:
            raise ReportError("DB_UNREADABLE", "OpenCode database sidecar cannot be read")
        if ssize > cap:
            raise ReportError("DB_TOO_LARGE", "OpenCode database sidecar exceeds configured size bound")
        sidecars.append((suffix, real))
    return canonical, sidecars


def _snapshot_backup(db_path: str, temp_dir: str, args: Any) -> str:
    snap = os.path.join(temp_dir, "snapshot.db")
    quoted = urllib.parse.quote(db_path.replace("\\", "/"), safe="/:")
    uri = "file:%s?mode=ro" % quoted
    source = None
    dest = None
    deadline = time.time() + float(args.timeout_seconds)

    def _progress(_status: int, _remaining: int, _total: int) -> None:
        if time.time() > deadline:
            raise ReportError("TIMEOUT", "usage report exceeded configured timeout")

    try:
        source = sqlite3.connect(uri, uri=True, timeout=max(1.0, float(args.timeout_seconds)))
        source.execute("PRAGMA busy_timeout=%d" % int(max(1000, args.timeout_seconds * 1000)))
        dest = sqlite3.connect(snap)
        source.backup(dest, progress=_progress)
        dest.commit()
    except ReportError:
        raise
    except sqlite3.Error:
        raise ReportError("SNAPSHOT_FAILED", "could not create a consistent OpenCode database snapshot")
    finally:
        try:
            if dest is not None:
                dest.close()
        except sqlite3.Error:
            pass
        try:
            if source is not None:
                source.close()
        except sqlite3.Error:
            pass
    try:
        os.chmod(snap, 0o600)
    except OSError:
        pass
    return snap


def _snapshot_quiesced_copy(db_path: str, temp_dir: str, args: Any) -> str:
    wal = db_path + "-wal"
    shm = db_path + "-shm"
    journal = db_path + "-journal"
    has_wal = os.path.isfile(wal) and os.path.getsize(wal) > 0
    has_shm = os.path.isfile(shm) and os.path.getsize(shm) > 0
    has_journal = os.path.isfile(journal) and os.path.getsize(journal) > 0
    if has_journal and not args.quiesce_confirm:
        raise ReportError(
            "SNAPSHOT_SOURCE_HOT_JOURNAL",
            "quiesced-copy requires a quiescent database (hot journal present); close OpenCode or use --snapshot-mode backup",
        )
    if (has_wal or has_shm) and not args.quiesce_confirm:
        raise ReportError(
            "SNAPSHOT_SOURCE_ACTIVE_WAL",
            "quiesced-copy requires a quiescent database (WAL/SHM present); close OpenCode or use --snapshot-mode backup",
        )
    snap = os.path.join(temp_dir, "snapshot.db")
    try:
        shutil.copyfile(db_path, snap)
        if has_wal:
            shutil.copyfile(wal, snap + "-wal")
        if has_journal:
            shutil.copyfile(journal, snap + "-journal")
    except OSError:
        raise ReportError("SNAPSHOT_FAILED", "could not copy OpenCode database files")
    for sidecar in (snap, snap + "-wal", snap + "-journal"):
        if os.path.isfile(sidecar):
            try:
                os.chmod(sidecar, 0o600)
            except OSError:
                pass
    # Open/recover the private copy only; never open the host path.
    conn = None
    try:
        conn = sqlite3.connect(snap)
        conn.execute("PRAGMA quick_check").fetchone()
    except sqlite3.Error:
        raise ReportError("SNAPSHOT_INVALID", "copied OpenCode snapshot failed validation")
    finally:
        if conn is not None:
            conn.close()
    return snap


def _preflight_space(temp_dir: str, db_path: str, max_db: int, max_wal: Optional[int] = None) -> None:
    try:
        free = int(disk_usage(temp_dir).free)
    except Exception:
        raise ReportError("DISK_SPACE_CHECK_FAILED", "could not check temporary disk space")
    try:
        size = os.path.getsize(db_path)
    except OSError:
        size = 0
    sidecar_total = 0
    for suffix in ("-wal", "-shm", "-journal"):
        try:
            sidecar_total += os.path.getsize(db_path + suffix)
        except OSError:
            pass
    needed = min(max_db, max(size, 1)) + sidecar_total + 16 * 1024 * 1024
    if free < needed:
        raise ReportError("INSUFFICIENT_DISK_SPACE", "insufficient temporary disk space for snapshot")


def _sweep_stale_temp(max_age_seconds: float = 24 * 3600) -> None:
    base = tempfile.gettempdir()
    cutoff = time.time() - max_age_seconds
    try:
        names = os.listdir(base)
    except OSError:
        return
    for name in names:
        if not name.startswith(TEMP_PREFIX):
            continue
        path = os.path.join(base, name)
        try:
            if os.path.islink(path) or not os.path.isdir(path):
                continue
            if os.path.getmtime(path) < cutoff:
                shutil.rmtree(path, ignore_errors=True)
        except OSError:
            continue


def _load_stamp(repo: str, target_root: str, source_dir: Optional[str], targets: Optional[str]) -> Tuple[Dict[str, Any], Dict[str, str]]:
    stamp_path = os.path.join(target_root, ".cache", "agents-kit", "mcp-sync.json")
    if not os.path.isfile(stamp_path):
        raise ReportError("CONFIG_MISSING", "MCP sync freshness stamp is missing; run sync")
    try:
        with open(stamp_path, encoding="utf-8") as handle:
            stamp = json.load(handle)
    except (OSError, ValueError):
        raise ReportError("CONFIG_UNVALIDATED", "MCP sync freshness stamp is invalid")
    if not isinstance(stamp, dict) or stamp.get("schema") != 1:
        raise ReportError("CONFIG_UNVALIDATED", "MCP sync freshness stamp schema is unsupported")
    output = os.path.join(target_root, ".mcp.json")
    if not os.path.isfile(output):
        raise ReportError("CONFIG_MISSING", "generated .mcp.json is missing; run sync")
    try:
        import hashlib

        with open(output, "rb") as handle:
            digest = hashlib.sha256(handle.read()).hexdigest()
    except OSError:
        raise ReportError("CONFIG_UNVALIDATED", "generated .mcp.json cannot be read")
    if digest != stamp.get("output_sha256"):
        raise ReportError("CONFIG_STALE", "generated .mcp.json does not match the freshness stamp; run sync")
    roots: Dict[str, Optional[str]] = {
        "repo": os.path.abspath(repo),
        "target_root": os.path.abspath(target_root),
        "source_dir": None,
        "targets_dir": None,
    }
    if source_dir:
        roots["source_dir"] = os.path.abspath(source_dir if os.path.isabs(source_dir) else os.path.join(repo, source_dir))
    if targets:
        tpath = os.path.abspath(targets if os.path.isabs(targets) else os.path.join(repo, targets))
        roots["targets_dir"] = os.path.dirname(tpath)
    sources = stamp.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ReportError("CONFIG_UNVALIDATED", "MCP sync stamp sources are invalid")
    import hashlib

    for item in sources:
        if not isinstance(item, dict):
            raise ReportError("CONFIG_UNVALIDATED", "MCP sync stamp source entry is invalid")
        root_kind = str(item.get("root") or "")
        rel = str(item.get("path") or "")
        expected = str(item.get("sha256") or "")
        if root_kind not in roots:
            raise ReportError("CONFIG_UNVALIDATED", "MCP sync stamp source root is invalid")
        root = roots.get(root_kind)
        if not root:
            raise ReportError("CONFIG_UNVALIDATED", "P-mode root flag is required to validate the freshness stamp")
        parts = rel.replace("\\", "/").split("/")
        if not rel or rel.startswith("/") or any(part in ("", ".", "..") for part in parts) or ":" in parts[0]:
            raise ReportError("CONFIG_UNVALIDATED", "MCP sync stamp source path is unsafe")
        candidate = os.path.realpath(os.path.join(root, *parts))
        try:
            contained = os.path.commonpath([os.path.realpath(root), candidate]) == os.path.realpath(root)
        except ValueError:
            contained = False
        if not contained:
            raise ReportError("CONFIG_STALE", "recorded MCP source is missing or escapes its root")
        if expected == ABSENT_SHA256:
            if os.path.lexists(candidate):
                raise ReportError("CONFIG_STALE", "recorded absent MCP source now exists; run sync")
            continue
        if not os.path.isfile(candidate):
            raise ReportError("CONFIG_STALE", "recorded MCP source is missing or escapes its root")
        try:
            with open(candidate, "rb") as handle:
                actual = hashlib.sha256(handle.read()).hexdigest()
        except OSError:
            raise ReportError("CONFIG_UNVALIDATED", "recorded MCP source cannot be read")
        if actual != expected:
            raise ReportError("CONFIG_STALE", "recorded MCP source changed since sync; run sync")
    return stamp, roots


def _enabled_servers(target_root: str, stamp: Dict[str, Any]) -> Tuple[List[str], Dict[str, Dict[str, Any]]]:
    path = os.path.join(target_root, ".mcp.json")
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        raise ReportError("CONFIG_UNVALIDATED", "generated .mcp.json is invalid")
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(servers, dict):
        raise ReportError("CONFIG_UNVALIDATED", "generated .mcp.json has no mcpServers object")
    names = sorted(str(name) for name in servers.keys())
    eligibility = stamp.get("eligibility")
    if not isinstance(eligibility, dict):
        raise ReportError("CONFIG_UNVALIDATED", "MCP sync stamp eligibility is invalid")
    result: Dict[str, Dict[str, Any]] = {}
    for name in names:
        item = eligibility.get(name)
        if not isinstance(item, dict) or not isinstance(item.get("eligible"), bool):
            raise ReportError("CONFIG_UNVALIDATED", "MCP sync stamp eligibility is missing a server entry")
        reason = item.get("reason")
        if reason is not None and (not isinstance(reason, str) or reason not in ALLOWED_REASON_CODES):
            raise ReportError("CONFIG_UNVALIDATED", "MCP sync stamp eligibility reason is invalid")
        result[name] = {"eligible": bool(item.get("eligible")), "reason": reason}
    return names, result


def _derived_memory_names(roots: Dict[str, Optional[str]], stamp: Dict[str, Any]) -> List[str]:
    import hashlib

    names: List[str] = []
    for item in stamp.get("sources") or []:
        if not isinstance(item, dict):
            continue
        rel = str(item.get("path") or "")
        if item.get("sha256") == ABSENT_SHA256:
            continue
        root = roots.get(str(item.get("root") or ""))
        if not root:
            continue
        candidate = os.path.join(root, *rel.split("/"))
        if not os.path.isfile(candidate):
            continue
        try:
            with open(candidate, "rb") as handle:
                raw = handle.read()
            if hashlib.sha256(raw).hexdigest() != item.get("sha256"):
                continue
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict) or "memory" not in data:
            continue
        memory = data.get("memory")
        backend = None
        mcp_server = None
        if isinstance(memory, str):
            backend = memory
        elif isinstance(memory, dict):
            backend = memory.get("backend")
            mcp_server = memory.get("mcp_server")
        if backend in ("basic-memory", "reme", "sqlite-fts5"):
            names.append(str(mcp_server or ("local-memory-" + str(backend))))
        elif mcp_server:
            names.append(str(mcp_server))
    return sorted(set(names))


def _schema_tables(conn: sqlite3.Connection) -> Dict[str, List[str]]:
    tables: Dict[str, List[str]] = {}
    try:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    except sqlite3.Error:
        raise ReportError("SCHEMA_UNSUPPORTED", "could not inspect OpenCode database schema")
    for (name,) in rows:
        try:
            cols = conn.execute("PRAGMA table_info(%s)" % _quote_ident(name)).fetchall()
        except sqlite3.Error:
            continue
        tables[str(name)] = [str(col[1]) for col in cols]
    return tables


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


_REQUIRED_COLUMNS = {
    "session_part": ("message_id", "session_id", "ordinal", "type", "call_id", "time_created", "data"),
    "session_message": ("id", "session_id", "time_created", "data"),
    "part": ("id", "message_id", "session_id", "time_created", "data"),
}


def _detect_layouts(tables: Dict[str, List[str]]) -> List[str]:
    for table, required in _REQUIRED_COLUMNS.items():
        if table in tables:
            missing = [col for col in required if col not in tables[table]]
            if missing:
                raise ReportError("SCHEMA_UNSUPPORTED", "OpenCode database schema is missing required columns")
    layouts: List[str] = []
    if "session_part" in tables:
        layouts.append("v2_session_part")
    if "session_message" in tables:
        layouts.append("v2_inline")
    if "part" in tables:
        layouts.append("legacy_part")
    if not layouts:
        raise ReportError("SCHEMA_UNSUPPORTED", "OpenCode database schema is not recognized")
    return layouts


def _normalize_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(name or ""))


def _attribute_tool(raw_tool: str, servers: List[str]) -> Optional[Tuple[str, str]]:
    raw = str(raw_tool or "").strip()
    if not raw:
        return None
    candidates: List[Tuple[int, str, str]] = []
    for server in servers:
        norm_server = _normalize_name(server)
        for prefix in (server, norm_server):
            for delim in ("_", "."):
                prefix_text = prefix + delim
                if raw.startswith(prefix_text) and len(raw) > len(prefix_text):
                    tool = raw[len(prefix_text):]
                    candidates.append((len(prefix_text), server, tool))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (-item[0], item[1]))
    best_len = candidates[0][0]
    best = [c for c in candidates if c[0] == best_len]
    if len({c[1] for c in best}) > 1:
        return ("__AMBIGUOUS__", raw)
    return (best[0][1], best[0][2])


def _session_scope_map(
    conn: sqlite3.Connection,
    tables: Dict[str, List[str]],
    deadline: Optional[float] = None,
    max_rows: Optional[int] = None,
) -> Dict[str, List[str]]:
    mapping: Dict[str, List[str]] = {}
    processed = 0

    def _check() -> None:
        nonlocal processed
        processed += 1
        if deadline is not None and time.time() > deadline:
            raise ReportError("TIMEOUT", "usage report exceeded configured timeout")
        if max_rows is not None and processed > max_rows:
            raise ReportError("ROW_LIMIT_EXCEEDED", "OpenCode session rows exceed configured row bound")

    def _append(sid: str, value: Any) -> None:
        text = str(value or "").strip()
        if not sid or not text:
            return
        bucket = mapping.setdefault(sid, [])
        if text not in bucket:
            bucket.append(text)

    worktrees: Dict[str, List[str]] = {}
    if "project" in tables and "id" in tables["project"] and "worktree" in tables["project"]:
        try:
            for pid, wt in conn.execute("SELECT id, worktree FROM project ORDER BY id"):
                _check()
                if wt:
                    worktrees.setdefault(str(pid), []).append(str(wt))
        except sqlite3.Error:
            raise ReportError("SCHEMA_UNSUPPORTED", "OpenCode project scope schema is invalid")
    project_dirs: Dict[str, List[str]] = {}
    if (
        "project_directory" in tables
        and "project_id" in tables["project_directory"]
        and "directory" in tables["project_directory"]
    ):
        try:
            for pid, directory in conn.execute(
                "SELECT project_id, directory FROM project_directory ORDER BY project_id, directory"
            ):
                _check()
                if directory:
                    project_dirs.setdefault(str(pid), []).append(str(directory))
        except sqlite3.Error:
            raise ReportError("SCHEMA_UNSUPPORTED", "OpenCode project_directory scope schema is invalid")
    if "session_v2" in tables and "id" in tables["session_v2"]:
        dir_col = "directory" if "directory" in tables["session_v2"] else None
        project_col = "project_id" if "project_id" in tables["session_v2"] else None
        select = "id, %s, %s" % (dir_col or "NULL", project_col or "NULL")
        try:
            for sid, directory, project_id in conn.execute("SELECT %s FROM session_v2 ORDER BY id" % select):
                _check()
                key = str(sid)
                _append(key, directory)
                pid = str(project_id or "")
                if pid:
                    for candidate in project_dirs.get(pid, []):
                        _append(key, candidate)
                    for candidate in worktrees.get(pid, []):
                        _append(key, candidate)
        except sqlite3.Error:
            raise ReportError("SCHEMA_UNSUPPORTED", "OpenCode session_v2 scope schema is invalid")
    if "session" in tables and "id" in tables["session"] and "directory" in tables["session"]:
        try:
            for sid, directory in conn.execute("SELECT id, directory FROM session ORDER BY id"):
                _check()
                _append(str(sid), directory)
        except sqlite3.Error:
            raise ReportError("SCHEMA_UNSUPPORTED", "OpenCode legacy session scope schema is invalid")
    return mapping


def _collect_calls(
    conn: sqlite3.Connection,
    tables: Dict[str, List[str]],
    layouts: List[str],
    servers: List[str],
    roots: Dict[str, Optional[str]],
    args: Any,
    warnings: List[Dict[str, str]],
    config: Dict[str, Any],
) -> List[Dict[str, Any]]:
    calls: List[Dict[str, Any]] = []
    seen: Dict[str, Tuple[str, str, int]] = {}
    ambiguous_seen = set()
    incomplete = 0
    unknown_status = 0
    row_large = 0
    row_malformed = 0
    deadline = time.time() + float(args.timeout_seconds)
    max_rows = int(args.max_rows)
    max_value = int(args.max_value_bytes)
    processed = 0
    scope_map = _session_scope_map(conn, tables, deadline=deadline, max_rows=max_rows)

    def _check_limits() -> None:
        if time.time() > deadline:
            raise ReportError("TIMEOUT", "usage report exceeded configured timeout")
        if processed > max_rows:
            raise ReportError("ROW_LIMIT_EXCEEDED", "OpenCode session rows exceed configured row bound")

    def _classify_status(status: Any) -> Tuple[bool, bool, bool, str]:
        normalized = str(status or "").strip().lower()
        if normalized in ("error", "failed", "interrupted"):
            return True, False, False, normalized
        if normalized in ("running", "streaming"):
            return False, True, False, normalized
        if normalized in ("completed", "success", "ok"):
            return False, False, False, normalized
        return True, False, True, normalized

    def _add_call(
        session_id: str,
        call_id: Optional[str],
        raw_tool: str,
        status: Optional[str],
        timestamp: Any,
        ordinal: Any = None,
        source_rank: int = 0,
        parent_status: Optional[str] = None,
    ) -> None:
        nonlocal incomplete, unknown_status, row_malformed
        if not raw_tool:
            return
        if str(raw_tool).strip().lower() == "execute":
            return
        attributed = _attribute_tool(raw_tool, servers)
        if attributed is None:
            return
        server, tool = attributed
        if server == "__AMBIGUOUS__":
            if raw_tool not in ambiguous_seen:
                ambiguous_seen.add(raw_tool)
                warnings.append({"code": "AMBIGUOUS_TOOL_NAME", "message": "ambiguous MCP tool name was not attributed"})
            return
        ts = _iso_from_timestamp(timestamp)
        if ts is None:
            row_malformed += 1
            return
        session_dirs = scope_map.get(session_id, [])
        if not args.all_projects and not any(_path_in_scope(directory, args.repo) for directory in session_dirs):
            return
        if ts < config["since_iso"] or ts > config["now_iso"]:
            return
        if str(status or "").strip() == "" and parent_status not in (None, ""):
            status = parent_status
        failure, is_incomplete, is_unknown, status_norm = _classify_status(status)
        if is_incomplete:
            incomplete += 1
        if is_unknown:
            unknown_status += 1
        if parent_status not in (None, ""):
            parent_failure = _classify_status(parent_status)[0]
            if parent_failure:
                failure = True
        safe_tool = _sanitize_text(tool, 128)
        key = None
        if call_id:
            key = "%s|%s" % (session_id, call_id)
        else:
            key = "%s|%s|%s|%s|%s" % (session_id, safe_tool, ts, ordinal, raw_tool)
        if key in seen:
            prev_rank = seen[key][2]
            if source_rank >= prev_rank:
                return
        seen[key] = (server, safe_tool, source_rank)
        calls.append(
            {
                "server": server,
                "tool": safe_tool,
                "session_id": session_id,
                "call_id": call_id,
                "status": status_norm,
                "failure": failure,
                "timestamp": ts,
            }
        )

    # v2 session_part (highest priority)
    if "v2_session_part" in layouts:
        cols = tables["session_part"]
        call_col = "call_id" if "call_id" in cols else "NULL"
        time_col = "time_created" if "time_created" in cols else "NULL"
        session_col = "session_id" if "session_id" in cols else "NULL"
        msg_col = "message_id" if "message_id" in cols else "NULL"
        ordinal_col = "ordinal" if "ordinal" in cols else "NULL"
        query = (
            "SELECT %s, %s, %s, %s, %s, length(data), "
            "CASE WHEN length(data) > ? THEN 1 ELSE 0 END, "
            "CASE WHEN length(data) <= ? AND json_valid(data) THEN 1 ELSE 0 END, "
            "CASE WHEN length(data) <= ? AND json_valid(data) THEN json_extract(data,'$.name') ELSE NULL END, "
            "CASE WHEN length(data) <= ? AND json_valid(data) THEN json_extract(data,'$.state.status') ELSE NULL END "
            "FROM session_part WHERE type = 'tool'"
        ) % (session_col, call_col, msg_col, ordinal_col, time_col)
        try:
            rows = conn.execute(query, (max_value, max_value, max_value, max_value))
            for sid, cid, mid, ordinal, tcreated, data_len, oversized, valid, name, status in rows:
                processed += 1
                _check_limits()
                if oversized:
                    row_large += 1
                    continue
                if not valid:
                    row_malformed += 1
                    continue
                if name is None and cid is None:
                    row_malformed += 1
                    continue
                _add_call(str(sid or ""), str(cid) if cid is not None else None, str(name or ""), status, tcreated, ordinal, 0)
        except sqlite3.Error:
            raise ReportError("SCHEMA_UNSUPPORTED", "v2 session_part schema is invalid")
        # nested toolCalls on execute rows (extract only allowlisted tool/status fields)
        nested_query = (
            "SELECT sp.session_id, sp.call_id, sp.time_created, sp.ordinal, "
            "CASE WHEN length(sp.data) > ? THEN 1 ELSE 0 END, "
            "CASE WHEN length(sp.data) <= ? AND json_valid(sp.data) THEN 1 ELSE 0 END, "
            "CASE WHEN length(sp.data) <= ? AND json_valid(sp.data) THEN json_extract(sp.data,'$.state.status') ELSE NULL END, "
            "CASE WHEN json_valid(j.value) THEN json_extract(j.value,'$.tool') ELSE NULL END, "
            "CASE WHEN json_valid(j.value) THEN coalesce(json_extract(j.value,'$.state.status'), json_extract(j.value,'$.status')) ELSE NULL END, "
            "length(j.value) "
            "FROM session_part sp, json_each("
            "CASE WHEN length(sp.data) <= ? AND json_valid(sp.data) "
            "AND json_type(sp.data,'$.state.metadata.toolCalls') = 'array' "
            "THEN sp.data ELSE '[]' END, '$.state.metadata.toolCalls') j "
            "WHERE sp.type = 'tool'"
        )
        try:
            nested = conn.execute(
                nested_query,
                (max_value, max_value, max_value, max_value),
            )
            for sid, cid, tcreated, ordinal, oversized, valid, parent_status, tool, status, value_len in nested:
                processed += 1
                _check_limits()
                if oversized:
                    row_large += 1
                    continue
                if not valid:
                    row_malformed += 1
                    continue
                if value_len is not None and int(value_len) > max_value:
                    row_large += 1
                    continue
                if tool is None:
                    continue
                _add_call(
                    str(sid or ""),
                    (str(cid) + ":" + str(tool)) if cid is not None and tool else None,
                    str(tool or ""),
                    status,
                    tcreated,
                    ordinal,
                    0,
                    parent_status,
                )
        except sqlite3.Error:
            raise ReportError("SCHEMA_UNSUPPORTED", "v2 nested session_part schema is invalid")

    # v2 inline session_message.data.content[]
    if "v2_inline" in layouts:
        cols = tables["session_message"]
        session_col = "session_id" if "session_id" in cols else "NULL"
        msg_col = "id" if "id" in cols else "NULL"
        time_col = "time_created" if "time_created" in cols else "NULL"
        try:
            row_large += int(
                conn.execute(
                    "SELECT count(*) FROM session_message WHERE length(data) > ?", (max_value,)
                ).fetchone()[0]
            )
            row_malformed += int(
                conn.execute(
                    "SELECT count(*) FROM session_message WHERE length(data) <= ? AND NOT json_valid(data)",
                    (max_value,),
                ).fetchone()[0]
            )
            inline = conn.execute(
                "SELECT sm.%s, sm.%s, sm.%s, "
                "CASE WHEN json_valid(j.value) THEN json_extract(j.value,'$.tool') ELSE NULL END, "
                "CASE WHEN json_valid(j.value) THEN json_extract(j.value,'$.state.status') ELSE NULL END, "
                "CASE WHEN json_valid(j.value) THEN json_extract(j.value,'$.callID') ELSE NULL END, j.key "
                "FROM session_message sm, json_each("
                "CASE WHEN length(sm.data) <= ? AND json_valid(sm.data) THEN sm.data ELSE '[]' END, '$.content') j "
                "WHERE length(sm.data) <= ? AND json_valid(sm.data) "
                "AND CASE WHEN json_valid(j.value) AND json_type(j.value) = 'object' "
                "THEN json_extract(j.value,'$.type') ELSE NULL END = 'tool'"
                % (session_col, msg_col, time_col),
                (max_value, max_value),
            )
            for sid, mid, tcreated, tool, status, call_id, ordinal in inline:
                processed += 1
                _check_limits()
                if tool is None and call_id is None:
                    row_malformed += 1
                    continue
                _add_call(
                    str(sid or ""),
                    str(call_id) if call_id is not None else None,
                    str(tool or ""),
                    status,
                    tcreated,
                    ordinal,
                    1,
                )
        except sqlite3.Error:
            raise ReportError("SCHEMA_UNSUPPORTED", "v2 inline session_message schema is invalid")

    # legacy part table (verified fallback shape)
    if "legacy_part" in layouts:
        cols = tables["part"]
        session_col = "session_id" if "session_id" in cols else "NULL"
        msg_col = "message_id" if "message_id" in cols else "NULL"
        time_col = "time_created" if "time_created" in cols else "NULL"
        try:
            row_large += int(
                conn.execute("SELECT count(*) FROM part WHERE length(data) > ?", (max_value,)).fetchone()[0]
            )
            row_malformed += int(
                conn.execute(
                    "SELECT count(*) FROM part WHERE length(data) <= ? AND NOT json_valid(data)",
                    (max_value,),
                ).fetchone()[0]
            )
            legacy = conn.execute(
                "SELECT %s, %s, "
                "CASE WHEN json_valid(data) THEN coalesce(%s, json_extract(data,'$.state.time'), json_extract(data,'$.time')) ELSE NULL END, "
                "CASE WHEN length(data) <= ? AND json_valid(data) THEN coalesce(json_extract(data,'$.name'), json_extract(data,'$.tool')) ELSE NULL END, "
                "CASE WHEN length(data) <= ? AND json_valid(data) THEN coalesce(json_extract(data,'$.state.status'), json_extract(data,'$.status')) ELSE NULL END, "
                "CASE WHEN length(data) <= ? AND json_valid(data) THEN coalesce(json_extract(data,'$.callID'), json_extract(data,'$.call_id')) ELSE NULL END, "
                "CASE WHEN length(data) <= ? THEN 1 ELSE 0 END, length(data) "
                "FROM part"
                % (session_col, msg_col, time_col),
                (max_value, max_value, max_value, max_value),
            )
            for sid, mid, tcreated, tool, status, call_id, valid, data_len in legacy:
                processed += 1
                _check_limits()
                if not valid:
                    continue
                if tool is None and call_id is None:
                    continue
                _add_call(
                    str(sid or ""),
                    str(call_id) if call_id is not None else None,
                    str(tool or ""),
                    status,
                    tcreated,
                    mid,
                    2,
                )
        except sqlite3.Error:
            raise ReportError("SCHEMA_UNSUPPORTED", "legacy part schema is invalid")

    if row_large:
        warnings.append({"code": "ROW_TOO_LARGE", "message": "%d oversized row(s) skipped" % row_large})
    if row_malformed:
        warnings.append({"code": "ROW_MALFORMED", "message": "%d malformed row(s) skipped" % row_malformed})
    if incomplete:
        warnings.append({"code": "INCOMPLETE_TOOL_CALL", "message": "%d incomplete tool call(s) observed" % incomplete})
    if unknown_status:
        warnings.append({"code": "UNKNOWN_TOOL_STATUS", "message": "%d tool call(s) had unknown status" % unknown_status})
    return calls


def _collect_sqlite(args: Any, config: Dict[str, Any]) -> Dict[str, Any]:
    env = config["env"]
    max_db = config["max_db_bytes"]
    max_wal = config["max_wal_bytes"]
    db_path = _resolve_db_path(args, env)
    db_canonical, _sidecars = _validate_db_path(db_path, max_db, max_wal)
    _sweep_stale_temp()
    temp_dir = tempfile.mkdtemp(prefix=TEMP_PREFIX)
    try:
        os.chmod(temp_dir, 0o700)
    except OSError:
        pass
    try:
        _preflight_space(temp_dir, db_canonical, max_db, max_wal)
        if args.snapshot_mode == "backup":
            snap = _snapshot_backup(db_canonical, temp_dir, args)
        else:
            snap = _snapshot_quiesced_copy(db_canonical, temp_dir, args)
        try:
            conn = sqlite3.connect(snap)
        except sqlite3.Error:
            raise ReportError("SNAPSHOT_INVALID", "could not open private snapshot")
        try:
            try:
                check = conn.execute("PRAGMA quick_check").fetchone()
            except sqlite3.Error:
                raise ReportError("SNAPSHOT_INVALID", "snapshot validation failed")
            if not check or str(check[0]).lower() != "ok":
                raise ReportError("SNAPSHOT_INVALID", "snapshot validation failed")
            tables = _schema_tables(conn)
            layouts = _detect_layouts(tables)
            names, eligibility = _enabled_servers(config["target_root"], config["stamp"])
            derived_names = set(_derived_memory_names(config["roots"], config["stamp"]))
            warnings: List[Dict[str, str]] = []
            eligibility_warnings: List[Tuple[str, Dict[str, str]]] = []
            for name, item in eligibility.items():
                if item["eligible"]:
                    continue
                reason = item.get("reason") or "MCP_INELIGIBLE"
                eligibility_warnings.append(
                    (
                        name,
                        {
                            "code": str(reason),
                            "message": "enabled MCP server is not eligible: %s" % _sanitize_text(name, 128),
                        },
                    )
                )
            calls = _collect_calls(conn, tables, layouts, names, config["roots"], args, warnings, config)
            stats: Dict[str, Dict[str, Any]] = {}
            for name in names:
                stats[name] = {
                    "name": name,
                    "derived": name in derived_names,
                    "enabled": True,
                    "eligible": bool(eligibility[name]["eligible"]),
                    "unused": False,
                    "calls": 0,
                    "failures": 0,
                    "_sessions": set(),
                    "last_used": None,
                    "tools": {},
                }
            for call in calls:
                server = call["server"]
                if server not in stats:
                    continue
                item = stats[server]
                item["calls"] += 1
                if call["failure"]:
                    item["failures"] += 1
                item["_sessions"].add(call["session_id"])
                if item["last_used"] is None or call["timestamp"] > item["last_used"]:
                    item["last_used"] = call["timestamp"]
                tool = item["tools"].setdefault(
                    call["tool"], {"name": call["tool"], "calls": 0, "failures": 0, "last_used": None}
                )
                tool["calls"] += 1
                if call["failure"]:
                    tool["failures"] += 1
                if tool["last_used"] is None or call["timestamp"] > tool["last_used"]:
                    tool["last_used"] = call["timestamp"]
            wanted = set(args.server) if args.server else None
            servers_out = []
            unused = []
            for name in sorted(stats):
                item = stats[name]
                item["sessions"] = len(item.pop("_sessions"))
                item["tools"] = [
                    {
                        "name": _sanitize_text(item["tools"][k]["name"], 128),
                        "calls": item["tools"][k]["calls"],
                        "failures": item["tools"][k]["failures"],
                        "last_used": item["tools"][k]["last_used"],
                    }
                    for k in sorted(item["tools"])
                ]
                item["unused"] = bool(item["eligible"] and not item["derived"] and item["calls"] == 0)
                if item["unused"]:
                    unused.append(name)
                display = dict(item)
                display["name"] = _sanitize_text(name, 128)
                if wanted is not None and name not in wanted:
                    continue
                servers_out.append(display)
            if wanted is not None:
                unused = [name for name in unused if name in wanted]
            warnings.extend(
                warning
                for name, warning in eligibility_warnings
                if wanted is None or name in wanted
            )
            return {
                "schema": SCHEMA_VERSION,
                "ok": True,
                "db": _redact_path(db_canonical),
                "scope": {
                    "repo": _redact_path(os.path.realpath(args.repo)),
                    "since": config["since_iso"],
                    "now": config["now_iso"],
                    "all_projects": bool(args.all_projects),
                },
                "servers": servers_out,
                "unused": sorted(_sanitize_text(name, 128) for name in unused),
                "warnings": sorted(warnings, key=lambda item: (item["code"], item["message"])),
                "errors": [],
            }
        finally:
            conn.close()
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def _human_report(report: Dict[str, Any], lang: str) -> str:
    zh = lang == "zh-CN"
    lines = []
    if zh:
        lines.append("MCP 使用报告（只读）")
        lines.append("仓库：%s  时间窗口：%s .. %s" % (report["scope"]["repo"], report["scope"]["since"], report["scope"]["now"]))
    else:
        lines.append("MCP usage report (read-only)")
        lines.append("Repo: %s  Window: %s .. %s" % (report["scope"]["repo"], report["scope"]["since"], report["scope"]["now"]))
    labels = {
        "derived": "派生" if zh else "derived",
        "ineligible": "不合格" if zh else "ineligible",
        "unused": "未使用" if zh else "unused",
        "ok": "正常" if zh else "ok",
    }
    for item in report.get("servers") or []:
        status = []
        if item.get("derived"):
            status.append(labels["derived"])
        if not item.get("eligible"):
            status.append(labels["ineligible"])
        if item.get("unused"):
            status.append(labels["unused"])
        label = ", ".join(status) if status else labels["ok"]
        if zh:
            lines.append(
                "%s  调用=%d 失败=%d 会话=%d 最近=%s [%s]"
                % (item["name"], item["calls"], item["failures"], item["sessions"], item.get("last_used") or "-", label)
            )
        else:
            lines.append(
                "%s  calls=%d failures=%d sessions=%d last=%s [%s]"
                % (item["name"], item["calls"], item["failures"], item["sessions"], item.get("last_used") or "-", label)
            )
        for tool in item.get("tools") or []:
            if zh:
                lines.append("  - %s: 调用=%d 失败=%d" % (tool["name"], tool["calls"], tool["failures"]))
            else:
                lines.append("  - %s: calls=%d failures=%d" % (tool["name"], tool["calls"], tool["failures"]))
    for warning in report.get("warnings") or []:
        if zh:
            lines.append("警告: %s: %s" % (warning["code"], warning["message"]))
        else:
            lines.append("warning: %s: %s" % (warning["code"], warning["message"]))
    return "\n".join(lines) + "\n"


class _ReportArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ReportError("USAGE_INVALID", "invalid command-line arguments")


def build_parser() -> argparse.ArgumentParser:
    parser = _ReportArgumentParser(prog="mcp-usage-report.py")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--target-root", default=None)
    parser.add_argument("--source-dir", default=None)
    parser.add_argument("--targets", default=None)
    parser.add_argument("--db", default=None)
    parser.add_argument("--discover-db-via-opencode", action="store_true")
    parser.add_argument("--since", default=DEFAULT_SINCE)
    parser.add_argument("--now", default=None)
    parser.add_argument("--all-projects", action="store_true")
    parser.add_argument("--server", action="append", default=[])
    parser.add_argument("--source", default=REPORT_SOURCE_NAME)
    parser.add_argument("--snapshot-mode", choices=["backup", "quiesced-copy"], default="backup")
    parser.add_argument("--quiesce-confirm", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--lang", default=None)
    parser.add_argument("--max-db-bytes", default=None)
    parser.add_argument("--max-wal-bytes", default=None)
    parser.add_argument("--max-rows", default=None)
    parser.add_argument("--max-value-bytes", default=None)
    parser.add_argument("--timeout-seconds", default=None)
    return parser


def _env_or_arg(args: Any, env: Dict[str, str], attr: str, env_key: str, default: Any) -> Any:
    value = getattr(args, attr)
    if value is not None:
        return value
    if env.get(env_key) is not None:
        return env.get(env_key)
    return default


def _run(args: Any, env: Dict[str, str]) -> Dict[str, Any]:
    args.repo = os.path.abspath(args.repo)
    if args.target_root:
        target_root = (
            os.path.abspath(args.target_root)
            if os.path.isabs(args.target_root)
            else os.path.abspath(os.path.join(args.repo, args.target_root))
        )
    else:
        target_root = args.repo
    if not os.path.isdir(args.repo):
        raise ReportError("USAGE_INVALID", "repo directory does not exist")
    if args.quiesce_confirm and args.snapshot_mode != "quiesced-copy":
        raise ReportError("USAGE_INVALID", "--quiesce-confirm is only valid with --snapshot-mode quiesced-copy")
    if not os.path.isdir(target_root):
        raise ReportError("USAGE_INVALID", "target root directory does not exist")
    args.target_root = target_root
    if args.source not in USAGE_SOURCES:
        raise ReportError("USAGE_SOURCE_UNSUPPORTED", "unsupported usage source adapter")
    lang = args.lang or env.get("AGENTS_KIT_LANG") or "en"
    if lang not in ("en", "zh-CN"):
        raise ReportError("USAGE_INVALID", "unsupported language")
    args.lang = lang
    args.max_db_bytes = _parse_bytes(
        _env_or_arg(args, env, "max_db_bytes", "AGENTS_KIT_MCP_REPORT_MAX_DB_BYTES", DEFAULT_MAX_DB_BYTES),
        "max-db-bytes",
    )
    args.max_wal_bytes = _parse_bytes(
        _env_or_arg(args, env, "max_wal_bytes", "AGENTS_KIT_MCP_REPORT_MAX_WAL_BYTES", DEFAULT_MAX_WAL_BYTES),
        "max-wal-bytes",
    )
    args.max_rows = _parse_positive_int(
        _env_or_arg(args, env, "max_rows", "AGENTS_KIT_MCP_REPORT_MAX_ROWS", DEFAULT_MAX_ROWS),
        "max-rows",
    )
    args.max_value_bytes = _parse_bytes(
        _env_or_arg(args, env, "max_value_bytes", "AGENTS_KIT_MCP_REPORT_MAX_VALUE_BYTES", DEFAULT_MAX_VALUE_BYTES),
        "max-value-bytes",
    )
    args.timeout_seconds = _parse_positive_int(
        _env_or_arg(args, env, "timeout_seconds", "AGENTS_KIT_MCP_REPORT_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS),
        "timeout-seconds",
    )
    now = _parse_iso8601_utc(args.now) if args.now else _dt.datetime.now(tz=_dt.timezone.utc)
    since_seconds = _parse_duration_seconds(args.since)
    since = now - _dt.timedelta(seconds=since_seconds)
    stamp, roots = _load_stamp(args.repo, target_root, args.source_dir, args.targets)
    config = {
        "env": env,
        "stamp": stamp,
        "roots": roots,
        "target_root": target_root,
        "max_db_bytes": args.max_db_bytes,
        "max_wal_bytes": args.max_wal_bytes,
        "since_iso": _format_iso(since),
        "now_iso": _format_iso(now),
    }
    source_cls = USAGE_SOURCES[args.source]
    source = source_cls()
    return source.collect(args, config)


def main(argv: Optional[List[str]] = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    env = dict(os.environ)
    try:
        args = parser.parse_args(argv)
        report = _run(args, env)
    except ReportError as exc:
        error = {"code": exc.code, "message": _sanitize_text(exc.message)}
        if "--json" in raw_argv:
            sys.stdout.write(
                json.dumps(
                    {"schema": SCHEMA_VERSION, "ok": False, "warnings": [], "errors": [error]},
                    ensure_ascii=False,
                    indent=2,
                    sort_keys=True,
                )
                + "\n"
            )
        else:
            sys.stderr.write("mcp-usage-report: %s: %s\n" % (error["code"], error["message"]))
        return 2
    if args.json:
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    else:
        sys.stdout.write(_human_report(report, args.lang))
    return 0


if __name__ == "__main__":
    sys.exit(main())
