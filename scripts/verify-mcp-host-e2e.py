#!/usr/bin/env python3
"""Isolated real-host MCP acceptance helper (standalone stdlib Python 3.8+)."""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

SCHEMA_VERSION = 1
TEMP_PREFIX = "agents-kit-mcp-host-e2e-"
PROVIDER_ENV_ALLOWLIST = {
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "OPENROUTER_API_KEY",
    "GOOGLE_GENERATIVE_AI_API_KEY",
    "GEMINI_API_KEY",
    "MISTRAL_API_KEY",
    "GROQ_API_KEY",
    "XAI_API_KEY",
    "DEEPSEEK_API_KEY",
}
PROVIDER_ENV_MAP = {
    "anthropic": ("ANTHROPIC_API_KEY",),
    "openai": ("OPENAI_API_KEY",),
    "openrouter": ("OPENROUTER_API_KEY",),
    "google": ("GOOGLE_GENERATIVE_AI_API_KEY", "GEMINI_API_KEY"),
    "gemini": ("GOOGLE_GENERATIVE_AI_API_KEY", "GEMINI_API_KEY"),
    "mistral": ("MISTRAL_API_KEY",),
    "groq": ("GROQ_API_KEY",),
    "xai": ("XAI_API_KEY",),
    "deepseek": ("DEEPSEEK_API_KEY",),
}
BUILTIN_SERVERS = {"local-codegraph", "local-playwright", "local-serena", "local-mcap"}
HOST_CONFIG_FILES = ("opencode.json", "opencode.jsonc")
PROMPT = (
    "Inspect this small repository, explain how src/sample.py works, and rename the helper function "
    "`old_name` to `new_name` with its test updated. Use repository guidance when available and summarize "
    "the evidence you used."
)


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


def _error(code: str, message: str) -> Dict[str, str]:
    return {"code": code, "message": _sanitize_text(message)}


def _sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _emit(payload: Dict[str, Any], as_json: bool) -> None:
    if as_json:
        sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    else:
        if payload.get("skipped"):
            sys.stdout.write("skipped: %s\n" % payload.get("skip_reason", "prerequisite unavailable"))
        elif payload.get("ok"):
            sys.stdout.write("host e2e: ok\n")
        else:
            for err in payload.get("errors") or []:
                sys.stderr.write("error: %s: %s\n" % (err.get("code"), err.get("message")))


def _terminate_process(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=5)
        else:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    try:
        proc.wait(timeout=3)
    except Exception:
        pass


def _run_command(
    argv: List[str],
    *,
    cwd: Optional[str] = None,
    env: Optional[Dict[str, str]] = None,
    timeout: float = 300.0,
) -> Tuple[int, str, str]:
    popen_kwargs: Dict[str, Any] = {
        "cwd": cwd,
        "env": env,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
    }
    if os.name == "nt":
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        popen_kwargs["start_new_session"] = True
    proc = subprocess.Popen(argv, **popen_kwargs)
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out or "", err or ""
    except subprocess.TimeoutExpired:
        _terminate_process(proc)
        return 124, "", "command timed out"
    finally:
        _terminate_process(proc)


def _parse_env_file(path: str) -> Dict[str, str]:
    if os.path.islink(path) or not os.path.isfile(path):
        raise ValueError("env-file must be a regular non-symlink file")
    if os.name != "nt":
        st = os.stat(path)
        mode = st.st_mode & 0o777
        if mode & 0o077:
            raise ValueError("env-file permissions must be 0600")
        if st.st_nlink > 1:
            raise ValueError("env-file must not be a hardlink")
    try:
        if os.path.getsize(path) > 1024 * 1024:
            raise ValueError("env-file is too large")
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except OSError:
        raise ValueError("env-file cannot be read")
    values: Dict[str, str] = {}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in stripped:
            raise ValueError("env-file contains an invalid line")
        key, value = stripped.split("=", 1)
        key = key.strip()
        if key not in PROVIDER_ENV_ALLOWLIST:
            raise ValueError("env-file contains a non-allowlisted key")
        values[key] = value.strip().strip('"').strip("'")
    return values


def _parse_host_model(host_config: str) -> Optional[str]:
    for name in ("opencode.json", "opencode.jsonc"):
        path = os.path.join(host_config, name)
        if not os.path.isfile(path):
            continue
        try:
            text = open(path, encoding="utf-8").read()
        except OSError:
            continue
        match = re.search(r'"model"\s*:\s*"([^"]+)"', text)
        if match:
            return match.group(1)
    return None


def _windows_policy_present() -> bool:
    if os.name != "nt":
        return False
    try:
        import winreg  # type: ignore
    except Exception:
        return False
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\opencode")
        winreg.CloseKey(key)
        return True
    except Exception:
        return False


