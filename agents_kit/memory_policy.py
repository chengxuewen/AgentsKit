"""Generic memory environment policy schema and descriptor resolution.

The policy file is host-owned data (version pin, registry alias, env allowlist,
path defaults, probe/fastembed constraints); this module owns the closed schema
validation and read-only descriptor resolution against a project's
``.agents/targets.json``. It never writes, runs an engine, or touches the network.

CLI: ``python3 -m agents_kit.memory_policy --repo PATH --policy FILE [--json|--server]``
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, Optional

from .memory import (
    SUPPORTED_MEMORY_TOOLS,
    memory_descriptor,
    parse_memory_config,
)

POLICY_SCHEMA = 1
POLICY_BACKEND = "basic-memory"
REQUIRED_KEYS = (
    "schema",
    "backend",
    "version",
    "registry_alias",
    "server",
    "forced_env",
    "allow_env",
    "path_defaults",
)
OPTIONAL_KEYS = ("fastembed", "probe", "agent_root_env", "binary_candidates")
ALLOWED_KEYS = set(REQUIRED_KEYS) | set(OPTIONAL_KEYS)


class MemoryPolicyError(ValueError):
    """Raised when a memory env policy file or descriptor resolution is invalid."""


def _require_string(data: Dict[str, Any], key: str) -> None:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise MemoryPolicyError("memory env policy %s must be a non-empty string" % key)


def _validate_string_map(value: Any, key: str) -> None:
    if not isinstance(value, dict):
        raise MemoryPolicyError("memory env policy %s must be an object" % key)
    for name, item in value.items():
        if not isinstance(name, str) or not name:
            raise MemoryPolicyError("memory env policy %s has invalid key" % key)
        if not isinstance(item, str):
            raise MemoryPolicyError("memory env policy %s.%s must be a string" % (key, name))


def _validate_string_list(value: Any, key: str) -> None:
    if not isinstance(value, list) or not value:
        raise MemoryPolicyError("memory env policy %s must be a non-empty list" % key)
    seen = set()
    for item in value:
        if not isinstance(item, str) or not item:
            raise MemoryPolicyError("memory env policy %s must contain non-empty strings" % key)
        if item in seen:
            raise MemoryPolicyError("memory env policy %s has duplicate %s" % (key, item))
        seen.add(item)


def validate_memory_env_policy(data: Any) -> Dict[str, Any]:
    """Validate the closed memory env policy schema and return the data."""
    if not isinstance(data, dict):
        raise MemoryPolicyError("memory env policy must be a JSON object")
    unknown = sorted(set(data) - ALLOWED_KEYS)
    if unknown:
        raise MemoryPolicyError("memory env policy has unknown field(s): %s" % ", ".join(unknown))
    missing = [key for key in REQUIRED_KEYS if key not in data]
    if missing:
        raise MemoryPolicyError("memory env policy missing %s" % missing[0])
    if isinstance(data.get("schema"), bool) or data.get("schema") != POLICY_SCHEMA:
        raise MemoryPolicyError("memory env policy schema must be %d" % POLICY_SCHEMA)
    if data.get("backend") != POLICY_BACKEND:
        raise MemoryPolicyError("unsupported memory env policy backend: %r" % data.get("backend"))
    for key in ("version", "registry_alias", "server"):
        _require_string(data, key)
    _validate_string_map(data.get("forced_env"), "forced_env")
    _validate_string_list(data.get("allow_env"), "allow_env")
    defaults = data.get("path_defaults")
    if not isinstance(defaults, dict) or not defaults.get("workspace"):
        raise MemoryPolicyError("memory env policy path_defaults must declare workspace")
    _validate_string_map(defaults, "path_defaults")
    fastembed = data.get("fastembed")
    if fastembed is not None:
        if not isinstance(fastembed, dict):
            raise MemoryPolicyError("memory env policy fastembed must be an object")
        if not isinstance(fastembed.get("allow_operator_path", False), bool):
            raise MemoryPolicyError("memory env policy fastembed.allow_operator_path must be a boolean")
        roots = fastembed.get("allowed_roots", [])
        if not isinstance(roots, list) or not all(isinstance(item, str) and item for item in roots):
            raise MemoryPolicyError("memory env policy fastembed.allowed_roots must be a string list")
    probe = data.get("probe")
    if probe is not None:
        if not isinstance(probe, dict):
            raise MemoryPolicyError("memory env policy probe must be an object")
        for key in ("required_owner", "max_mode", "temp_base"):
            if key in probe and not isinstance(probe[key], str):
                raise MemoryPolicyError("memory env policy probe.%s must be a string" % key)
    if "agent_root_env" in data:
        root_env = data.get("agent_root_env")
        if not isinstance(root_env, str) or not root_env.strip():
            raise MemoryPolicyError("memory env policy agent_root_env must be a non-empty string")
    if "binary_candidates" in data:
        candidates = data.get("binary_candidates")
        if not isinstance(candidates, list) or not all(
            isinstance(item, str) and item for item in candidates
        ):
            raise MemoryPolicyError("memory env policy binary_candidates must be a string list")
    return data


def load_memory_env_policy(path: str) -> Dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise MemoryPolicyError("cannot load memory env policy %s: %s" % (path, exc))
    return validate_memory_env_policy(data)


def memory_spec_from_repo(repo_root: str):
    targets = os.path.join(repo_root, ".agents", "targets.json")
    raw: Any = {}
    present = False
    if os.path.isfile(targets):
        with open(targets, encoding="utf-8") as handle:
            data = json.load(handle)
        present = "memory" in data
        raw = data.get("memory")
    return parse_memory_config(raw, present=present)


def resolve_memory_descriptor(
    repo_root: str,
    policy_path: Optional[str] = None,
    policy: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Resolve the project memory descriptor and validate it against host policy."""
    repo_abs = os.path.abspath(repo_root)
    if policy is None:
        if not policy_path:
            raise MemoryPolicyError("memory policy path required")
        policy = load_memory_env_policy(policy_path)
    else:
        policy = validate_memory_env_policy(policy)
    spec = memory_spec_from_repo(repo_abs)
    base = memory_descriptor(spec)
    server = base.get("server_name", "")
    alias = base.get("registry_alias", "")
    problems = []
    if base.get("backend") == "basic-memory":
        if base.get("version") != policy["version"]:
            problems.append(
                "basic-memory version %s != pinned %s" % (base.get("version"), policy["version"])
            )
        if not base.get("supported"):
            problems.append(base.get("reason") or "unsupported memory backend")
        tools = list(base.get("read_only_tools") or [])
        expected = list(SUPPORTED_MEMORY_TOOLS.get(policy["version"], ()))
        if tools != expected:
            problems.append("read-only tool allowlist drift")
        if alias != policy["registry_alias"]:
            problems.append("registry alias mismatch")
    elif base.get("backend") in ("markdown", "none"):
        if base.get("mcp_enabled"):
            problems.append("non-MCP backend reports mcp_enabled")
    else:
        problems.append(base.get("reason") or "unsupported memory backend")
    result = dict(base)
    result.update(
        {
            "repo": repo_abs,
            "policy_path": os.path.abspath(policy_path) if policy_path else None,
            "policy": policy,
            "problems": problems,
            "fail_closed": bool(problems),
            "server_name": server,
            "registry_alias": alias,
        }
    )
    return result


