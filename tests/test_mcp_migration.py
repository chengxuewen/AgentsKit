# -*- coding: utf-8 -*-
"""Tests for ADR-0007 OpenCode V1/V2/JSONC and ADR-0008 safe MCP migration."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


class CliMixin:
    def run_cli(self, args, env_extra=None):
        import subprocess

        env = dict(os.environ)
        env["PYTHONPATH"] = ROOT + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        for key in ("AGENTS_KIT_DEV", "AGENTS_KIT_BIN", "AGENTS_KIT_FORBID_DEV"):
            env.pop(key, None)
        if env_extra:
            env.update(env_extra)
        return subprocess.run(
            [sys.executable, "-m", "agents_kit"] + list(args),
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

    def read_json(self, path):
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)

    def write_json(self, path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")

    def read_text(self, path):
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def init_repo(self, tmp):
        proc = self.run_cli(["--repo", tmp, "init"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class McpFormatTest(CliMixin, unittest.TestCase):
    def opencode_path(self, tmp):
        return os.path.join(tmp, ".opencode", "opencode.json")

    def test_fresh_sync_defaults_to_v2_and_policy_switches_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = self.read_json(self.opencode_path(tmp))
            self.assertEqual(set(data["mcp"]["servers"].keys()), {"local-codegraph", "local-serena"})
            self.assertEqual(data["mcp"]["servers"]["local-codegraph"]["type"], "local")
            self.assertNotIn("enabled", data["mcp"]["servers"]["local-codegraph"])
            self.assertNotIn("local-codegraph", data["mcp"])

            # Explicit v1 policy converts/renders V1 shape deterministically.
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            targets = self.read_json(targets_path)
            for host in targets["hosts"]:
                if host["label"] == "opencode":
                    host["mcp_format"] = "v1"
            self.write_json(targets_path, targets)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            v1 = self.read_json(self.opencode_path(tmp))
            self.assertEqual(set(v1["mcp"].keys()), {"local-codegraph", "local-serena"})
            self.assertTrue(v1["mcp"]["local-codegraph"]["enabled"])
            before = self.read_text(self.opencode_path(tmp))
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(before, self.read_text(self.opencode_path(tmp)))
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

            # Invalid host policy fails closed.
            for host in targets["hosts"]:
                if host["label"] == "opencode":
                    host["mcp_format"] = "v3"
            self.write_json(targets_path, targets)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("mcp_format", proc.stdout + proc.stderr)

    def test_existing_v1_is_preserved_and_explicit_v2_converts(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            os.makedirs(os.path.dirname(self.opencode_path(tmp)), exist_ok=True)
            self.write_json(
                self.opencode_path(tmp),
                {
                    "model": "provider/model",
                    "mcp": {
                        "local-codegraph": {"type": "stdio", "enabled": True, "command": ["old"]},
                    },
                },
            )
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            v1 = self.read_json(self.opencode_path(tmp))
            self.assertEqual(v1["model"], "provider/model")
            self.assertEqual(set(v1["mcp"].keys()), {"local-codegraph", "local-serena"})
            self.assertEqual(v1["mcp"]["local-codegraph"]["type"], "stdio")

            targets_path = os.path.join(tmp, ".agents", "targets.json")
            targets = self.read_json(targets_path)
            for host in targets["hosts"]:
                if host["label"] == "opencode":
                    host["mcp_format"] = "v2"
            self.write_json(targets_path, targets)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            v2 = self.read_json(self.opencode_path(tmp))
            self.assertEqual(v2["model"], "provider/model")
            self.assertEqual(set(v2["mcp"]["servers"].keys()), {"local-codegraph", "local-serena"})
            self.assertEqual(v2["mcp"]["servers"]["local-codegraph"]["type"], "stdio")
            self.assertNotIn("local-codegraph", v2["mcp"])
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_jsonc_comments_fail_closed_for_write_and_pure_json_jsonc_works(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            targets = self.read_json(targets_path)
            for host in targets["hosts"]:
                if host["label"] == "opencode":
                    host["file"] = ".opencode/opencode.jsonc"
            self.write_json(targets_path, targets)
            jsonc_path = os.path.join(tmp, ".opencode", "opencode.jsonc")
            os.makedirs(os.path.dirname(jsonc_path), exist_ok=True)
            commented = (
                "{\n"
                "  // comment must not be destroyed\n"
                '  "mcp": {\n'
                '    "servers": {\n'
                '      "local-codegraph": {"type": "local", "command": ["old"]},\n'
                "    },\n"
                "  },\n"
                "}\n"
            )
            with open(jsonc_path, "w", encoding="utf-8") as handle:
                handle.write(commented)
            for args in (["--repo", tmp, "sync"], ["--repo", tmp, "sync", "--dry-run"]):
                proc = self.run_cli(args)
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertIn("JSONC", proc.stderr)
                self.assertEqual(self.read_text(jsonc_path), commented)

            # Pure JSON content in a .jsonc target is safe to rewrite as pure JSON.
            with open(jsonc_path, "w", encoding="utf-8") as handle:
                handle.write('{"mcp": {"servers": {"local-codegraph": {"type": "local", "command": ["old"]}}}}\n')
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = self.read_json(jsonc_path)
            self.assertEqual(set(data["mcp"]["servers"].keys()), {"local-codegraph", "local-serena"})
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class SafeMcpMigrationTest(CliMixin, unittest.TestCase):
    def opencode_path(self, tmp):
        return os.path.join(tmp, ".opencode", "opencode.json")

    def test_sync_fails_closed_on_unmanaged_entries_and_force_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            mcp_json_path = os.path.join(tmp, ".mcp.json")
            self.write_json(
                mcp_json_path,
                {
                    "mcpServers": {
                        "qt-docs": {"type": "stdio", "command": "qt-docs", "args": ["--mcp"]},
                    }
                },
            )
            opencode_path = self.opencode_path(tmp)
            self.write_json(
                opencode_path,
                {
                    "model": "keep/me",
                    "mcp": {
                        "legacy-extra": {"type": "local", "enabled": True, "command": ["notes"]},
                    },
                },
            )
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            text = proc.stdout + proc.stderr
            self.assertIn("qt-docs", text)
            self.assertIn("legacy-extra", text)
            self.assertIn("--force", text)
            self.assertIn("qt-docs", self.read_json(mcp_json_path)["mcpServers"])
            self.assertIn("legacy-extra", self.read_json(opencode_path)["mcp"])

            proc = self.run_cli(["--repo", tmp, "sync", "--dry-run"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)

            proc = self.run_cli(["--repo", tmp, "sync", "--force"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(
                set(self.read_json(mcp_json_path)["mcpServers"].keys()),
                {"local-codegraph", "local-serena"},
            )
            opencode = self.read_json(opencode_path)
            self.assertEqual(opencode["model"], "keep/me")
            self.assertEqual(set(opencode["mcp"].keys()), {"local-codegraph", "local-serena"})
            self.assertNotIn("legacy-extra", opencode["mcp"])

    def test_adopt_imports_from_mcp_and_opencode_and_sync_then_succeeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.write_json(
                os.path.join(tmp, ".mcp.json"),
                {
                    "mcpServers": {
                        "qt-docs": {
                            "type": "stdio",
                            "command": "qt-docs",
                            "args": ["--mcp"],
                            "env": {"QT_PATH": "/opt/qt"},
                        },
                        "remote-docs": {"type": "remote", "url": "https://example.test/mcp"},
                    }
                },
            )
            self.write_json(
                self.opencode_path(tmp),
                {
                    "model": "keep/me",
                    "mcp": {
                        "servers": {
                            "open-custom": {
                                "type": "local",
                                "command": ["open-custom", "--stdio"],
                                "environment": {"OPEN_MODE": "1"},
                            },
                            "open-disabled": {
                                "type": "local",
                                "disabled": True,
                                "command": ["disabled"],
                            },
                        }
                    },
                },
            )
            self.write_json(
                os.path.join(tmp, ".agents", "mcp.local.json"),
                {"schema": 2, "servers": {"secret-local": {"enabled": True, "command": "secret"}}},
            )
            mcp_source_path = os.path.join(tmp, ".agents", "mcp.json")
            before = self.read_text(mcp_source_path)

            proc = self.run_cli(["--repo", tmp, "adopt", "--from-mcp", "--from-opencode", "--check"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("qt-docs", proc.stdout)
            self.assertIn("open-custom", proc.stdout)
            self.assertEqual(self.read_text(mcp_source_path), before)

            proc = self.run_cli(["--repo", tmp, "adopt", "--from-mcp", "--from-opencode", "--write"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("migrated: .agents/mcp.json", proc.stdout)
            config = self.read_json(mcp_source_path)
            self.assertEqual(config["schema"], 2)
            servers = config["servers"]
            self.assertEqual(servers["qt-docs"]["command"], "qt-docs")
            self.assertEqual(servers["qt-docs"]["args"], ["--mcp"])
            self.assertEqual(servers["qt-docs"]["env"], {"QT_PATH": "/opt/qt"})
            self.assertEqual(servers["remote-docs"], {"enabled": True, "type": "remote", "url": "https://example.test/mcp"})
            self.assertEqual(servers["open-custom"]["command"], "open-custom")
            self.assertEqual(servers["open-custom"]["args"], ["--stdio"])
            self.assertEqual(servers["open-custom"]["env"], {"OPEN_MODE": "1"})
            self.assertFalse(servers["open-disabled"]["enabled"])
            self.assertNotIn("secret-local", servers)
            self.assertNotIn("mcp.local.json", self.read_text(mcp_source_path))

            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            generated = self.read_json(os.path.join(tmp, ".mcp.json"))
            self.assertIn("qt-docs", generated["mcpServers"])
            self.assertIn("remote-docs", generated["mcpServers"])
            self.assertIn("open-custom", generated["mcpServers"])
            self.assertNotIn("open-disabled", generated["mcpServers"])
            opencode = self.read_json(self.opencode_path(tmp))
            self.assertEqual(opencode["model"], "keep/me")
            self.assertEqual(
                set(opencode["mcp"]["servers"].keys()),
                {"local-codegraph", "local-serena", "qt-docs", "remote-docs", "open-custom"},
            )
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_adopt_import_from_v1_opencode_and_existing_managed_entries_win(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.write_json(
                self.opencode_path(tmp),
                {
                    "mcp": {
                        "v1-custom": {"type": "stdio", "enabled": True, "command": ["v1-custom", "--x"]},
                        "local-codegraph": {"type": "stdio", "enabled": True, "command": ["ignored"]},
                    }
                },
            )
            mcp_source_path = os.path.join(tmp, ".agents", "mcp.json")
            source = self.read_json(mcp_source_path)
            source["servers"]["already-managed"] = {"enabled": True, "type": "stdio", "command": "keep-me"}
            self.write_json(mcp_source_path, source)
            self.write_json(
                os.path.join(tmp, ".mcp.json"),
                {"mcpServers": {"already-managed": {"type": "stdio", "command": "different"}}},
            )
            proc = self.run_cli(["--repo", tmp, "adopt", "--from-opencode", "--from-mcp", "--write"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            config = self.read_json(mcp_source_path)
            self.assertEqual(config["servers"]["v1-custom"]["command"], "v1-custom")
            self.assertEqual(config["servers"]["v1-custom"]["args"], ["--x"])
            self.assertEqual(config["servers"]["already-managed"]["command"], "keep-me")
            self.assertNotIn("local-codegraph", [k for k in config["servers"] if k != "local-codegraph"])
            self.assertIn("local-codegraph", proc.stdout)
            self.assertIn("already-managed", proc.stdout)

    def test_imported_non_dict_env_fails_closed(self):
        from agents_kit.config import ConfigError
        from agents_kit.mcp import normalize_imported_server

        with self.assertRaises(ConfigError):
            normalize_imported_server("bad-env", {"command": "echo", "env": ["not", "a", "dict"]})

    def test_adopt_import_missing_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            proc = self.run_cli(["--repo", tmp, "adopt", "--from-mcp", "--check"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn(".mcp.json", proc.stderr)
            proc = self.run_cli(["--repo", tmp, "adopt", "--from-opencode", "--check"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("opencode.json", proc.stderr)


if __name__ == "__main__":
    unittest.main()
