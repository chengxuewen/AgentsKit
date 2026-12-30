"""Read-only `agents-kit mcp usage` command backed by the standalone usage report.

The CLI never imports the report or sqlite3; it verifies the materialized report
cache against the immutable bundled template, copies verified bytes to a private
per-invocation directory, and invokes the report as an isolated subprocess.
"""

from __future__ import annotations

import datetime as _dt
import errno
import hashlib
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from .. import resources
from ..guard import has_symlink_component
from ..i18n import CATALOG, Translator
from ..mcp.stamp import REPORT_CACHE_REL, REPORT_TEMPLATE, STAMP_REL

SCHEMA_VERSION = 1
DEFAULT_TIMEOUT_SECONDS = 60
HARD_TIMEOUT_GRACE_SECONDS = 15
TERMINATE_GRACE_SECONDS = 2
MAX_STDOUT_BYTES = 16 * 1024 * 1024
MAX_CACHE_BYTES = 16 * 1024 * 1024
DEFAULT_INTERVAL = 30
MIN_INTERVAL = 5
MAX_INTERVAL = 86400
REPORT_TIMEOUT_ENV = "AGENTS_KIT_MCP_REPORT_TIMEOUT_SECONDS"
REPORT_ENV_KEYS = (
    "AGENTS_KIT_MCP_REPORT_MAX_DB_BYTES",
    "AGENTS_KIT_MCP_REPORT_MAX_WAL_BYTES",
    "AGENTS_KIT_MCP_REPORT_MAX_ROWS",
    "AGENTS_KIT_MCP_REPORT_MAX_VALUE_BYTES",
    "AGENTS_KIT_MCP_REPORT_TIMEOUT_SECONDS",
)

REPORT_FATAL_CODES = frozenset(
    (
        "USAGE_INVALID",
        "USAGE_SOURCE_UNSUPPORTED",
        "CONFIG_MISSING",
        "CONFIG_STALE",
        "CONFIG_UNVALIDATED",
        "SCHEMA_UNSUPPORTED",
        "DB_INVALID",
        "DB_TOO_LARGE",
        "DB_UNSUPPORTED",
        "ROW_LIMIT_EXCEEDED",
        "SNAPSHOT_SOURCE_ACTIVE_WAL",
        "SNAPSHOT_SOURCE_HOT_JOURNAL",
    )
)
REPORT_TRANSIENT_CODES = frozenset(
    (
        "DB_NOT_FOUND",
        "DB_UNREADABLE",
        "DB_DISCOVERY_FAILED",
        "SNAPSHOT_FAILED",
        "SNAPSHOT_INVALID",
        "TIMEOUT",
        "DISK_SPACE_CHECK_FAILED",
        "INSUFFICIENT_DISK_SPACE",
    )
)
CLI_ONLY_FATAL_CODES = frozenset(
    (
        "USAGE_REPORT_MISSING",
        "USAGE_REPORT_INTEGRITY_ERROR",
        "USAGE_REPORT_PROTOCOL_ERROR",
        "USAGE_WATCH_UNSUPPORTED_PLATFORM",
    )
)
REPORT_WARNING_CODES = frozenset(
    (
        "AMBIGUOUS_TOOL_NAME",
        "ROW_TOO_LARGE",
        "ROW_MALFORMED",
        "INCOMPLETE_TOOL_CALL",
        "UNKNOWN_TOOL_STATUS",
    )
)

_ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_OSC_RE = re.compile(r"\x1b\][^\x07]*(?:\x07|\x1b\\)")
_CTRL_RE = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_FORMAT_RE = re.compile(r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\u2028\u2029]")


class _ReportErrorOutcome(Exception):
    def __init__(self, code: str, envelope: Optional[Dict[str, Any]] = None, transient: bool = False):
        Exception.__init__(self, code)
        self.code = code
        self.envelope = envelope
        self.transient = transient


class _PreflightError(Exception):
    def __init__(self, code: str):
        Exception.__init__(self, code)
        self.code = code


class _WatchInterrupted(Exception):
    def __init__(self, signum: int):
        Exception.__init__(self, signum)
        self.signum = signum


