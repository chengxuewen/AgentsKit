#!/usr/bin/env python3
"""Opt-in live MCP launcher smoke helper (standalone stdlib Python 3.8+)."""

from __future__ import annotations

import argparse
import json
import os
import queue
import signal
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

SCHEMA_VERSION = 1
BUILTIN_ALLOWLIST = {
    "local-codegraph",
    "local-playwright",
    "local-serena",
    "local-mcap",
}


def _sanitize_text(value: Any, max_len: int = 240) -> str:
    text = str(value)
    import re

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


def _emit(payload: Dict[str, Any], as_json: bool) -> None:
    if as_json:
        sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    else:
        if payload.get("skipped"):
            sys.stdout.write("skipped: %s\n" % payload.get("skip_reason", "prerequisite unavailable"))
        else:
            for item in payload.get("servers") or []:
                sys.stdout.write("%s: %s\n" % (item.get("name"), item.get("status")))
            for err in payload.get("errors") or []:
                sys.stderr.write("error: %s: %s\n" % (err.get("code"), err.get("message")))


def _terminate_process(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                capture_output=True,
                timeout=5,
            )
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


def _read_json_line(stream: Any, timeout: float) -> Optional[Dict[str, Any]]:
    q: "queue.Queue[Any]" = queue.Queue()

    def _reader() -> None:
        try:
            line = stream.readline()
            q.put(line)
        except Exception as exc:
            q.put(exc)

    thread = threading.Thread(target=_reader, daemon=True)
    thread.start()
    try:
        item = q.get(timeout=timeout)
    except queue.Empty:
        return None
    if isinstance(item, Exception):
        return None
    if not item:
        return None
    try:
        data = json.loads(item)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _send(proc: subprocess.Popen, payload: Dict[str, Any]) -> None:
    assert proc.stdin is not None
    proc.stdin.write(json.dumps(payload) + "\n")
    proc.stdin.flush()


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


def _run_server(
    name: str,
    entry: Dict[str, Any],
    timeout: float,
    offline: bool,
    safe_calls: List[Tuple[str, str]],
    cwd: Optional[str] = None,
) -> Dict[str, Any]:
    command = entry.get("command")
    args = entry.get("args") or []
    if isinstance(command, list):
        argv = [str(x) for x in command] + [str(x) for x in args]
    else:
        argv = [str(command)] + [str(x) for x in args]
    env = dict(os.environ)
    entry_env = entry.get("env") or {}
    if isinstance(entry_env, dict):
        for key, value in entry_env.items():
            env[str(key)] = str(value)
    if offline:
        env["AGENTS_KIT_MCP_OFFLINE"] = "1"
    popen_kwargs: Dict[str, Any] = {
        "stdin": subprocess.PIPE,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.DEVNULL,
        "text": True,
        "env": env,
        "bufsize": 1,
    }
    if cwd:
        popen_kwargs["cwd"] = cwd
    if os.name == "nt":
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        popen_kwargs["start_new_session"] = True
    try:
        proc = subprocess.Popen(argv, **popen_kwargs)
    except FileNotFoundError:
        return {
            "name": name,
            "status": "skipped",
            "tools": [],
            "error": _error("MCP_SERVER_PREREQ_MISSING", "server executable is unavailable"),
        }
    except Exception:
        return {
            "name": name,
            "status": "failed",
            "tools": [],
            "error": _error("MCP_SERVER_SPAWN_FAILED", "could not start MCP server"),
        }
    deadline = time.time() + timeout
    try:
        _send(
            proc,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "agents-kit", "version": "0.1.0"},
                },
            },
        )
        init = _wait_response(proc, 1, deadline)
        if init is None or "result" not in init:
            return {
                "name": name,
                "status": "failed",
                "tools": [],
                "error": _error("MCP_PROTOCOL_ERROR", "initialize handshake failed or timed out"),
            }
        _send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
        _send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        listed = _wait_response(proc, 2, deadline)
        if listed is None or "result" not in listed:
            return {
                "name": name,
                "status": "failed",
                "tools": [],
                "error": _error("MCP_PROTOCOL_ERROR", "tools/list failed or timed out"),
            }
        tools_raw = (listed.get("result") or {}).get("tools") or []
        tools = sorted(str(tool.get("name")) for tool in tools_raw if isinstance(tool, dict) and tool.get("name"))
        for server_name, tool_name in safe_calls:
            if server_name != name:
                continue
            if tool_name not in tools:
                return {
                    "name": name,
                    "status": "failed",
                    "tools": tools,
                    "error": _error("MCP_SAFE_CALL_REJECTED", "allowlisted safe tool is not exposed by server"),
                }
            _send(
                proc,
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": tool_name, "arguments": {}},
                },
            )
            called = _wait_response(proc, 3, deadline)
            if called is None or "result" not in called or (called.get("result") or {}).get("isError"):
                return {
                    "name": name,
                    "status": "failed",
                    "tools": tools,
                    "error": _error("MCP_SAFE_CALL_FAILED", "allowlisted safe tool call failed"),
                }
        return {"name": name, "status": "ok", "tools": tools}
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