def _managed_config_present(extra_paths: List[str]) -> bool:
    if _windows_policy_present():
        return True
    candidates = list(extra_paths)
    if os.name == "nt":
        program_data = os.environ.get("ProgramData")
        if program_data:
            candidates.append(os.path.join(program_data, "opencode"))
    else:
        candidates.extend(
            [
                "/etc/opencode",
                "/Library/Application Support/opencode",
                "/Library/Managed Preferences/ai.opencode.managed.plist",
            ]
        )
    for path in candidates:
        if not path:
            continue
        if os.path.isfile(path):
            return True
        if os.path.isdir(path):
            try:
                if any(os.scandir(path)):
                    return True
            except OSError:
                continue
    return False


def _sweep_stale_temp() -> None:
    base = tempfile.gettempdir()
    cutoff = time.time() - 24 * 3600
    try:
        names = os.listdir(base)
    except OSError:
        return
    for name in names:
        if not name.startswith(TEMP_PREFIX):
            continue
        path = os.path.join(base, name)
        try:
            if os.path.isdir(path) and os.path.getmtime(path) < cutoff:
                shutil.rmtree(path, ignore_errors=True)
        except OSError:
            continue


def _build_child_env(
    temp_root: str,
    env_file_values: Dict[str, str],
    parent_env: Dict[str, str],
) -> Dict[str, str]:
    child: Dict[str, str] = {}
    for key in ("PATH", "LANG", "LC_ALL", "SYSTEMROOT", "COMSPEC", "PATHEXT"):
        if parent_env.get(key):
            child[key] = parent_env[key]
    for key in PROVIDER_ENV_ALLOWLIST:
        if parent_env.get(key):
            child[key] = parent_env[key]
    child.update(env_file_values)
    home = os.path.join(temp_root, "home")
    data = os.path.join(temp_root, "data")
    config = os.path.join(temp_root, "config")
    cache = os.path.join(temp_root, "cache")
    state = os.path.join(temp_root, "state")
    tmp_dir = os.path.join(temp_root, "tmp")
    isolation = {
        "HOME": home,
        "USERPROFILE": home,
        "XDG_DATA_HOME": data,
        "XDG_CONFIG_HOME": config,
        "XDG_CACHE_HOME": cache,
        "XDG_STATE_HOME": state,
        "APPDATA": os.path.join(temp_root, "appdata"),
        "LOCALAPPDATA": os.path.join(temp_root, "localappdata"),
        "TMPDIR": tmp_dir,
        "TEMP": tmp_dir,
        "TMP": tmp_dir,
        "OPENCODE_DB": os.path.join(data, "opencode", "opencode.db"),
        "OPENCODE_CONFIG_DIR": os.path.join(config, "opencode"),
        "OPENCODE_CONFIG": os.path.join(config, "opencode", "opencode.json"),
        "SERENA_HOME": os.path.join(temp_root, "serena"),
        "OPENCODE_DISABLE_CLAUDE_CODE_PROMPT": "1",
        "CODEGRAPH_TELEMETRY": "0",
        "AGENTS_KIT_MCP_OFFLINE": "1",
    }
    child.update(isolation)
    for key in (
        "OPENCODE_CONFIG_CONTENT",
        "OPENCODE_CLI_CONFIG_CONTENT",
        "OPENCODE_DISABLE_PROJECT_CONFIG",
        "OPENCODE_CLAUDE_PATH",
        "OPENCODE_DISABLE_CLAUDE_CODE_SKILLS",
    ):
        child.pop(key, None)
    return child


def _unsafe_host_config_path(path: str) -> bool:
    real = os.path.realpath(path)
    home = os.path.expanduser("~")
    for forbidden in (
        os.path.join(home, ".config", "opencode"),
        os.path.join(home, ".local", "share", "opencode"),
    ):
        freal = os.path.realpath(forbidden)
        if real == freal or real.startswith(freal + os.sep):
            return True
    return False


def _copy_host_config(host_config: str, dest_dir: str) -> str:
    if os.path.islink(host_config) or not os.path.isdir(host_config):
        raise ValueError("host-config must be a regular directory")
    if _unsafe_host_config_path(host_config):
        raise ValueError("host-config must not point at host OpenCode state")
    os.makedirs(dest_dir, exist_ok=True)
    copied: List[str] = []
    for name in HOST_CONFIG_FILES:
        src = os.path.join(host_config, name)
        if not os.path.exists(src):
            continue
        if os.path.islink(src) or not os.path.isfile(src):
            raise ValueError("host-config contains an unsafe symlink or non-regular file")
        try:
            if os.path.getsize(src) > 1024 * 1024:
                raise ValueError("host-config file is too large")
            dst = os.path.join(dest_dir, name)
            shutil.copyfile(src, dst)
            os.chmod(dst, 0o600)
            copied.append(dst)
        except OSError:
            raise ValueError("host-config file cannot be read")
    if not copied:
        raise ValueError("host-config has no opencode.json or opencode.jsonc")
    return copied[0]