# ---- deterministic seams ---------------------------------------------------
def _now_utc() -> _dt.datetime:
    return _dt.datetime.now(tz=_dt.timezone.utc)


def _sleep(seconds: float) -> None:
    time.sleep(seconds)


def _stdout_isatty() -> bool:
    return bool(getattr(sys.stdout, "isatty", lambda: False)())


def _is_windows() -> bool:
    return os.name == "nt" or sys.platform == "win32"


def _get_env() -> Dict[str, str]:
    return dict(os.environ)


def _stdout_encoding() -> str:
    return getattr(sys.stdout, "encoding", None) or "utf-8"


# ---- text / rendering ------------------------------------------------------
def sanitize_display(value: Any, max_len: int = 512) -> str:
    text = str(value)
    text = _OSC_RE.sub("", text)
    text = _ANSI_RE.sub("", text)
    text = _CTRL_RE.sub(" ", text)
    text = _FORMAT_RE.sub("", text)
    text = " ".join(text.split())
    home = os.path.expanduser("~")
    if home and home != "~" and home in text:
        text = text.replace(home, "~")
    if len(text) > max_len:
        text = text[: max(0, max_len - 3)].rstrip() + "..."
    return text


def _sanitize_obj(value: Any) -> Any:
    if isinstance(value, dict):
        return dict((str(key), _sanitize_obj(item)) for key, item in value.items())
    if isinstance(value, list):
        return [_sanitize_obj(item) for item in value]
    if isinstance(value, str):
        return sanitize_display(value)
    return value