def _load_mcp_servers(repo: str) -> Dict[str, Dict[str, Any]]:
    path = os.path.join(repo, ".mcp.json")
    if not os.path.isfile(path):
        raise ValueError("generated .mcp.json is missing")
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        raise ValueError("generated .mcp.json is invalid")
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(servers, dict):
        raise ValueError("generated .mcp.json has no mcpServers object")
    return {str(k): v for k, v in servers.items() if isinstance(v, dict)}


def _is_launcher_entry(entry: Dict[str, Any]) -> bool:
    command = str(entry.get("command") or "").replace("\\", "/")
    return command.endswith("scripts/agents/mcp-launch.sh") or command.endswith("scripts/agents/mcp-launch.cmd") or command.endswith("scripts/agents/mcp-launch.py")


def _is_standard_builtin_entry(name: str, entry: Dict[str, Any]) -> bool:
    command = str(entry.get("command") or "").replace("\\", "/")
    if command not in (
        "scripts/agents/mcp-launch.sh",
        "scripts/agents/mcp-launch.cmd",
        "scripts/agents/mcp-launch.py",
    ):
        return False
    if list(entry.get("args") or []) != [name]:
        return False
    for key in ("env", "environment", "url", "headers"):
        if entry.get(key):
            return False
    return True


def _parse_safe_calls(values: List[str]) -> List[Tuple[str, str]]:
    result: List[Tuple[str, str]] = []
    for value in values or []:
        text = str(value)
        if "." in text:
            server, tool = text.split(".", 1)
        else:
            raise ValueError("safe-call must be SERVER.TOOL")
        if not server or not tool:
            raise ValueError("safe-call must be SERVER.TOOL or SERVER:TOOL")
        result.append((server, tool))
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="verify-mcp-e2e.py")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--servers", default=None, help="comma-separated server names; default: all enabled allowlisted built-ins")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--allow-custom-servers", action="store_true")
    parser.add_argument("--allow-fetch", action="store_true")
    parser.add_argument("--safe-call", action="append", default=[])
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    repo = os.path.abspath(args.repo)
    base: Dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "servers": [],
        "skipped": False,
        "errors": [],
    }
    if os.environ.get("AGENTS_KIT_MCP_E2E") != "1":
        base["skipped"] = True
        base["skip_reason"] = "AGENTS_KIT_MCP_E2E is not set"
        base["ok"] = False
        _emit(base, args.json)
        return 3
    if not os.path.isdir(repo):
        base["errors"] = [_error("USAGE_INVALID", "repo directory does not exist")]
        _emit(base, args.json)
        return 2
    try:
        servers = _load_mcp_servers(repo)
        safe_calls = _parse_safe_calls(args.safe_call)
    except ValueError as exc:
        base["errors"] = [_error("USAGE_INVALID", str(exc))]
        _emit(base, args.json)
        return 2
    selected: List[str]
    if args.servers:
        selected = [part.strip() for part in str(args.servers).split(",") if part.strip()]
    else:
        selected = sorted(name for name in servers if name in BUILTIN_ALLOWLIST)
        if not selected:
            selected = sorted(servers.keys())
    for name in selected:
        if name not in servers:
            base["errors"].append(_error("USAGE_INVALID", "requested MCP server is not enabled in .mcp.json"))
            continue
        entry = servers[name]
        builtin = name in BUILTIN_ALLOWLIST
        if not builtin and not args.allow_custom_servers:
            base["errors"].append(_error("MCP_CUSTOM_SERVER_REJECTED", "custom MCP server requires --allow-custom-servers"))
            continue
        if builtin and not _is_standard_builtin_entry(name, entry) and not args.allow_custom_servers:
            base["errors"].append(
                _error("MCP_OVERRIDE_REJECTED", "built-in MCP server override requires --allow-custom-servers")
            )
            continue
        if not entry.get("command"):
            base["errors"].append(_error("MCP_SERVER_INVALID", "MCP server entry has no command"))
            continue
        result = _run_server(
            name,
            entry,
            max(0.5, float(args.timeout)),
            offline=not args.allow_fetch,
            safe_calls=safe_calls,
            cwd=repo,
        )
        base["servers"].append(result)
    if any(item.get("status") == "skipped" for item in base["servers"]) and not any(
        item.get("status") == "failed" for item in base["servers"]
    ):
        base["skipped"] = True
        base["skip_reason"] = "server prerequisite unavailable"
    base["errors"].extend(item["error"] for item in base["servers"] if item.get("error"))
    config_codes = ("USAGE_INVALID", "MCP_CUSTOM_SERVER_REJECTED", "MCP_OVERRIDE_REJECTED", "MCP_SERVER_INVALID")
    if any(err.get("code") in config_codes for err in base["errors"]):
        base["ok"] = False
        _emit(base, args.json)
        return 2
    failed = any(item.get("status") == "failed" for item in base["servers"]) or bool(
        [err for err in base["errors"] if err.get("code") not in ("MCP_SERVER_PREREQ_MISSING",)]
    )
    if failed:
        base["ok"] = False
        _emit(base, args.json)
        return 1 if base["servers"] else 2
    if base["skipped"]:
        base["ok"] = False
        _emit(base, args.json)
        return 3
    base["ok"] = True
    _emit(base, args.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