def _read_json_line(stream: Any, timeout: float) -> Optional[Dict[str, Any]]:
    q: "queue.Queue[Any]" = queue.Queue()

    def _reader() -> None:
        try:
            q.put(stream.readline())
        except Exception as exc:
            q.put(exc)

    thread = threading.Thread(target=_reader, daemon=True)
    thread.start()
    try:
        item = q.get(timeout=max(0.1, timeout))
    except queue.Empty:
        return None
    if isinstance(item, Exception) or not item:
        return None
    try:
        data = json.loads(item)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _wait_response(proc: subprocess.Popen, request_id: int, deadline: float) -> Optional[Dict[str, Any]]:
    while time.time() < deadline:
        data = _read_json_line(proc.stdout, max(0.1, deadline - time.time()))
        if data is None:
            if proc.poll() is not None:
                return None
            continue
        if data.get("id") == request_id:
            return data
    return None


def _probe_server(
    entry: Dict[str, Any],
    cwd: str,
    env: Dict[str, str],
    timeout: float,
    tool_name: Optional[str] = None,
    tool_args: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    command = entry.get("command")
    args = entry.get("args") or []
    if isinstance(command, list):
        argv = [str(item) for item in command] + [str(item) for item in args]
    else:
        argv = [str(command)] + [str(item) for item in args]
    popen_kwargs: Dict[str, Any] = {
        "cwd": cwd,
        "env": env,
        "stdin": subprocess.PIPE,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.DEVNULL,
        "text": True,
    }
    if os.name == "nt":
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        popen_kwargs["start_new_session"] = True
    try:
        proc = subprocess.Popen(argv, **popen_kwargs)
    except Exception:
        return {"ok": False, "tools": [], "call_ok": False, "error": "MCP_SERVER_UNAVAILABLE"}
    deadline = time.time() + timeout
    try:
        assert proc.stdin is not None
        proc.stdin.write(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "agents-kit-host-e2e", "version": "1"},
                    },
                }
            )
            + "\n"
        )
        proc.stdin.flush()
        init = _wait_response(proc, 1, deadline)
        if init is None or "result" not in init:
            return {"ok": False, "tools": [], "call_ok": False, "error": "MCP_SERVER_UNAVAILABLE"}
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}) + "\n")
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}) + "\n")
        proc.stdin.flush()
        listed = _wait_response(proc, 2, deadline)
        if listed is None or "result" not in listed:
            return {"ok": False, "tools": [], "call_ok": False, "error": "MCP_SERVER_UNAVAILABLE"}
        tools = sorted(
            str(tool.get("name"))
            for tool in (listed.get("result") or {}).get("tools") or []
            if isinstance(tool, dict) and tool.get("name")
        )
        call_ok = False
        if tool_name:
            proc.stdin.write(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 3,
                        "method": "tools/call",
                        "params": {"name": tool_name, "arguments": tool_args or {}},
                    }
                )
                + "\n"
            )
            proc.stdin.flush()
            called = _wait_response(proc, 3, deadline)
            if called is not None and "result" in called and not (called.get("result") or {}).get("isError"):
                content = (called.get("result") or {}).get("content") or []
                text = " ".join(
                    str(item.get("text") or "") for item in content if isinstance(item, dict)
                )
                call_ok = bool(text.strip())
            if not call_ok:
                return {"ok": False, "tools": tools, "call_ok": False, "error": "INDEXED_RESPONSE_FAILED"}
        return {"ok": True, "tools": tools, "call_ok": call_ok, "error": None}
    finally:
        try:
            if proc.stdin:
                proc.stdin.close()
        except Exception:
            pass
        _terminate_process(proc)
        try:
            if proc.stdout:
                proc.stdout.close()
        except Exception:
            pass