def _json_text(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _write_stdout(text: str) -> None:
    sys.stdout.write(text)
    flush = getattr(sys.stdout, "flush", None)
    if callable(flush):
        flush()


def _write_stderr(text: str) -> None:
    sys.stderr.write(text)
    flush = getattr(sys.stderr, "flush", None)
    if callable(flush):
        flush()


def _ascii_fallback(text: str) -> str:
    try:
        text.encode(_stdout_encoding())
        return text
    except (UnicodeEncodeError, LookupError):
        return text.replace("·", "|").replace("—", "--")


def _has_cjk_catalog_key(code: str, key: str) -> bool:
    return key in CATALOG["zh-CN"] or key in CATALOG["en"]


def _message_for(tr: Translator, code: str, message_key: Optional[str] = None, params: Optional[Dict[str, Any]] = None) -> str:
    key = message_key or ("mcp.usage.err." + code)
    if _has_cjk_catalog_key(code, key):
        try:
            return tr.t(key, **(params or {}))
        except (KeyError, IndexError, ValueError):
            pass
    return tr.t("mcp.usage.err.unknown", code=code)


def _english_message(code: str, message_key: Optional[str] = None, params: Optional[Dict[str, Any]] = None) -> str:
    return _message_for(Translator("en"), code, message_key, params)


def _envelope(code: str, message: Optional[str] = None) -> Dict[str, Any]:
    return {
        "schema": SCHEMA_VERSION,
        "ok": False,
        "warnings": [],
        "errors": [{"code": code, "message": message or _english_message(code)}],
    }


def _emit_failure(
    code: str,
    tr: Translator,
    as_json: bool,
    message_key: Optional[str] = None,
    params: Optional[Dict[str, Any]] = None,
    detail: Optional[str] = None,
) -> int:
    english = _english_message(code, message_key, params)
    if detail:
        english = "%s: %s" % (english, sanitize_display(detail))
    if as_json:
        _write_stdout(_json_text(_envelope(code, english)))
    else:
        human = _message_for(tr, code, message_key, params)
        if detail:
            human = "%s: %s" % (human, sanitize_display(detail))
        _write_stderr("agents-kit: %s [%s]\n" % (human, code))
    return 2


def emit_usage_failure(
    code: str,
    tr: Translator,
    as_json: bool,
    message_key: Optional[str] = None,
    params: Optional[Dict[str, Any]] = None,
    detail: Optional[str] = None,
) -> int:
    return _emit_failure(code, tr, as_json, message_key=message_key, params=params, detail=detail)


def _emit_report_failure(outcome: _ReportErrorOutcome, tr: Translator, as_json: bool) -> int:
    if as_json:
        if outcome.envelope is not None:
            _write_stdout(_json_text(_sanitize_obj(outcome.envelope)))
        else:
            _write_stdout(_json_text(_envelope(outcome.code)))
    else:
        _write_stderr("agents-kit: %s [%s]\n" % (_message_for(tr, outcome.code), outcome.code))
    return 2


def _render_table(report: Dict[str, Any], tr: Translator) -> List[str]:
    headers = [
        tr.t("mcp.usage.col.server"),
        tr.t("mcp.usage.col.state"),
        tr.t("mcp.usage.col.calls"),
        tr.t("mcp.usage.col.failures"),
        tr.t("mcp.usage.col.sessions"),
        tr.t("mcp.usage.col.last_used"),
    ]
    rows: List[List[str]] = []
    tool_lines: List[str] = []
    for item in report.get("servers") or []:
        if not isinstance(item, dict):
            continue
        name = sanitize_display(item.get("name", "-"), 128)
        derived = bool(item.get("derived"))
        eligible = bool(item.get("eligible", True))
        unused = bool(item.get("unused"))
        if derived:
            state = "derived"
        elif not eligible:
            state = "ineligible"
        elif unused:
            state = "unused"
        else:
            state = "ok"
        rows.append(
            [
                name,
                state,
                str(int(item.get("calls") or 0)),
                str(int(item.get("failures") or 0)),
                str(int(item.get("sessions") or 0)),
                sanitize_display(item.get("last_used") or "-", 64),
            ]
        )
        for tool in item.get("tools") or []:
            if not isinstance(tool, dict):
                continue
            tool_lines.append(
                tr.t(
                    "mcp.usage.tool_line",
                    name=sanitize_display(tool.get("name", "-"), 128),
                    calls=int(tool.get("calls") or 0),
                    failures=int(tool.get("failures") or 0),
                )
            )
    widths = [len(h) for h in headers]
    for row in rows:
        for idx, cell in enumerate(row):
            widths[idx] = max(widths[idx], len(cell))
    lines = ["  ".join(headers[idx].ljust(widths[idx]) for idx in range(len(headers))).rstrip()]
    for row in rows:
        lines.append("  ".join(row[idx].ljust(widths[idx]) for idx in range(len(headers))).rstrip())
    lines.extend(tool_lines)
    for warning in report.get("warnings") or []:
        if not isinstance(warning, dict):
            continue
        lines.append(
            tr.t(
                "mcp.usage.warning",
                code=sanitize_display(warning.get("code", "-"), 64),
                message=sanitize_display(warning.get("message", ""), 512),
            )
        )
    return lines


def _render_human(report: Dict[str, Any], tr: Translator) -> str:
    scope = report.get("scope") if isinstance(report.get("scope"), dict) else {}
    lines = [
        tr.t("mcp.usage.title"),
        tr.t(
            "mcp.usage.repo_window",
            repo=sanitize_display(scope.get("repo", "-")),
            since=sanitize_display(scope.get("since", "-")),
            now=sanitize_display(scope.get("now", "-")),
        ),
        "",
    ]
    lines.extend(_render_table(report, tr))
    return "\n".join(lines) + "\n"


def _header_line(tr: Translator, interval: int, refresh: str, since: str, now: str) -> str:
    return _ascii_fallback(
        tr.t(
            "mcp.usage.header",
            interval=interval,
            refresh=refresh,
            since=sanitize_display(since, 64),
            now=sanitize_display(now, 64),
        )
    )


# ---- validation / path helpers --------------------------------------------
def _bad_text(value: Any) -> bool:
    text = str(value)
    if not text:
        return True
    for ch in text:
        code = ord(ch)
        if code < 0x20 or 0x7F <= code <= 0x9F or ch in ("\u2028", "\u2029"):
            return True
    return False


def _validate_option(options: List[Tuple[str, Any]], allow_empty: bool = False) -> Optional[Tuple[str, Dict[str, Any]]]:
    for name, value in options:
        if value is None:
            continue
        text = str(value)
        if _bad_text(text) and not (allow_empty and text == ""):
            return (name, {"option": name})
        if text.startswith("-"):
            return (name, {"option": name})
    return None


def _resolve_path(value: Optional[str], repo_abs: str) -> Optional[str]:
    if value is None:
        return None
    if os.path.isabs(value):
        return os.path.abspath(value)
    return os.path.abspath(os.path.join(repo_abs, value))


def _parse_positive_timeout(env: Dict[str, str]) -> int:
    raw = env.get(REPORT_TIMEOUT_ENV)
    if raw is None:
        return DEFAULT_TIMEOUT_SECONDS
    try:
        number = int(str(raw).strip())
    except (TypeError, ValueError):
        raise ValueError("invalid timeout")
    if number <= 0:
        raise ValueError("invalid timeout")
    return number


def _has_help_token(argv: List[str]) -> bool:
    return any(token in ("-h", "--help") for token in argv)


def _has_json_token(argv: List[str]) -> bool:
    return any(token == "--json" for token in argv)


# ---- cache / stamp preflight ----------------------------------------------
def _contained(root: str, path: str) -> bool:
    try:
        return os.path.commonpath([os.path.realpath(root), os.path.realpath(path)]) == os.path.realpath(root)
    except ValueError:
        return False


def _read_verified_cache(target_root: str) -> bytes:
    if has_symlink_component(target_root, REPORT_CACHE_REL):
        raise _PreflightError("USAGE_REPORT_INTEGRITY_ERROR")
    path = os.path.join(target_root, *REPORT_CACHE_REL.split("/"))
    if not os.path.lexists(path):
        raise _PreflightError("USAGE_REPORT_MISSING")
    if os.path.islink(path):
        raise _PreflightError("USAGE_REPORT_INTEGRITY_ERROR")
    if not _contained(target_root, path):
        raise _PreflightError("USAGE_REPORT_INTEGRITY_ERROR")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    flags |= nofollow
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        if exc.errno == errno.ENOENT:
            raise _PreflightError("USAGE_REPORT_MISSING")
        raise _PreflightError("USAGE_REPORT_INTEGRITY_ERROR")
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise _PreflightError("USAGE_REPORT_INTEGRITY_ERROR")
        chunks: List[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, 1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_CACHE_BYTES:
                raise _PreflightError("USAGE_REPORT_INTEGRITY_ERROR")
            chunks.append(chunk)
        data = b"".join(chunks)
    except OSError:
        raise _PreflightError("USAGE_REPORT_INTEGRITY_ERROR")
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
    if not _contained(target_root, path):
        raise _PreflightError("USAGE_REPORT_INTEGRITY_ERROR")
    try:
        template = resources.read_bytes_immutable(REPORT_TEMPLATE)
    except OSError:
        raise _PreflightError("USAGE_REPORT_INTEGRITY_ERROR")
    if hashlib.sha256(data).hexdigest() != hashlib.sha256(template).hexdigest():
        raise _PreflightError("USAGE_REPORT_INTEGRITY_ERROR")
    return data


def _verify_stamp_path(target_root: str) -> None:
    if has_symlink_component(target_root, STAMP_REL):
        raise _PreflightError("USAGE_REPORT_INTEGRITY_ERROR")
    path = os.path.join(target_root, *STAMP_REL.split("/"))
    if not os.path.lexists(path):
        return
    if os.path.islink(path) or not os.path.isfile(path) or not _contained(target_root, path):
        raise _PreflightError("USAGE_REPORT_INTEGRITY_ERROR")


def _preflight(target_root: str) -> bytes:
    data = _read_verified_cache(target_root)
    _verify_stamp_path(target_root)
    return data


# ---- subprocess invocation -------------------------------------------------
def _build_child_env(parent_env: Dict[str, str], private_dir: str) -> Dict[str, str]:
    child: Dict[str, str] = {}
    for key in ("HOME", "USERPROFILE", "XDG_DATA_HOME", "OPENCODE_DB", "AGENTS_KIT_LANG"):
        if key in parent_env:
            child[key] = parent_env[key]
    for key in REPORT_ENV_KEYS:
        if key in parent_env:
            child[key] = parent_env[key]
    if _is_windows():
        for key in ("SYSTEMROOT", "WINDIR"):
            if key in parent_env:
                child[key] = parent_env[key]
    for key in ("TMPDIR", "TEMP", "TMP"):
        child[key] = private_dir
    return child


def _build_report_argv(
    repo_abs: str,
    target_root_abs: str,
    source_abs: Optional[str],
    targets_abs: Optional[str],
    db_abs: Optional[str],
    locale: str,
    args: Any,
    include_now: bool,
) -> List[str]:
    argv = [
        "--json",
        "--repo",
        repo_abs,
        "--target-root",
        target_root_abs,
        "--lang",
        locale,
        "--since",
        str(args.since),
    ]
    if include_now and getattr(args, "now", None):
        argv.extend(["--now", str(args.now)])
    if getattr(args, "all_projects", False):
        argv.append("--all-projects")
    for server in getattr(args, "server", None) or []:
        argv.extend(["--server", str(server)])
    if db_abs:
        argv.extend(["--db", db_abs])
    if source_abs:
        argv.extend(["--source-dir", source_abs])
    if targets_abs:
        argv.extend(["--targets", targets_abs])
    return argv


def _windows_taskkill_cmd(pid: int, env: Optional[Dict[str, str]] = None) -> List[str]:
    env_map = env or os.environ
    root = env_map.get("SystemRoot") or env_map.get("WINDIR") or r"C:\Windows"
    return [os.path.join(root, "System32", "taskkill.exe"), "/PID", str(pid), "/T", "/F"]


def _terminate_process_tree(proc: subprocess.Popen) -> None:
    if _is_windows():
        try:
            subprocess.run(
                _windows_taskkill_cmd(proc.pid),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
            )
        except Exception:
            pass
        if proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass
        try:
            proc.wait(timeout=TERMINATE_GRACE_SECONDS)
        except Exception:
            pass
        return
    try:
        pgid = os.getpgid(proc.pid)
    except OSError:
        pgid = None
    if pgid is not None:
        try:
            os.killpg(pgid, signal.SIGTERM)
        except OSError:
            pass
    else:
        try:
            proc.terminate()
        except OSError:
            pass
    deadline = time.monotonic() + TERMINATE_GRACE_SECONDS
    while time.monotonic() < deadline and proc.poll() is None:
        time.sleep(0.02)
    if pgid is not None:
        try:
            os.killpg(pgid, signal.SIGKILL)
        except OSError:
            pass
    elif proc.poll() is None:
        try:
            proc.kill()
        except OSError:
            pass
    try:
        proc.wait(timeout=TERMINATE_GRACE_SECONDS)
    except Exception:
        pass


def _run_report_process(
    argv: List[str],
    env: Dict[str, str],
    cwd: str,
    timeout: float,
    private_dir: str,
) -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {
        "cwd": cwd,
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.DEVNULL,
    }
    if _is_windows():
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        kwargs["start_new_session"] = True
    proc = subprocess.Popen(argv, **kwargs)
    chunks: List[bytes] = []
    total = [0]
    overflow = [False]

    def _reader() -> None:
        try:
            while True:
                chunk = proc.stdout.read(65536)
                if not chunk:
                    break
                total[0] += len(chunk)
                if total[0] > MAX_STDOUT_BYTES:
                    overflow[0] = True
                    continue
                chunks.append(chunk)
        except Exception:
            pass

    thread = threading.Thread(target=_reader, daemon=True)
    thread.start()
    timed_out = False
    try:
        deadline = time.monotonic() + timeout
        while proc.poll() is None:
            if overflow[0]:
                _terminate_process_tree(proc)
                break
            if time.monotonic() >= deadline:
                timed_out = True
                _terminate_process_tree(proc)
                break
            time.sleep(0.02)
        thread.join(timeout=1.0)
        returncode = proc.poll()
        if returncode is None:
            _terminate_process_tree(proc)
            returncode = proc.poll()
    except BaseException:
        _terminate_process_tree(proc)
        raise
    finally:
        if proc.poll() is None:
            try:
                proc.kill()
                proc.wait(timeout=TERMINATE_GRACE_SECONDS)
            except Exception:
                pass
    return {
        "returncode": returncode if returncode is not None else -1,
        "stdout": b"".join(chunks),
        "timed_out": timed_out,
        "overflow": overflow[0],
    }


def _parse_report_output(result: Dict[str, Any]) -> Dict[str, Any]:
    if result.get("timed_out"):
        raise _ReportErrorOutcome("TIMEOUT", _envelope("TIMEOUT"), True)
    if result.get("overflow"):
        raise _ReportErrorOutcome("USAGE_REPORT_PROTOCOL_ERROR", _envelope("USAGE_REPORT_PROTOCOL_ERROR"), False)
    raw = result.get("stdout")
    if isinstance(raw, bytes):
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise _ReportErrorOutcome("USAGE_REPORT_PROTOCOL_ERROR", _envelope("USAGE_REPORT_PROTOCOL_ERROR"), False)
    else:
        text = str(raw or "")
    try:
        data = json.loads(text)
    except ValueError:
        raise _ReportErrorOutcome("USAGE_REPORT_PROTOCOL_ERROR", _envelope("USAGE_REPORT_PROTOCOL_ERROR"), False)
    if not isinstance(data, dict) or data.get("schema") != SCHEMA_VERSION or not isinstance(data.get("ok"), bool):
        raise _ReportErrorOutcome("USAGE_REPORT_PROTOCOL_ERROR", _envelope("USAGE_REPORT_PROTOCOL_ERROR"), False)
    returncode = int(result.get("returncode", -1))
    if data["ok"] is True:
        if returncode != 0:
            raise _ReportErrorOutcome("USAGE_REPORT_PROTOCOL_ERROR", _envelope("USAGE_REPORT_PROTOCOL_ERROR"), False)
        return data
    errors = data.get("errors")
    if returncode != 2 or not isinstance(errors, list) or not errors or not isinstance(errors[0], dict):
        raise _ReportErrorOutcome("USAGE_REPORT_PROTOCOL_ERROR", _envelope("USAGE_REPORT_PROTOCOL_ERROR"), False)
    code = errors[0].get("code")
    if not isinstance(code, str) or not code:
        raise _ReportErrorOutcome("USAGE_REPORT_PROTOCOL_ERROR", _envelope("USAGE_REPORT_PROTOCOL_ERROR"), False)
    raise _ReportErrorOutcome(code, data, code in REPORT_TRANSIENT_CODES)


def _invoke_report(
    script_bytes: bytes,
    argv_tail: List[str],
    repo_abs: str,
    target_root_abs: str,
    env: Dict[str, str],
    timeout: float,
    private_parent: Optional[str] = None,
) -> Dict[str, Any]:
    private_dir = tempfile.mkdtemp(prefix="agents-kit-mcp-usage-", dir=private_parent)
    try:
        try:
            os.chmod(private_dir, 0o700)
        except OSError:
            pass
        script_path = os.path.join(private_dir, "mcp-usage-report.py")
        with open(script_path, "wb") as handle:
            handle.write(script_bytes)
        try:
            os.chmod(script_path, 0o600)
        except OSError:
            pass
        child_env = _build_child_env(env, private_dir)
        argv = [sys.executable, "-I", script_path] + list(argv_tail)
        result = _run_report_process(argv, child_env, target_root_abs, timeout, private_dir)
        return _parse_report_output(result)
    finally:
        shutil.rmtree(private_dir, ignore_errors=True)


# ---- watch / one-shot ------------------------------------------------------
def _watch_platform_error() -> bool:
    return _is_windows()


def _run_watch(
    tr: Translator,
    env: Dict[str, str],
    args: Any,
    repo_abs: str,
    target_root_abs: str,
    source_abs: Optional[str],
    targets_abs: Optional[str],
    db_abs: Optional[str],
    locale: str,
    interval: int,
    timeout: float,
) -> int:
    if _watch_platform_error():
        return _emit_failure("USAGE_WATCH_UNSUPPORTED_PLATFORM", tr, False)
    if not _stdout_isatty():
        return _emit_failure("USAGE_INVALID", tr, False, message_key="mcp.usage.err.watch_tty")
    term = env.get("TERM")
    if term is None or not term.strip() or term.strip().lower() == "dumb":
        return _emit_failure("USAGE_INVALID", tr, False, message_key="mcp.usage.err.watch_term")
    if env.get("CI"):
        return _emit_failure("USAGE_INVALID", tr, False, message_key="mcp.usage.err.watch_ci")

    original_handlers: List[Tuple[int, Any]] = []

    def _handler(signum: int, frame: Any) -> None:
        raise _WatchInterrupted(signum)

    for name in ("SIGINT", "SIGTERM", "SIGHUP"):
        sig = getattr(signal, name, None)
        if sig is None:
            continue
        try:
            original_handlers.append((sig, signal.getsignal(sig)))
            signal.signal(sig, _handler)
        except (ValueError, OSError):
            pass
    last_report: Optional[Dict[str, Any]] = None
    last_success_utc: Optional[str] = None
    last_scope: Dict[str, str] = {}
    try:
        _write_stdout("\x1b[?25l")
        while True:
            try:
                script_bytes = _preflight(target_root_abs)
                argv_tail = _build_report_argv(
                    repo_abs,
                    target_root_abs,
                    source_abs,
                    targets_abs,
                    db_abs,
                    locale,
                    args,
                    include_now=False,
                )
                report = _invoke_report(
                    script_bytes,
                    argv_tail,
                    repo_abs,
                    target_root_abs,
                    env,
                    timeout,
                )
                report = _sanitize_obj(report)
                last_report = report
                last_success_utc = _format_utc(_now_utc())
                scope = report.get("scope") if isinstance(report.get("scope"), dict) else {}
                last_scope = {
                    "since": str(scope.get("since") or ""),
                    "now": str(scope.get("now") or ""),
                }
                header = _header_line(
                    tr,
                    interval,
                    last_success_utc,
                    last_scope.get("since", ""),
                    last_scope.get("now", ""),
                )
                table_lines = _render_table(report, tr)
                frame = "\x1b[H\x1b[2J" + header + "\n" + "\n".join(table_lines) + "\n"
                _write_stdout(frame)
            except _PreflightError as exc:
                return _emit_failure(exc.code, tr, False)
            except _ReportErrorOutcome as outcome:
                if outcome.transient and last_report is not None and last_success_utc is not None:
                    header = _header_line(
                        tr,
                        interval,
                        last_success_utc,
                        last_scope.get("since", ""),
                        last_scope.get("now", ""),
                    )
                    stale = _ascii_fallback(
                        tr.t(
                            "mcp.usage.stale",
                            since=last_success_utc,
                            code=sanitize_display(outcome.code, 64),
                        )
                    )
                    table_lines = _render_table(last_report, tr)
                    frame = "\x1b[H\x1b[2J" + header + "\n" + stale + "\n" + "\n".join(table_lines) + "\n"
                    _write_stdout(frame)
                else:
                    return _emit_failure(outcome.code, tr, False)
            _sleep(interval)
    except _WatchInterrupted as exc:
        return 128 + exc.signum
    finally:
        for sig, original in original_handlers:
            try:
                signal.signal(sig, original)
            except (ValueError, OSError):
                pass
        _write_stdout("\x1b[?25h")


def _format_utc(value: _dt.datetime) -> str:
    return value.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_usage(args: Any, raw_argv: List[str], tr: Translator, locale: str, env: Optional[Dict[str, str]] = None) -> int:
    env_map = dict(env if env is not None else _get_env())
    as_json = _has_json_token(raw_argv) or bool(getattr(args, "as_json", False))
    if locale not in ("en", "zh-CN"):
        return _emit_failure(
            "USAGE_INVALID",
            tr,
            as_json,
            message_key="mcp.usage.err.invalid_lang",
            params={"value": sanitize_display(locale, 64)},
        )

    watch = bool(getattr(args, "watch", False))
    interval_arg = getattr(args, "interval", None)
    now = getattr(args, "now", None)
    since = getattr(args, "since", "7d")
    servers = list(getattr(args, "server", None) or [])
    source = getattr(args, "source", None)
    target_root = getattr(args, "target_root", None)
    targets = getattr(args, "targets", None)
    db_value = getattr(args, "db", None)
    repo_value = getattr(args, "repo", None)

    if watch and as_json:
        return _emit_failure("USAGE_INVALID", tr, as_json, message_key="mcp.usage.err.watch_json")
    if watch and now is not None:
        return _emit_failure("USAGE_INVALID", tr, as_json, message_key="mcp.usage.err.watch_now")
    if interval_arg is not None and not watch:
        return _emit_failure("USAGE_INVALID", tr, as_json, message_key="mcp.usage.err.interval_watch")
    if interval_arg is not None:
        if not isinstance(interval_arg, int) or isinstance(interval_arg, bool):
            return _emit_failure("USAGE_INVALID", tr, as_json, message_key="mcp.usage.err.interval_range")
        if interval_arg < MIN_INTERVAL or interval_arg > MAX_INTERVAL:
            return _emit_failure("USAGE_INVALID", tr, as_json, message_key="mcp.usage.err.interval_range")
    interval = interval_arg if interval_arg is not None else DEFAULT_INTERVAL

    option_values: List[Tuple[str, Any]] = [
        ("--since", since),
        ("--now", now),
        ("--db", db_value),
        ("--source", source),
        ("--target-root", target_root),
        ("--targets", targets),
        ("--repo", repo_value),
    ]
    for server in servers:
        option_values.append(("--server", server))
    bad = _validate_option(option_values)
    if bad is not None:
        _name, params = bad
        return _emit_failure(
            "USAGE_INVALID",
            tr,
            as_json,
            message_key="mcp.usage.err.bad_value",
            params=params,
        )

    repo_raw = str(repo_value) if repo_value else os.getcwd()
    repo_abs = os.path.abspath(repo_raw)
    if not os.path.isdir(repo_abs):
        return _emit_failure(
            "USAGE_INVALID",
            tr,
            as_json,
            message_key="err.repo_not_dir",
            params={"path": repo_abs},
        )
    target_root_abs = _resolve_path(str(target_root) if target_root is not None else None, repo_abs) or repo_abs
    if not os.path.isdir(target_root_abs):
        return _emit_failure(
            "USAGE_INVALID",
            tr,
            as_json,
            message_key="mcp.usage.err.target_root_not_dir",
            params={"path": target_root_abs},
        )
    source_abs = _resolve_path(str(source) if source is not None else None, repo_abs)
    targets_abs = _resolve_path(str(targets) if targets is not None else None, repo_abs)
    db_abs = _resolve_path(str(db_value) if db_value is not None else None, repo_abs)
    args.since = str(since)
    args.now = str(now) if now is not None else None
    args.server = [str(item) for item in servers]
    args.all_projects = bool(getattr(args, "all_projects", False))

    try:
        effective_timeout = _parse_positive_timeout(env_map)
    except ValueError:
        return _emit_failure("USAGE_INVALID", tr, as_json, message_key="mcp.usage.err.invalid_timeout")
    hard_timeout = effective_timeout + HARD_TIMEOUT_GRACE_SECONDS

    if watch:
        return _run_watch(
            tr,
            env_map,
            args,
            repo_abs,
            target_root_abs,
            source_abs,
            targets_abs,
            db_abs,
            locale,
            interval,
            hard_timeout,
        )

    try:
        script_bytes = _preflight(target_root_abs)
        argv_tail = _build_report_argv(
            repo_abs,
            target_root_abs,
            source_abs,
            targets_abs,
            db_abs,
            locale,
            args,
            include_now=True,
        )
        report = _invoke_report(
            script_bytes,
            argv_tail,
            repo_abs,
            target_root_abs,
            env_map,
            hard_timeout,
        )
    except _PreflightError as exc:
        return _emit_failure(exc.code, tr, as_json)
    except _ReportErrorOutcome as outcome:
        return _emit_report_failure(outcome, tr, as_json)
    report = _sanitize_obj(report)
    if as_json:
        _write_stdout(_json_text(report))
    else:
        _write_stdout(_render_human(report, tr))
    return 0
