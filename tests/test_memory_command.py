# -*- coding: utf-8 -*-
"""Tests for optional memory MCP command/argv overrides (project-local launchers)."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agents_kit.config import ConfigError, load_targets_from_path  # noqa: E402
from tests._support import run_cli as _shared_run_cli  # noqa: E402


class MemoryCommandTest(unittest.TestCase):
    def run_cli(self, args):
        return _shared_run_cli(args)

    def read(self, path):
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def write(self, tmp, rel, content):
        path = os.path.join(tmp, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        return path

    def read_json(self, path):
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)

    def write_json(self, path, data):
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")

    def test_memory_command_config_defaults_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(
                tmp,
                ".agents/targets.json",
                json.dumps({"schema": 3, "hosts": [], "memory": "basic-memory"}),
            )
            spec = load_targets_from_path(path)[0].memory
            self.assertEqual(spec.command, [])
            self.assertFalse(spec.to_dict().get("command"))

            self.write_json(
                path,
                {
                    "schema": 3,
                    "hosts": [],
                    "memory": {
                        "backend": "basic-memory",
                        "command": ["bash", "scripts/agents/mcp-launch.sh", "local-memory-basic-memory"],
                    },
                },
            )
            spec = load_targets_from_path(path)[0].memory
            self.assertEqual(
                spec.command,
                ["bash", "scripts/agents/mcp-launch.sh", "local-memory-basic-memory"],
            )

            invalid = [
                {"backend": "basic-memory", "command": "bash mcp"},
                {"backend": "basic-memory", "command": []},
                {"backend": "basic-memory", "command": [1]},
                {"backend": "basic-memory", "command": ["bash", ""]},
                {"backend": "basic-memory", "command": ["bash", "bad\narg"]},
            ]
            for bad in invalid:
                with self.subTest(bad=bad):
                    self.write_json(path, {"schema": 3, "hosts": [], "memory": bad})
                    with self.assertRaises(ConfigError):
                        load_targets_from_path(path)

    def test_memory_command_override_renders_launcher_with_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init", "--memory", "basic-memory"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            targets = self.read_json(targets_path)
            command = [sys.executable, "scripts/agents/launch-memory.py", "local-memory-basic-memory"]
            targets["memory"] = {"backend": "basic-memory", "command": command}
            self.write_json(targets_path, targets)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            generated = self.read_json(os.path.join(tmp, ".mcp.json"))
            entry = generated["mcpServers"]["local-memory-basic-memory"]
            self.assertEqual(entry["command"], sys.executable)
            self.assertEqual(entry["args"], command[1:])
            self.assertEqual(entry["env"]["BASIC_MEMORY_READ_ONLY"], "true")
            self.assertEqual(entry["env"]["FASTMCP_CHECK_FOR_UPDATES"], "off")
            opencode = self.read_json(os.path.join(tmp, ".opencode", "opencode.json"))
            entry = opencode["mcp"]["servers"]["local-memory-basic-memory"]
            self.assertEqual(entry["command"], command)
            self.assertEqual(entry["environment"]["BASIC_MEMORY_READ_ONLY"], "true")
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(json.loads(proc.stdout)["ok"])

            proc = self.run_cli(["--repo", tmp, "status", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            status_memory = json.loads(proc.stdout)["memory"]
            self.assertTrue(status_memory["available"])
            self.assertEqual(status_memory["command"], " ".join(command))
            self.assertEqual(status_memory["install_hint"], "")
            proc = self.run_cli(["--repo", tmp, "doctor", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            checks = {c["name"]: c for c in json.loads(proc.stdout)["checks"]}
            self.assertTrue(checks["memory"]["ok"])
            self.assertIn("available=yes", checks["memory"]["detail"])


if __name__ == "__main__":
    unittest.main()
