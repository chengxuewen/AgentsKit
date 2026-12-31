"""Policy-enforcing wrapper for external memory backend tasks.

Subcommands: ``mcp`` | ``index`` | ``reindex-search`` | ``version``.
Only ``mcp``/``reindex-search`` accept the explicit long flags
``--probe-mode --probe-root <dir>``. The wrapper loads the host-owned memory
env policy, validates the probe root, constructs the exact allowlisted/forced
environment, and never reads ambient probe/path overrides.

CLI: ``python3 -m agents_kit.memory_task --repo PATH --policy FILE <subcommand>
[--probe-mode --probe-root DIR]``
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Tuple

from .memory_policy import load_memory_env_policy

ALLOWED_SUBCOMMANDS = ("mcp", "index", "reindex-search", "version")
PROBE_DEFAULTS = {
    "required_owner": "current",
    "max_mode": "0700",
    "temp_base": "system-temp",
}


class TaskError(RuntimeError):
    pass


def load_policy(path: str) -> Dict[str, Any]:
    return load_memory_env_policy(path)


def _inside(path: str, base: str) -> bool:
    return path != base and path.startswith(base + os.sep)


def _check_no_symlink_components(root: str, rel_parts: List[str]) -> bool:
    current = root
    for part in rel_parts:
        current = os.path.join(current, part)
        if os.path.islink(current):
            return False
    return True


def validate_probe_root(probe_root: str, policy: Optional[Dict[str, Any]] = None) -> str:
    if not isinstance(probe_root, str) or not probe_root:
        raise TaskError("probe root must be a non-empty path")
    if not os.path.isabs(probe_root):
        raise TaskError("probe root must be absolute")
    if "\x00" in probe_root or any(ord(ch) < 32 for ch in probe_root):
        raise TaskError("probe root contains control characters")
    if os.path.islink(probe_root):
        raise TaskError("probe root must not be a symlink")
    if not os.path.isdir(probe_root):
        raise TaskError("probe root must be an existing directory")
    probe_cfg = dict(PROBE_DEFAULTS)
    if policy:
        probe_cfg.update(policy.get("probe") or {})
    real = os.path.realpath(probe_root)
    temp_base = probe_cfg.get("temp_base", "system-temp")
    if temp_base == "system-temp":
        base = os.path.realpath(tempfile.gettempdir())
        if base == real or base.startswith(real + os.sep):
            # Probe env sets TMPDIR under the probe root; validate against the host temp base.
            for candidate in ("/tmp", "/var/tmp"):
                if os.path.isdir(candidate):
                    base = os.path.realpath(candidate)
                    break
    else:
        base = os.path.realpath(str(temp_base))
    if not _inside(real, base):
        raise TaskError("probe root must stay under the system temp directory")
    rel = os.path.relpath(real, base)
    if rel == ".." or rel.startswith(".." + os.sep) or os.path.isabs(rel):
        raise TaskError("probe root escapes the system temp directory")
    if not _check_no_symlink_components(base, rel.split(os.sep)):
        raise TaskError("probe root contains a symlink component")
    st = os.lstat(probe_root)
    if not stat.S_ISDIR(st.st_mode):
        raise TaskError("probe root must be a directory")
    if probe_cfg.get("required_owner", "current") == "current" and hasattr(os, "getuid"):
        if st.st_uid != os.getuid():
            raise TaskError("probe root must be owned by the current user")
    max_mode = probe_cfg.get("max_mode", "0700")
    try:
        allowed_mode = int(str(max_mode), 8)
    except ValueError:
        raise TaskError("probe policy max_mode must be an octal string")
    forbidden = 0o777 & ~allowed_mode
    if st.st_mode & forbidden:
        raise TaskError("probe root mode must not allow group/other access (use 0700)")
    return real


def validate_fastembed_path(value: str, policy: Dict[str, Any]) -> str:
    if not value:
        return ""
    fast = policy.get("fastembed") or {}
    if not fast.get("allow_operator_path"):
        return ""
    if not os.path.isabs(value) or "\x00" in value or any(ord(ch) < 32 for ch in value):
        raise TaskError("FASTEMBED_CACHE_PATH must be an absolute path without control characters")
    if os.path.islink(value) or not os.path.isdir(value):
        raise TaskError("FASTEMBED_CACHE_PATH must be an existing real directory")
    st = os.lstat(value)
    if not stat.S_ISDIR(st.st_mode):
        raise TaskError("FASTEMBED_CACHE_PATH must be a directory")
    current_uid = os.getuid() if hasattr(os, "getuid") else st.st_uid
    owned_current = st.st_uid == current_uid
    owned_root = st.st_uid == 0
    if not owned_current:
        if not owned_root or (st.st_mode & 0o022):
            raise TaskError("FASTEMBED_CACHE_PATH must be owned by current user or read-only root")
    return os.path.realpath(value)


def build_env(
    probe_root: Optional[str] = None,
    base_env: Optional[Dict[str, str]] = None,
    repo_root: Optional[str] = None,
    policy: Optional[Dict[str, Any]] = None,
) -> Dict[str, str]:
    if policy is None:
        raise TaskError("memory env policy is required")
    repo_abs = os.path.abspath(repo_root or os.getcwd())
    base_env = os.environ if base_env is None else base_env
    env: Dict[str, str] = {}
    for key in policy["allow_env"]:
        value = base_env.get(key)
        if value is not None:
            env[key] = value
    # Drop ambient path/probe overrides before policy defaults/forced flags.
    for key in (
        "BASIC_MEMORY_CONFIG_DIR",
        "BASIC_MEMORY_HOME",
        "BASIC_MEMORY_DEFAULT_PROJECT",
        "BASIC_MEMORY_MCP_PROJECT",
        "FASTEMBED_CACHE_PATH",
    ):
        env.pop(key, None)
    fast_path = base_env.get("FASTEMBED_CACHE_PATH")
    if fast_path:
        try:
            validated = validate_fastembed_path(fast_path, policy)
        except TaskError as exc:
            print("memory_task: warning: ignoring %s (%s)" % (fast_path, exc), file=sys.stderr)
        else:
            if validated:
                env["FASTEMBED_CACHE_PATH"] = validated
    defaults = policy.get("path_defaults") or {}
    project_defaults = {
        key: defaults.get(key, "main")
        for key in ("BASIC_MEMORY_DEFAULT_PROJECT", "BASIC_MEMORY_MCP_PROJECT")
    }
    if probe_root is not None:
        real = validate_probe_root(probe_root, policy)
        paths = {
            "BASIC_MEMORY_CONFIG_DIR": os.path.join(real, "state"),
            "BASIC_MEMORY_HOME": os.path.join(real, "notes"),
            "BASIC_MEMORY_DEFAULT_PROJECT": project_defaults["BASIC_MEMORY_DEFAULT_PROJECT"],
            "BASIC_MEMORY_MCP_PROJECT": project_defaults["BASIC_MEMORY_MCP_PROJECT"],
            "FASTEMBED_CACHE_PATH": os.path.join(real, "fastembed_cache"),
            "HOME": os.path.join(real, "home"),
            "TMPDIR": os.path.join(real, "tmp"),
        }
        for key in ("state", "notes", "home", "tmp", "fastembed_cache"):
            os.makedirs(os.path.join(real, key), mode=0o700, exist_ok=True)
        env.update(paths)
    else:
        for key, rel in defaults.items():
            if key == "workspace":
                continue
            if key in ("BASIC_MEMORY_DEFAULT_PROJECT", "BASIC_MEMORY_MCP_PROJECT"):
                env[key] = rel
            else:
                env[key] = os.path.join(repo_abs, *rel.split("/"))
    root_env = policy.get("agent_root_env")
    if root_env:
        env[str(root_env)] = repo_abs
    env.update({str(k): str(v) for k, v in policy["forced_env"].items()})
    return env


def _basic_memory_bin(repo_root: str, policy: Dict[str, Any]) -> str:
    candidates = policy.get("binary_candidates") or [
        ".agents/.pixi/envs/default/bin/basic-memory",
        ".pixi/envs/default/bin/basic-memory",
    ]
    for rel in candidates:
        cand = rel if os.path.isabs(rel) else os.path.join(repo_root, *rel.split("/"))
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    found = shutil.which("basic-memory")
    if found:
        return found
    raise TaskError("basic-memory not found (run the project's MCP setup)")


def parse_args(argv: List[str]) -> Tuple[str, bool, Optional[str]]:
    if not argv:
        raise TaskError("missing subcommand (mcp|index|reindex-search|version)")
    command = argv[0]
    if command not in ALLOWED_SUBCOMMANDS:
        raise TaskError("unknown subcommand %s" % command)
    rest = list(argv[1:])
    probe_mode = False
    probe_root = None
    i = 0
    while i < len(rest):
        item = rest[i]
        if item == "--probe-mode":
            if command not in ("mcp", "reindex-search"):
                raise TaskError("--probe-mode is only allowed for mcp/reindex-search")
            probe_mode = True
            i += 1
        elif item == "--probe-root":
            if i + 1 >= len(rest):
                raise TaskError("--probe-root requires a directory")
            probe_root = rest[i + 1]
            i += 2
        else:
            raise TaskError("unknown argument %s" % item)
    if probe_mode and not probe_root:
        raise TaskError("--probe-mode requires --probe-root <dir>")
    if probe_root and not probe_mode:
        raise TaskError("--probe-root requires --probe-mode")
    return command, probe_mode, probe_root


def main(argv: List[str]) -> int:
    args = list(argv[1:])
    repo = os.getcwd()
    policy_path = None
    rest: List[str] = []
    while args:
        item = args.pop(0)
        if item == "--repo":
            if not args:
                print("memory_task: --repo requires a path", file=sys.stderr)
                return 2
            repo = args.pop(0)
        elif item == "--policy":
            if not args:
                print("memory_task: --policy requires a path", file=sys.stderr)
                return 2
            policy_path = args.pop(0)
        else:
            rest.append(item)
    try:
        if not policy_path:
            raise TaskError("--policy is required")
        repo_abs = os.path.abspath(repo)
        if not os.path.isdir(repo_abs):
            raise TaskError("repo root is not a directory: %s" % repo_abs)
        policy = load_policy(policy_path)
        command, _probe_mode, probe_root = parse_args(rest)
        env = build_env(probe_root=probe_root, repo_root=repo_abs, policy=policy)
        binary = _basic_memory_bin(repo_abs, policy)
        os.chdir(repo_abs)
    except (TaskError, OSError, ValueError) as exc:
        print("memory_task: %s" % exc, file=sys.stderr)
        return 2
    if command == "version":
        proc = subprocess.run(
            [binary, "--version"], cwd=repo_abs, env=env,
            capture_output=True, text=True, timeout=60,
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        sys.stdout.write(out)
        if proc.returncode != 0:
            return proc.returncode
        if policy["version"] not in out:
            print(
                "memory_task: basic-memory version mismatch (expected %s)" % policy["version"],
                file=sys.stderr,
            )
            return 1
        return 0
    project = (policy.get("path_defaults") or {}).get("BASIC_MEMORY_DEFAULT_PROJECT", "main")
    if command == "mcp":
        cmd = [binary, "mcp"]
    elif command == "index":
        cmd = [binary, "project", "index", project]
    else:
        cmd = [binary, "reindex", "--search", "--project", project]
    try:
        return subprocess.run(cmd, cwd=repo_abs, env=env).returncode
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
