"""Offline MCP probe helper (module CLI, not a CLI subcommand action).

Launches one configured MCP server through the effective config/launcher,
performs JSON-RPC initialize/tools/list smoke checks, and for the derived
memory server validates the probe-root protocol, exact read-only tool
allowlist, hidden write rejection, and text-search sentinel.

CLI: ``python3 -m agents_kit.mcp.probe --repo PATH [--memory-policy FILE]
[--probe-mode --probe-root DIR] [server]``
Exit 0 success, 3 visible SKIP, 1 failure, 2 usage/validation.
"""

from __future__ import annotations

import hashlib
import json
import os
import select
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional

from ..memory import (
    BASIC_MEMORY_VERSION,
    SUPPORTED_MEMORY_TOOLS,
)
from ..memory_policy import MemoryPolicyError, resolve_memory_descriptor
from ..memory_task import TaskError, validate_probe_root

READ_ONLY_MEMORY_WRITE_TOOLS = {
    "bm_write", "bm_edit", "bm_delete", "bm_move",
    "bm_project_create", "bm_project_delete",
}
EXPECTED_MEMORY_TOOLS = set(SUPPORTED_MEMORY_TOOLS.get(BASIC_MEMORY_VERSION, ()))

# Made importable for tests, mirroring host validator semantics.
def validate_memory_tools(tools: Any) -> List[str]:
    if not isinstance(tools, list) or not tools:
        raise ProbeError("server returned no tools")
    names = set()
    for tool in tools:
        if not isinstance(tool, dict):
            raise ProbeError("malformed tool entry")
        name = tool.get("name")
        if not isinstance(name, str) or not name:
            raise ProbeError("tool without a name")
        names.add(name)
        ann = tool.get("annotations") or {}
        if ann.get("readOnlyHint") is not True:
            raise ProbeError("tool %s lacks readOnlyHint=true regression signal" % name)
    if names != EXPECTED_MEMORY_TOOLS:
        missing = sorted(EXPECTED_MEMORY_TOOLS - names)
        extra = sorted(names - EXPECTED_MEMORY_TOOLS)
        raise ProbeError("tool allowlist drift: missing=%s extra=%s" % (missing, extra))
    if names & READ_ONLY_MEMORY_WRITE_TOOLS:
        raise ProbeError("read-only memory server exposed write tools: %s"
                         % sorted(names & READ_ONLY_MEMORY_WRITE_TOOLS))
    return sorted(names)


class ProbeError(RuntimeError):
    pass


def _send(proc: subprocess.Popen, payload: Dict[str, Any]) -> None:
    line = json.dumps(payload) + "\n"
    proc.stdin.write(line.encode())
    proc.stdin.flush()


def _read_response(proc: subprocess.Popen, want_id: int, deadline: float) -> Optional[Dict[str, Any]]:
    buf = b""
    while time.time() < deadline:
        ready, _, _ = select.select([proc.stdout], [], [], 0.5)
        if not ready:
            continue
        chunk = proc.stdout.readline()
        if not chunk:
            return None
        buf += chunk
        text = buf.decode(errors="replace").strip()
        try:
            msg = json.loads(text)
        except ValueError:
            buf = b""
            continue
        buf = b""
        if msg.get("id") == want_id:
            return msg
    return None


