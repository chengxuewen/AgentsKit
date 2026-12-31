# -*- coding: utf-8 -*-
"""Offline MCP probe module tests (generic probe, memory validator, CLI errors)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agents_kit.mcp import probe as probe_mod  # noqa: E402

FAKE_SERVER = r'''#!/usr/bin/env python3
import json, sys
mode = sys.argv[1] if len(sys.argv) > 1 else "ok"
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    method = msg.get("method")
    mid = msg.get("id")
    if method == "initialize":
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "fake", "version": "1"}}}), flush=True)
    elif method == "tools/list":
        tools = [] if mode == "empty" else [{"name": "read_tool"}]
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"tools": tools}}), flush=True)
    elif method == "tools/call":
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"isError": False, "content": []}}), flush=True)
'''

FAKE_MEMORY_SERVER = r'''#!/usr/bin/env python3
import json, sys
from agents_kit.mcp.probe import EXPECTED_MEMORY_TOOLS
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    method = msg.get("method")
    mid = msg.get("id")
    if method == "initialize":
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "memory", "version": "1"}}}), flush=True)
    elif method == "tools/list":
        tools = [{"name": name, "annotations": {"readOnlyHint": True}} for name in sorted(EXPECTED_MEMORY_TOOLS)]
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"tools": tools}}), flush=True)
    elif method == "tools/call":
        params = msg.get("params") or {}
        if params.get("name") == "bm_write":
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"isError": True, "content": []}}), flush=True)
        else:
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"isError": False, "content": [{"type": "text", "text": "Probe sentinel alpha"}]}}), flush=True)
'''


class ProbeValidatorTest(unittest.TestCase):
    def test_memory_tool_validator_accepts_exact_allowlist_and_rejects_drift(self):
        good = [
            {"name": name, "annotations": {"readOnlyHint": True}}
            for name in sorted(probe_mod.EXPECTED_MEMORY_TOOLS)
        ]
        self.assertEqual(len(probe_mod.validate_memory_tools(good)), 11)
        for bad in (
            good + [{"name": "bm_unknown", "annotations": {"readOnlyHint": True}}],
            [dict(item, annotations={}) for item in good],
            [dict(good[0], name="bm_write")] + good[1:],
            [],
        ):
            with self.assertRaises(probe_mod.ProbeError):
                probe_mod.validate_memory_tools(bad)


class ProbeCliTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = self._tmp.name
        self.fake = os.path.join(self.repo, "fake_server.py")
        with open(self.fake, "w", encoding="utf-8") as handle:
            handle.write(FAKE_SERVER)
        self.memory_fake = os.path.join(self.repo, "fake_memory.py")
        with open(self.memory_fake, "w", encoding="utf-8") as handle:
            handle.write(FAKE_MEMORY_SERVER)

    def tearDown(self):
        self._tmp.cleanup()

    def write_mcp(self, command, args):
        path = os.path.join(self.repo, ".mcp.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "mcpServers": {
                        "fake-server": {"command": command, "args": args},
                        "local-memory-basic-memory": {
                            "command": sys.executable,
                            "args": [self.memory_fake],
                        },
                    }
                },
                handle,
            )

    def run_probe(self, *args):
        env = dict(os.environ)
        env["PYTHONPATH"] = ROOT + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        return subprocess.run(
            [sys.executable, "-m", "agents_kit.mcp.probe", "--repo", self.repo, *args],
            cwd=self.repo, env=env, capture_output=True, text=True, timeout=60,
        )

    def test_generic_probe_ok_failure_skip_and_usage_errors(self):
        self.write_mcp(sys.executable, [self.fake, "ok"])
        proc = self.run_probe("--server", "fake-server")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PROBE OK: fake-server", proc.stdout)
        self.write_mcp(sys.executable, [self.fake, "empty"])
        proc = self.run_probe("--server", "fake-server")
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("no tools", proc.stdout)
        self.write_mcp(os.path.join(self.repo, "missing-bin"), [])
        proc = self.run_probe("--server", "fake-server")
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        self.assertIn("PROBE SKIP", proc.stdout)
        proc = self.run_probe("--probe-root", "/tmp/x")
        self.assertEqual(proc.returncode, 2)
        proc = self.run_probe("--probe-mode")
        self.assertEqual(proc.returncode, 2)
        proc = self.run_probe("--bad")
        self.assertEqual(proc.returncode, 2)
        proc = self.run_probe("--help")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--memory-policy", proc.stdout)

    def test_memory_probe_allowlist_hidden_write_and_search(self):
        self.write_mcp(sys.executable, [self.fake, "ok"])
        proc = self.run_probe("--server", "local-memory-basic-memory")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PROBE OK: memory tools=11", proc.stdout)
        private = tempfile.mkdtemp(prefix="probe-root-", dir="/tmp")
        os.chmod(private, 0o700)
        try:
            proc = self.run_probe(
                "--server", "local-memory-basic-memory",
                "--probe-mode", "--probe-root", private,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            loose = tempfile.mkdtemp(prefix="probe-loose-", dir="/tmp")
            try:
                os.chmod(loose, 0o755)
                proc = self.run_probe(
                    "--server", "local-memory-basic-memory",
                    "--probe-mode", "--probe-root", loose,
                )
                self.assertEqual(proc.returncode, 2)
            finally:
                os.rmdir(loose)
        finally:
            shutil.rmtree(private, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