def main(argv) -> int:
    args = list(argv[1:])
    repo = os.getcwd()
    policy_path = None
    as_json = False
    while args:
        item = args.pop(0)
        if item == "--json":
            as_json = True
        elif item == "--repo":
            if not args:
                print("memory_policy: --repo requires a path", file=sys.stderr)
                return 2
            repo = os.path.abspath(args.pop(0))
        elif item == "--policy":
            if not args:
                print("memory_policy: --policy requires a path", file=sys.stderr)
                return 2
            policy_path = args.pop(0)
        elif item == "--server":
            as_json = False
        elif item in ("--help", "-h"):
            print("usage: python3 -m agents_kit.memory_policy [--repo PATH] --policy FILE [--json|--server]")
            return 0
        else:
            print("memory_policy: unknown argument %s" % item, file=sys.stderr)
            return 2
    try:
        data = resolve_memory_descriptor(repo, policy_path=policy_path)
    except (MemoryPolicyError, ValueError, OSError) as exc:
        print("memory_descriptor: %s" % exc, file=sys.stderr)
        return 2
    if data["fail_closed"]:
        for problem in data["problems"]:
            print("memory_descriptor: fail-closed: %s" % problem, file=sys.stderr)
        return 1
    if as_json:
        print(json.dumps(data, sort_keys=True, indent=2))
        return 0
    print(data.get("server_name") or "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