def _entry(repo: str, server: str) -> Dict[str, Any]:
    try:
        with open(os.path.join(repo, ".mcp.json"), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    entry = (data.get("mcpServers") or {}).get(server)
    return entry if isinstance(entry, dict) else {}


def _launcher_command(repo: str, server: str) -> List[str]:
    launcher = "scripts/agents/mcp-launch.sh"
    try:
        with open(os.path.join(repo, ".agents", "mcp.json"), encoding="utf-8") as handle:
            cfg = json.load(handle)
        if isinstance(cfg, dict) and isinstance(cfg.get("launcher"), str) and cfg.get("launcher"):
            launcher = cfg["launcher"]
    except (OSError, ValueError):
        pass
    path = launcher if os.path.isabs(launcher) else os.path.join(repo, *launcher.split("/"))
    if os.name == "nt" and path.lower().endswith(".sh"):
        path = path[:-3] + ".cmd"
    if os.name == "nt":
        return ["cmd", "/c", path, server]
    if path.lower().endswith(".sh") and not os.access(path, os.X_OK):
        return ["bash", path, server]
    return [path, server]


def _server_command(repo: str, server: str, extra: List[str]) -> List[str]:
    entry = _entry(repo, server)
    command = entry.get("command")
    args = entry.get("args")
    if isinstance(command, str) and command and isinstance(args, list):
        argv = [command] + [str(item) for item in args]
    else:
        argv = _launcher_command(repo, server)
    return argv + list(extra)


def _canonical_snapshot(repo: str) -> Dict[str, str]:
    result: Dict[str, str] = {}
    base = os.path.join(repo, ".agents", "memorys")
    for dirpath, _dirs, filenames in os.walk(base):
        for filename in sorted(filenames):
            full = os.path.join(dirpath, filename)
            rel = os.path.relpath(full, repo).replace(os.sep, "/")
            with open(full, "rb") as handle:
                result[rel] = hashlib.sha256(handle.read()).hexdigest()
    return result


def _repo_cache_snapshot(repo: str) -> Dict[str, int]:
    result: Dict[str, int] = {}
    base = os.path.join(repo, ".cache", "agents-kit", "memory")
    if not os.path.isdir(base):
        return result
    ignored = {"memory.db-wal", "memory.db-shm", "basic-memory.log"}
    for dirpath, _dirs, filenames in os.walk(base):
        for filename in sorted(filenames):
            if filename in ignored:
                continue
            full = os.path.join(dirpath, filename)
            rel = os.path.relpath(full, repo).replace(os.sep, "/")
            try:
                result[rel] = os.stat(full).st_size
            except OSError:
                continue
    return result


def _module_env() -> Dict[str, str]:
    env = dict(os.environ)
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = root + (os.pathsep + existing if existing else "")
    return env


def _memory_task_cli(repo: str, policy_path: str, *args: str) -> List[str]:
    return [
        sys.executable, "-m", "agents_kit.memory_task",
        "--repo", repo, "--policy", policy_path, *args,
    ]


def _memory_binary_present(repo: str, policy: Dict[str, Any]) -> bool:
    candidates = policy.get("binary_candidates") or [
        ".agents/.pixi/envs/default/bin/basic-memory",
        ".pixi/envs/default/bin/basic-memory",
    ]
    for rel in candidates:
        path = rel if os.path.isabs(rel) else os.path.join(repo, *str(rel).split("/"))
        if os.access(path, os.X_OK):
            return True
    return bool(shutil.which("basic-memory"))


def _probe_memory(repo: str, server: str, memory_policy: Optional[str], explicit_root: Optional[str]) -> int:
    policy: Optional[Dict[str, Any]] = None
    if memory_policy:
        try:
            desc = resolve_memory_descriptor(repo, policy_path=memory_policy)
        except (MemoryPolicyError, OSError) as exc:
            print("PROBE FAIL: memory descriptor: %s" % exc)
            return 1
        if desc.get("fail_closed"):
            print("PROBE FAIL: descriptor fail-closed: %s" % "; ".join(desc["problems"]))
            return 1
        if not (desc.get("supported") and desc.get("mcp_enabled")):
            print("PROBE FAIL: memory MCP is not active for backend %s" % desc.get("backend"))
            return 1
        policy = desc["policy"]
        if not _memory_binary_present(repo, policy):
            print("PROBE SKIP: basic-memory not provisioned (run: agents-kit mcp setup)")
            return 3
    created_root = False
    if explicit_root:
        try:
            root = validate_probe_root(explicit_root, policy)
        except TaskError as exc:
            print("PROBE FAIL: %s" % exc)
            return 2
    else:
        root = tempfile.mkdtemp(prefix="agents-kit-memory-probe-", dir=tempfile.gettempdir())
        os.chmod(root, 0o700)
        try:
            root = validate_probe_root(root, policy)
        except TaskError as exc:
            print("PROBE FAIL: %s" % exc)
            return 2
        created_root = True
    try:
        notes = os.path.join(root, "notes")
        os.makedirs(notes, mode=0o700, exist_ok=True)
        with open(os.path.join(notes, "seed.md"), "w", encoding="utf-8") as handle:
            handle.write("# Probe Seed\n\nProbe sentinel alpha.\n")
        canon_before = _canonical_snapshot(repo)
        cache_before = _repo_cache_snapshot(repo)
        if policy is not None and memory_policy:
            ver = subprocess.run(
                _memory_task_cli(repo, memory_policy, "version"),
                cwd=repo, env=_module_env(), capture_output=True, text=True, timeout=60,
            )
            if ver.returncode != 0 or policy.get("version", BASIC_MEMORY_VERSION) not in (ver.stdout + ver.stderr):
                raise ProbeError("basic-memory version check failed: %s"
                                 % ((ver.stdout + ver.stderr).strip()[:300]))
            reindex = subprocess.run(
                _memory_task_cli(repo, memory_policy, "reindex-search", "--probe-mode", "--probe-root", root),
                cwd=repo, env=_module_env(), capture_output=True, text=True, timeout=120,
            )
            if reindex.returncode != 0:
                raise ProbeError("search-only pre-index failed: %s"
                                 % ((reindex.stdout + reindex.stderr).strip()[:400]))
        cmd = _server_command(repo, server, ["--probe-mode", "--probe-root", root])
        env = dict(_module_env())
        env.pop("POLYORCH_MEMORY_PROBE", None)
        try:
            proc = subprocess.Popen(
                cmd, cwd=repo, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        except OSError as exc:
            raise ProbeError("failed to launch %s: %s" % (server, exc))
        try:
            _send(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                         "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                    "clientInfo": {"name": "mcp-probe", "version": "1"}}})
            init = _read_response(proc, 1, time.time() + 60)
            if not init:
                err = (proc.stderr.read(2000) or b"").decode(errors="replace")[:500]
                raise ProbeError("no initialize response: %s" % err)
            _send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})
            _send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
            resp = _read_response(proc, 2, time.time() + 60)
            if not resp or resp.get("error"):
                raise ProbeError("tools/list failed: %s" % json.dumps(resp)[:400])
            names = validate_memory_tools(resp.get("result", {}).get("tools", []))
            _send(proc, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                         "params": {"name": "bm_write", "arguments": {"content": "x"}}})
            write_resp = _read_response(proc, 3, time.time() + 30)
            if not write_resp:
                raise ProbeError("no response to hidden write call")
            if not write_resp.get("error"):
                result = write_resp.get("result") or {}
                if not result.get("isError"):
                    raise ProbeError("hidden write tool call unexpectedly succeeded")
            _send(proc, {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                         "params": {"name": "bm_search",
                                    "arguments": {"query": "Probe sentinel alpha",
                                                  "mode": "text", "project": "main"}}})
            search = _read_response(proc, 4, time.time() + 60)
            if not search or search.get("error"):
                raise ProbeError("bm_search failed: %s" % json.dumps(search)[:400])
            if "Probe sentinel alpha" not in json.dumps(search.get("result", {})):
                raise ProbeError("bm_search text smoke did not find seeded note")
        finally:
            try:
                proc.stdin.close()
            except Exception:
                pass
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        fast_dir = os.path.join(root, "fastembed_cache")
        model_files: List[str] = []
        if os.path.isdir(fast_dir):
            for dirpath, _dirs, files in os.walk(fast_dir):
                model_files.extend(os.path.join(dirpath, f) for f in files)
        if model_files:
            raise ProbeError("text-only probe created fastembed model files: %s" % model_files[:3])
        if _canonical_snapshot(repo) != canon_before:
            raise ProbeError("canonical .agents/memorys changed during probe")
        if _repo_cache_snapshot(repo) != cache_before:
            raise ProbeError("repo .cache/agents-kit/memory changed during isolated probe")
        print("PROBE OK: memory tools=%d allowlist exact, text search, hidden write rejected, temp root clean"
              % len(names))
        return 0
    except ProbeError as exc:
        print("PROBE FAIL: %s" % exc)
        return 1
    finally:
        if created_root:
            shutil.rmtree(root, ignore_errors=True)