def _seed_repo(
    temp_repo: str, env: Dict[str, str], setup_env: Optional[Dict[str, str]] = None
) -> Tuple[bool, Optional[str], str]:
    os.makedirs(os.path.join(temp_repo, "src"), exist_ok=True)
    os.makedirs(os.path.join(temp_repo, "tests"), exist_ok=True)
    with open(os.path.join(temp_repo, "src", "sample.py"), "w", encoding="utf-8") as handle:
        handle.write("def old_name(value):\n    return value + 1\n\ndef compute(value):\n    return old_name(value) * 2\n")
    with open(os.path.join(temp_repo, "tests", "test_sample.py"), "w", encoding="utf-8") as handle:
        handle.write("from src.sample import compute\n\ndef test_compute():\n    assert compute(1) == 4\n")
    _run_command(["git", "init", "-q"], cwd=temp_repo, env=env, timeout=30)
    kit_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    run_env = dict(env)
    if os.path.isdir(os.path.join(kit_root, "agents_kit")):
        run_env["PYTHONPATH"] = kit_root + (os.pathsep + run_env["PYTHONPATH"] if run_env.get("PYTHONPATH") else "")
    init = _run_command(
        [sys.executable, "-m", "agents_kit", "--repo", temp_repo, "init", "--mcp", "local-codegraph,local-serena"],
        cwd=temp_repo,
        env=run_env,
        timeout=60,
    )
    if init[0] != 0:
        return False, "temp repository init failed", "SETUP_FAILED"
    with open(os.path.join(temp_repo, "pixi.toml"), "w", encoding="utf-8") as handle:
        handle.write(
            "[workspace]\nname = \"mcp-host-e2e-fixture\"\nchannels = [\"conda-forge\"]\nplatforms = [\"osx-64\", \"osx-arm64\", \"linux-64\", \"win-64\"]\n\n"
            "[environments]\nserena = { features = [\"serena\"], solve-group = \"serena\" }\n\n"
            "[feature.serena.dependencies]\npython = \"3.12.*\"\n\n"
            "[feature.serena.pypi-dependencies]\nserena-agent = \"==2.1.0\"\n\n"
            "[tasks]\nmcp-serena = \"serena start-mcp-server --context=ide --project-from-cwd --agent-interface repl\"\n"
        )
    sync = _run_command(
        [sys.executable, "-m", "agents_kit", "--repo", temp_repo, "sync"],
        cwd=temp_repo,
        env=run_env,
        timeout=60,
    )
    if sync[0] != 0:
        return False, "temp repository sync failed", "SETUP_FAILED"
    # Runtime-only local override: use the pinned operator-installed CodeGraph
    # CLI on PATH instead of implicit npm fetch during the isolated host run.
    local_override = {
        "schema": 2,
        "servers": {
            "local-codegraph": {
                "command": "codegraph",
                "args": ["serve", "--mcp"],
            }
        },
    }
    with open(os.path.join(temp_repo, ".agents", "mcp.local.json"), "w", encoding="utf-8") as handle:
        json.dump(local_override, handle, indent=2, sort_keys=True)
        handle.write("\n")
    pixi = shutil.which("pixi")
    if not pixi:
        return False, "pixi CLI is missing", "SERENA_ENV_MISSING"
    # Setup may use the operator's package cache (never credentials or host
    # OpenCode state); only the generated env directory lives inside temp.
    install_env = dict(setup_env or run_env)
    install = _run_command([pixi, "install", "-e", "serena"], cwd=temp_repo, env=install_env, timeout=180)
    if install[0] != 0 or not os.path.isdir(os.path.join(temp_repo, ".pixi", "envs", "serena")):
        return False, "serena pixi environment is unavailable", "SERENA_ENV_MISSING"
    return True, None, "OK"


def _report_servers(report_script: str, repo: str, db_path: str, now_iso: str, env: Dict[str, str]) -> Dict[str, Dict[str, Any]]:
    rc, out, err = _run_command(
        [sys.executable, report_script, "--repo", repo, "--db", db_path, "--since", "7d", "--now", now_iso, "--json"],
        cwd=repo,
        env=env,
        timeout=120,
    )
    if rc != 0:
        raise ValueError("baseline/usage report failed")
    try:
        data = json.loads(out)
    except ValueError:
        raise ValueError("usage report returned invalid JSON")
    if not data.get("ok"):
        raise ValueError("usage report was not ok")
    result: Dict[str, Dict[str, Any]] = {}
    for item in data.get("servers") or []:
        if isinstance(item, dict) and item.get("name"):
            result[str(item["name"])] = {
                "calls": int(item.get("calls") or 0),
                "failures": int(item.get("failures") or 0),
            }
    return result


