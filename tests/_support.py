# -*- coding: utf-8 -*-
"""Shared test environment scrubbing and CLI execution helpers."""

from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCRUB_KEYS = (
    "AGENTS_KIT_DEV",
    "AGENTS_KIT_BIN",
    "AGENTS_KIT_FORBID_DEV",
    "AGENTS_KIT_LANG",
    "AGENTS_KIT_ASSETS",
    "AGENTS_KIT_CACHE",
    "AGENTS_KIT_MCP_CATALOG",
    "AGENTS_KIT_PYTHON",
    "AGENTS_KIT_MEMORY_CACHE",
    "AGENTS_KIT_MCP_E2E",
    "AGENTS_KIT_MCP_HOST_E2E",
    "AGENTS_KIT_MCP_HOST_CONFIG",
    "AGENTS_KIT_MCP_OFFLINE",
    "OPENCODE_DB",
    "SERENA_HOME",
    "APPDATA",
    "LOCALAPPDATA",
)
SCRUB_PREFIXES = (
    "AGENTS_KIT_MCP_REPORT_",
    "AGENTS_KIT_MCP_HOST_E2E_",
    "XDG_",
    "CODEGRAPH_",
    "GIT_",
)


def scrub_env(env):
    for key in list(env.keys()):
        if key in SCRUB_KEYS or any(key.startswith(prefix) for prefix in SCRUB_PREFIXES):
            env.pop(key, None)
    return env


def cli_env(env_extra=None, root=None):
    env = dict(os.environ)
    scrub_env(env)
    base = root or ROOT
    env["PYTHONPATH"] = base + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    if env_extra:
        env.update(env_extra)
    return env


def run_cli(args, env_extra=None, cwd=None, root=None):
    return subprocess.run(
        [sys.executable, "-m", "agents_kit"] + list(args),
        cwd=cwd or ROOT,
        env=cli_env(env_extra=env_extra, root=root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