def _probe_server(repo: str, server: str, probe_mode: bool, probe_root: Optional[str]) -> int:
    extra: List[str] = []
    if probe_mode and probe_root:
        extra = ["--probe-mode", "--probe-root", probe_root]
    cmd = _server_command(repo, server, extra)
    env = dict(os.environ)
    entry = _entry(repo, server)
    for key, value in (entry.get("env") or {}).items():
        env[str(key)] = str(value)
    try:
        proc = subprocess.Popen(
            cmd, cwd=repo, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as exc:
        print("PROBE SKIP: cannot launch %s: %s" % (server, exc))
        return 3
    try:
        _send(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                     "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "mcp-probe", "version": "1"}}})
        init = _read_response(proc, 1, time.time() + 60)
        if not init:
            print("PROBE FAIL: no initialize response")
            print((proc.stderr.read(2000) or b"").decode(errors="replace"))
            return 1
        _send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})
        if server == "local-playwright":
            _send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                         "params": {"name": "browser_navigate",
                                    "arguments": {"url": "about:blank"}}})
            resp = _read_response(proc, 2, time.time() + 120)
            if not resp:
                print("PROBE FAIL: no browser_navigate response")
                return 1
            result = json.dumps(resp.get("result", {}))
            if resp.get("error"):
                print("PROBE FAIL: " + json.dumps(resp["error"])[:400])
                return 1
            time.sleep(1)
            snapshot = "snapshot" in result.lower() or "page" in result.lower()
            if not snapshot:
                print("PROBE FAIL: response has no page snapshot: " + result[:300])
                return 1
            print("PROBE OK: captured snapshot (" + str(len(result)) + " bytes)")
            return 0
        _send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        resp = _read_response(proc, 2, time.time() + 60)
        if not resp:
            print("PROBE FAIL: no tools/list response")
            return 1
        if resp.get("error"):
            print("PROBE FAIL: " + json.dumps(resp["error"])[:400])
            return 1
        tools = resp.get("result", {}).get("tools", [])
        if not tools:
            print("PROBE FAIL: server returned no tools")
            return 1
        print("PROBE OK: %s tools=%d" % (server, len(tools)))
        return 0
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    repo = os.getcwd()
    memory_policy = None
    probe_mode = False
    probe_root = None
    positional: List[str] = []
    i = 0
    while i < len(args):
        item = args[i]
        if item == "--repo":
            if i + 1 >= len(args):
                print("usage: python3 -m agents_kit.mcp.probe --repo PATH [--memory-policy FILE] [--probe-mode --probe-root DIR] [server]", file=sys.stderr)
                return 2
            repo = os.path.abspath(args[i + 1])
            i += 2
        elif item == "--memory-policy":
            if i + 1 >= len(args):
                print("mcp-probe: --memory-policy requires a file", file=sys.stderr)
                return 2
            memory_policy = args[i + 1]
            i += 2
        elif item == "--server":
            if i + 1 >= len(args):
                print("mcp-probe: --server requires a name", file=sys.stderr)
                return 2
            positional.append(args[i + 1])
            i += 2
        elif item == "--probe-mode":
            probe_mode = True
            i += 1
        elif item == "--probe-root":
            if i + 1 >= len(args):
                print("usage: python3 -m agents_kit.mcp.probe --repo PATH [--memory-policy FILE] [--probe-mode --probe-root DIR] [server]", file=sys.stderr)
                return 2
            probe_root = args[i + 1]
            i += 2
        elif item in ("-h", "--help"):
            print("usage: python3 -m agents_kit.mcp.probe --repo PATH [--memory-policy FILE] [--probe-mode --probe-root DIR] [server]")
            return 0
        elif item.startswith("-"):
            print("mcp-probe: unknown option %s" % item, file=sys.stderr)
            return 2
        else:
            positional.append(item)
            i += 1
    if probe_root and not probe_mode:
        print("mcp-probe: --probe-root requires --probe-mode", file=sys.stderr)
        return 2
    if probe_mode and probe_root is None:
        print("mcp-probe: --probe-mode requires --probe-root <dir>", file=sys.stderr)
        return 2
    if not os.path.isdir(repo):
        print("mcp-probe: repo is not a directory: %s" % repo, file=sys.stderr)
        return 2
    server = positional[0] if positional else "local-playwright"
    memory_names = {"local-memory-basic-memory"}
    if memory_policy:
        try:
            desc = resolve_memory_descriptor(repo, policy_path=memory_policy)
            if desc.get("server_name"):
                memory_names.add(desc["server_name"])
            if desc.get("registry_alias"):
                memory_names.add(desc["registry_alias"])
        except (MemoryPolicyError, OSError):
            pass
    if server in memory_names or server.startswith("local-memory-"):
        return _probe_memory(repo, server, memory_policy, probe_root if probe_mode else None)
    return _probe_server(repo, server, probe_mode, probe_root)


if __name__ == "__main__":
    raise SystemExit(main())