def _write_evidence(path: str, payload: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="verify-mcp-host-e2e.py")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--host-config", default=None)
    parser.add_argument("--env-file", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--evidence", default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("--allow-custom-servers", action="store_true")
    return parser


def _provider_auth_available(model: str, env_file_values: Dict[str, str], parent_env: Dict[str, str]) -> bool:
    provider = str(model).split("/", 1)[0].strip().lower()
    keys = PROVIDER_ENV_MAP.get(provider)
    if keys is None:
        keys = tuple(PROVIDER_ENV_ALLOWLIST)
    for key in keys:
        if env_file_values.get(key) or parent_env.get(key):
            return True
    return False


def _finish(
    base: Dict[str, Any],
    args: Any,
    evidence_path: str,
    exit_code: int,
    code: Optional[str] = None,
    message: Optional[str] = None,
    skipped: bool = False,
    skip_reason: Optional[str] = None,
    write_evidence: bool = False,
) -> int:
    base["ok"] = exit_code == 0
    base["skipped"] = bool(skipped)
    base["exit_code"] = exit_code
    if skip_reason:
        base["skip_reason"] = skip_reason
    if code and message:
        base["errors"] = [_error(code, message)]
    if exit_code == 0:
        status = "accepted"
    elif exit_code == 1:
        status = "failed"
    else:
        status = "pending"
    signoff = dict(base.get("signoff") or {})
    signoff.update({"status": status, "exit_code": exit_code, "date": base.get("date")})
    if code:
        signoff["reason_code"] = code
    base["signoff"] = signoff
    if write_evidence or args.evidence:
        try:
            _write_evidence(evidence_path, base)
        except OSError:
            if exit_code == 0:
                base["ok"] = False
                base["exit_code"] = 1
                base["signoff"]["status"] = "failed"
                base["signoff"]["exit_code"] = 1
                base["errors"] = [_error("EVIDENCE_WRITE_FAILED", "could not write evidence file")]
                exit_code = 1
            else:
                base["errors"].append(_error("EVIDENCE_WRITE_FAILED", "could not write evidence file"))
    _emit(base, args.json)
    return exit_code


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    repo = os.path.abspath(args.repo)
    host_config = args.host_config or os.environ.get("AGENTS_KIT_MCP_HOST_CONFIG")
    evidence_default = os.path.join(repo, ".cache", "agents-kit", "evidence", "mcp-host-e2e.json")
    evidence_path = os.path.abspath(args.evidence) if args.evidence else evidence_default
    now_iso = _dt.datetime.now(tz=_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    base: Dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "ok": False,
        "skipped": False,
        "date": now_iso,
        "servers": [],
        "errors": [],
        "warnings": [],
        "signoff": {
            "status": "pending",
            "date": now_iso,
            "exit_code": None,
            "owner": None,
            "reason_code": None,
            "unlock": None,
            "rerun_condition": None,
        },
    }
    if os.environ.get("AGENTS_KIT_MCP_HOST_E2E") != "1":
        return _finish(
            base,
            args,
            evidence_path,
            3,
            "prereq_unavailable",
            "AGENTS_KIT_MCP_HOST_E2E is not set",
            skipped=True,
            skip_reason="AGENTS_KIT_MCP_HOST_E2E is not set",
        )
    if not os.path.isdir(repo):
        return _finish(base, args, evidence_path, 2, "USAGE_INVALID", "repo directory does not exist")
    if not host_config or not os.path.isdir(host_config):
        return _finish(
            base,
            args,
            evidence_path,
            3,
            "prereq_unavailable",
            "host-config directory is missing",
            skipped=True,
            skip_reason="host-config is missing",
        )
    env_file_values: Dict[str, str] = {}
    if args.env_file:
        try:
            env_file_values = _parse_env_file(args.env_file)
        except ValueError as exc:
            return _finish(base, args, evidence_path, 2, "ENV_FILE_INVALID", str(exc))
    extra_managed = [
        part for part in os.environ.get("AGENTS_KIT_MCP_HOST_E2E_MANAGED_CONFIG_PATHS", "").split(os.pathsep) if part
    ]
    if _managed_config_present(extra_managed):
        return _finish(
            base,
            args,
            evidence_path,
            3,
            "prereq_unavailable",
            "MANAGED_CONFIG_PRESENT",
            skipped=True,
            skip_reason="managed OpenCode configuration is present",
        )
    model = args.model or _parse_host_model(host_config)
    if not model:
        return _finish(
            base,
            args,
            evidence_path,
            3,
            "prereq_unavailable",
            "MODEL_MISSING",
            skipped=True,
            skip_reason="model is missing",
        )
    opencode_bin = shutil.which("opencode")
    if not opencode_bin:
        return _finish(
            base,
            args,
            evidence_path,
            3,
            "prereq_unavailable",
            "OPENCODE_MISSING",
            skipped=True,
            skip_reason="opencode CLI is missing",
        )
    if not shutil.which("codegraph"):
        return _finish(
            base,
            args,
            evidence_path,
            3,
            "prereq_unavailable",
            "CODEGRAPH_MISSING",
            skipped=True,
            skip_reason="codegraph CLI is missing",
        )
    if not shutil.which("pixi"):
        return _finish(
            base,
            args,
            evidence_path,
            3,
            "prereq_unavailable",
            "PIXI_MISSING",
            skipped=True,
            skip_reason="pixi CLI is missing",
        )
    if not shutil.which("node"):
        return _finish(
            base,
            args,
            evidence_path,
            3,
            "prereq_unavailable",
            "NODE_MISSING",
            skipped=True,
            skip_reason="node runtime is missing",
        )
    if not _provider_auth_available(str(model), env_file_values, dict(os.environ)):
        return _finish(
            base,
            args,
            evidence_path,
            3,
            "prereq_unavailable",
            "PROVIDER_AUTH_MISSING",
            skipped=True,
            skip_reason="allowlisted provider auth is missing",
        )
    _sweep_stale_temp()
    temp_root = tempfile.mkdtemp(prefix=TEMP_PREFIX)
    try:
        os.chmod(temp_root, 0o700)
    except OSError:
        pass
    try:
        temp_repo = os.path.join(temp_root, "repo")
        os.makedirs(temp_repo)
        parent_env = dict(os.environ)
        child_env = _build_child_env(temp_root, env_file_values, parent_env)
        for key in (
            "HOME",
            "USERPROFILE",
            "XDG_DATA_HOME",
            "XDG_CONFIG_HOME",
            "XDG_CACHE_HOME",
            "XDG_STATE_HOME",
            "APPDATA",
            "LOCALAPPDATA",
            "TMPDIR",
            "TEMP",
            "TMP",
            "OPENCODE_DB",
            "OPENCODE_CONFIG_DIR",
            "OPENCODE_CONFIG",
            "SERENA_HOME",
        ):
            if key in ("OPENCODE_DB", "OPENCODE_CONFIG"):
                os.makedirs(os.path.dirname(child_env[key]), exist_ok=True)
            else:
                os.makedirs(child_env[key], exist_ok=True)
        # Copy only allowlisted non-secret OpenCode config files into private temp config dir.
        try:
            copied_config = _copy_host_config(host_config, child_env["OPENCODE_CONFIG_DIR"])
        except ValueError as exc:
            return _finish(base, args, evidence_path, 2, "HOST_CONFIG_INVALID", str(exc))
        child_env["OPENCODE_CONFIG"] = copied_config
        setup_env: Dict[str, str] = {}
        for key in ("PATH", "HOME", "USERPROFILE", "LANG", "LC_ALL", "SYSTEMROOT", "COMSPEC", "PATHEXT", "TMPDIR", "TEMP", "TMP"):
            if parent_env.get(key):
                setup_env[key] = parent_env[key]
        ok, reason, reason_code = _seed_repo(temp_repo, child_env, setup_env)
        if not ok:
            if reason_code == "SERENA_ENV_MISSING":
                return _finish(
                    base,
                    args,
                    evidence_path,
                    3,
                    "prereq_unavailable",
                    "SERENA_ENV_MISSING",
                    skipped=True,
                    skip_reason=reason or "serena pixi environment is unavailable",
                )
            return _finish(base, args, evidence_path, 2, "SETUP_FAILED", reason or "temp repo setup failed")
        # CodeGraph index build inside temp repo; no network/telemetry.
        index_env = dict(child_env)
        index_env["CODEGRAPH_TELEMETRY"] = "0"
        rc, out, err = _run_command(["codegraph", "init", "--yes", "--local-only"], cwd=temp_repo, env=index_env, timeout=120)
        if rc != 0:
            return _finish(base, args, evidence_path, 1, "CODEGRAPH_INDEX_FAILED", "codegraph index build failed")
        if not os.path.isdir(os.path.join(temp_repo, ".codegraph")):
            return _finish(base, args, evidence_path, 1, "CODEGRAPH_INDEX_MISSING", "codegraph index output was not created")
        # Preflight path containment via opencode debug paths (fail closed).
        rc, out, err = _run_command([opencode_bin, "debug", "paths"], cwd=temp_repo, env=child_env, timeout=10)
        temp_real = os.path.realpath(temp_root)
        checked_paths = 0
        if rc == 0 and out.strip():
            for line in out.splitlines():
                parts = line.split(None, 1)
                if len(parts) != 2:
                    continue
                candidate = parts[1].strip()
                if not candidate:
                    continue
                checked_paths += 1
                real = os.path.realpath(candidate)
                try:
                    contained = os.path.commonpath([temp_real, real]) == temp_real
                except ValueError:
                    contained = False
                if not contained:
                    return _finish(
                        base,
                        args,
                        evidence_path,
                        3,
                        "PATH_CONTAINMENT_FAILED",
                        "OpenCode resolved a path outside temp isolation",
                        skipped=True,
                        skip_reason="OpenCode path containment failed",
                    )
        if checked_paths == 0:
            return _finish(
                base,
                args,
                evidence_path,
                3,
                "PATH_CONTAINMENT_FAILED",
                "could not verify OpenCode path containment",
                skipped=True,
                skip_reason="OpenCode path containment could not be verified",
            )
        for key in (
            "HOME",
            "USERPROFILE",
            "XDG_DATA_HOME",
            "XDG_CONFIG_HOME",
            "XDG_CACHE_HOME",
            "XDG_STATE_HOME",
            "OPENCODE_DB",
            "OPENCODE_CONFIG_DIR",
            "OPENCODE_CONFIG",
            "SERENA_HOME",
        ):
            if os.path.commonpath([temp_real, os.path.realpath(child_env[key])]) != temp_real:
                return _finish(
                    base,
                    args,
                    evidence_path,
                    3,
                    "PATH_CONTAINMENT_FAILED",
                    "isolation path escaped temp root",
                    skipped=True,
                    skip_reason="isolation path escaped temp root",
                )
        containment_mode = "opencode-debug-paths"
        router_path = os.path.join(temp_repo, "AGENTS.md")
        router_text = ""
        if os.path.isfile(router_path):
            with open(router_path, encoding="utf-8") as handle:
                router_text = handle.read()
        if "<!-- BEGIN:agents-mcp -->" not in router_text:
            return _finish(base, args, evidence_path, 1, "ROUTER_MISSING", "temp AGENTS.md does not contain agents-mcp router")
        db_path = child_env["OPENCODE_DB"]
        report_script = os.path.join(temp_repo, ".cache", "agents-kit", "tools", "mcp-usage-report.py")
        if not os.path.isfile(report_script):
            return _finish(base, args, evidence_path, 2, "REPORT_MISSING", "materialized usage report script is missing")
        try:
            with open(os.path.join(temp_repo, ".mcp.json"), encoding="utf-8") as handle:
                mcp_data = json.load(handle)
            required_map = {
                str(k): v for k, v in (mcp_data.get("mcpServers") or {}).items() if isinstance(v, dict)
            }
        except Exception:
            return _finish(base, args, evidence_path, 2, "MCP_CONFIG_INVALID", "temp .mcp.json is invalid")
        required = sorted(required_map.keys())
        for name in required:
            if name not in BUILTIN_SERVERS and not args.allow_custom_servers:
                return _finish(
                    base,
                    args,
                    evidence_path,
                    2,
                    "MCP_CUSTOM_SERVER_REJECTED",
                    "custom MCP server requires --allow-custom-servers",
                )
        probe_timeout = max(5.0, min(60.0, float(args.timeout)))
        probe_info: Dict[str, Dict[str, Any]] = {}
        for name in required:
            entry = required_map[name]
            if name == "local-codegraph":
                probe = _probe_server(
                    entry,
                    temp_repo,
                    child_env,
                    probe_timeout,
                    tool_name="codegraph_explore",
                    tool_args={"query": "old_name", "projectPath": temp_repo},
                )
                if not probe.get("ok"):
                    if probe.get("error") == "INDEXED_RESPONSE_FAILED":
                        return _finish(
                            base,
                            args,
                            evidence_path,
                            1,
                            "INDEXED_RESPONSE_FAILED",
                            "codegraph_explore did not return an indexed response",
                        )
                    if probe.get("tools"):
                        return _finish(
                            base,
                            args,
                            evidence_path,
                            1,
                            "TOOLS_LIST_ASSERTION_FAILED",
                            "codegraph_explore tool was not exposed",
                        )
                    return _finish(
                        base,
                        args,
                        evidence_path,
                        3,
                        "prereq_unavailable",
                        "MCP_SERVER_UNAVAILABLE",
                        skipped=True,
                        skip_reason="codegraph MCP server could not be probed",
                    )
                if "codegraph_explore" not in (probe.get("tools") or []):
                    return _finish(
                        base,
                        args,
                        evidence_path,
                        1,
                        "TOOLS_LIST_ASSERTION_FAILED",
                        "codegraph_explore tool was not exposed",
                    )
                probe_info[name] = {"tools_count": len(probe.get("tools") or []), "tools_ok": True, "indexed_ok": True}
            elif name == "local-serena":
                probe = _probe_server(entry, temp_repo, child_env, probe_timeout)
                if not probe.get("ok"):
                    return _finish(
                        base,
                        args,
                        evidence_path,
                        3,
                        "prereq_unavailable",
                        "MCP_SERVER_UNAVAILABLE",
                        skipped=True,
                        skip_reason="serena MCP server could not be probed",
                    )
                tools = set(probe.get("tools") or [])
                if not {"initial_instructions", "serena_repl"}.issubset(tools):
                    return _finish(
                        base,
                        args,
                        evidence_path,
                        1,
                        "TOOLS_LIST_ASSERTION_FAILED",
                        "serena REPL tools were not exposed",
                    )
                probe_info[name] = {"tools_count": len(tools), "tools_ok": True}
            else:
                probe = _probe_server(entry, temp_repo, child_env, probe_timeout)
                if not probe.get("ok"):
                    return _finish(
                        base,
                        args,
                        evidence_path,
                        3,
                        "prereq_unavailable",
                        "MCP_SERVER_UNAVAILABLE",
                        skipped=True,
                        skip_reason="MCP server could not be probed",
                    )
                probe_info[name] = {"tools_count": len(probe.get("tools") or []), "tools_ok": True}
        baseline: Dict[str, Dict[str, Any]] = {}
        baseline_now = now_iso
        if os.path.isfile(db_path):
            try:
                baseline = _report_servers(report_script, temp_repo, db_path, baseline_now, child_env)
            except ValueError as exc:
                return _finish(base, args, evidence_path, 1, "BASELINE_FAILED", str(exc))
        run_rc, run_out, run_err = _run_command(
            [opencode_bin, "run", "--standalone", "--model", str(model), "--auto", PROMPT],
            cwd=temp_repo,
            env=child_env,
            timeout=max(1.0, float(args.timeout)),
        )
        if run_rc == 124:
            return _finish(base, args, evidence_path, 1, "HOST_RUN_TIMEOUT", "opencode run timed out")
        if run_rc != 0:
            return _finish(base, args, evidence_path, 1, "HOST_RUN_FAILED", "opencode run failed")
        if not os.path.isfile(db_path):
            return _finish(base, args, evidence_path, 1, "DB_MISSING", "OpenCode database was not created")
        trial_now = _dt.datetime.now(tz=_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        try:
            post = _report_servers(report_script, temp_repo, db_path, trial_now, child_env)
        except ValueError as exc:
            return _finish(base, args, evidence_path, 1, "POST_REPORT_FAILED", str(exc))
        evidence_servers = []
        assertion_failures = []
        for name in required:
            before = baseline.get(name, {"calls": 0, "failures": 0})
            after = post.get(name, {"calls": 0, "failures": 0})
            delta_calls = after["calls"] - before["calls"]
            delta_failures = after["failures"] - before["failures"]
            status = "ok" if delta_calls >= 1 and delta_failures == 0 else "failed"
            if status != "ok":
                assertion_failures.append(name)
            evidence_servers.append(
                {
                    "name": name,
                    "baseline_calls": before["calls"],
                    "baseline_failures": before["failures"],
                    "calls": after["calls"],
                    "failures": after["failures"],
                    "delta_calls": delta_calls,
                    "delta_failures": delta_failures,
                    "tools_count": int((probe_info.get(name) or {}).get("tools_count", 0)),
                    "tools_ok": bool((probe_info.get(name) or {}).get("tools_ok")),
                    "status": status,
                }
            )
        instruction_evidence = "router-present-probe"
        try:
            import sqlite3

            conn = sqlite3.connect(db_path)
            try:
                tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if "instruction_entry" in tables:
                    count = conn.execute("SELECT count(*) FROM instruction_entry").fetchone()[0]
                    instruction_evidence = "instruction_entry" if count else "instruction_entry-empty"
                elif "instruction_state" in tables:
                    count = conn.execute("SELECT count(*) FROM instruction_state").fetchone()[0]
                    instruction_evidence = "instruction_state" if count else "instruction_state-empty"
            finally:
                conn.close()
        except Exception:
            pass
        version = "unknown"
        vrc, vout, _verr = _run_command([opencode_bin, "--version"], cwd=temp_repo, env=child_env, timeout=10)
        if vrc == 0 and vout.strip():
            version = _sanitize_text(vout.strip().splitlines()[-1], 80)
        base.update(
            {
                "ok": not assertion_failures,
                "exit_code": 0 if not assertion_failures else 1,
                "opencode_version": version,
                "model": str(model),
                "provider_id": str(model).split("/", 1)[0] if "/" in str(model) else "",
                "router_sha256": hashlib.sha256(router_text.encode("utf-8")).hexdigest(),
                "mcp_json_sha256": _sha256_file(os.path.join(temp_repo, ".mcp.json")),
                "prompt_sha256": hashlib.sha256(PROMPT.encode("utf-8")).hexdigest(),
                "instruction_evidence": instruction_evidence,
                "containment_mode": containment_mode,
                "servers": evidence_servers,
            }
        )
        if assertion_failures:
            base["errors"] = [
                _error("PER_SERVER_ASSERTION_FAILED", "one or more required MCP servers did not satisfy delta assertions")
            ]
        return _finish(
            base,
            args,
            evidence_path,
            0 if not assertion_failures else 1,
            write_evidence=True,
        )
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
