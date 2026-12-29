# -*- coding: utf-8 -*-
"""Tests for optional rule reference/path lint and MCP/mount lock."""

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


class RuleLintTest(unittest.TestCase):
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

    def set_rule_lint(self, tmp, config):
        path = os.path.join(tmp, ".agents", "targets.json")
        data = self.read_json(path)
        if config is None:
            data.pop("rule_lint", None)
        else:
            data["rule_lint"] = config
        self.write_json(path, data)

    def init_repo(self, tmp):
        proc = self.run_cli(["--repo", tmp, "init"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.write(
            tmp,
            "pixi.toml",
            "[environments]\nserena = { features = [\"serena\"] }\n"
            "[tasks]\nmcp-serena = \"serena start-mcp-server\"\n",
        )
        self.write_memory_ids(tmp)
        proc = self.run_cli(["--repo", tmp, "sync"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def write_memory_ids(self, tmp):
        self.write(tmp, ".agents/memorys/status.md", "# Status\n")
        self.write(tmp, ".agents/memorys/conventions.md", "# Conventions\n\n## C1: Check\n")
        self.write(tmp, ".agents/memorys/decisions.md", "# Decisions\n\n## D1: First\n")
        self.write(tmp, ".agents/memorys/pitfalls.md", "# Pitfalls\n\n## PIT-1: Trap\n")
        self.write(tmp, ".agents/memorys/backlog.md", "# Backlog\n")

    def check_findings(self, tmp):
        proc = self.run_cli(["--repo", tmp, "check", "--json"])
        return proc.returncode, json.loads(proc.stdout)["findings"]

    def test_rule_lint_config_defaults_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, ".agents/targets.json", json.dumps({"schema": 3, "hosts": []}))
            cfg, _resolved, _legacy = load_targets_from_path(path)
            spec = cfg.rule_lint
            self.assertEqual(spec.profile, "off")
            self.assertEqual(spec.allow_ids, [])
            self.assertEqual(spec.allow_paths, [])
            self.assertIsNone(spec.mcp_router_rule)

            self.write_json(
                path,
                {
                    "schema": 3,
                    "hosts": [],
                    "rule_lint": {
                        "profile": "strict",
                        "allow_ids": ["PIT-99"],
                        "allow_paths": ["scripts/missing.sh"],
                        "mcp_router_rule": "rules/common/tool-routing.md",
                    },
                },
            )
            spec = load_targets_from_path(path)[0].rule_lint
            self.assertEqual(spec.profile, "strict")
            self.assertEqual(spec.allow_ids, ["PIT-99"])
            self.assertEqual(spec.allow_paths, ["scripts/missing.sh"])
            self.assertEqual(spec.mcp_router_rule, "rules/common/tool-routing.md")

            invalid = [
                [],
                "strict",
                {"profile": "unknown"},
                {"profile": "strict", "extra": True},
                {"profile": "strict", "allow_ids": "PIT-1"},
                {"profile": "strict", "allow_paths": [1]},
                {"profile": "strict", "mcp_router_rule": "../rule.md"},
                {"profile": "strict", "mcp_router_rule": "/abs/rule.md"},
                {"profile": "strict", "mcp_router_rule": 1},
            ]
            for bad in invalid:
                with self.subTest(bad=bad):
                    self.write_json(path, {"schema": 3, "hosts": [], "rule_lint": bad})
                    with self.assertRaises(ConfigError):
                        load_targets_from_path(path)

    def test_default_off_and_strict_citations_and_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.write_memory_ids(tmp)
            self.write(tmp, "scripts/ok.sh", "#!/bin/sh\n")
            self.write(
                tmp,
                ".agents/rules/common/sample.md",
                "# Sample\n\nSee C1, D1, PIT-1 and `scripts/ok.sh`.\n"
                "Missing: C999 D999 PIT-99 `scripts/missing.sh`.\n"
                "```markdown\nSee C888 D888 PIT-88 `scripts/ignored.sh`.\n```\n",
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)
            codes = [f["code"] for f in findings]
            self.assertNotIn("RULE_REFERENCE_MISSING", codes)
            self.assertNotIn("RULE_PATH_MISSING", codes)

            self.set_rule_lint(tmp, {"profile": "strict"})
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            codes = [f["code"] for f in findings]
            self.assertIn("RULE_REFERENCE_MISSING", codes)
            self.assertIn("RULE_PATH_MISSING", codes)
            messages = [f["message"] for f in findings]
            self.assertFalse(any("C888" in m or "ignored.sh" in m for m in messages))

            self.set_rule_lint(
                tmp,
                {
                    "profile": "strict",
                    "allow_ids": ["C999", "D999", "PIT-99"],
                    "allow_paths": ["scripts/missing.sh"],
                },
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)
            codes = [f["code"] for f in findings]
            self.assertNotIn("RULE_REFERENCE_MISSING", codes)
            self.assertNotIn("RULE_PATH_MISSING", codes)

    def test_mcp_router_lock_and_mounted_instructions(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            mcp_path = os.path.join(tmp, ".agents", "mcp.json")
            mcp = self.read_json(mcp_path)
            for name in mcp["servers"]:
                mcp["servers"][name]["enabled"] = False
            mcp["servers"]["local-demo"] = {
                "enabled": True,
                "type": "stdio",
                "command": "python3",
                "args": ["-c", "print(1)"],
            }
            self.write_json(mcp_path, mcp)
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            opencode_path = os.path.join(tmp, ".opencode", "opencode.json")
            opencode = self.read_json(opencode_path)
            opencode["instructions"] = [".agents/rules/common/tool-routing.md"]
            self.write_json(opencode_path, opencode)
            router = ".agents/rules/common/tool-routing.md"
            self.write(tmp, router, "# Routing\n\nUse `local-demo` for demos.\n")
            self.set_rule_lint(
                tmp,
                {
                    "profile": "strict",
                    "mcp_router_rule": "rules/common/tool-routing.md",
                },
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)
            codes = [f["code"] for f in findings]
            for code in ("RULE_MCP_SERVER_UNROUTED", "RULE_MCP_SERVER_UNKNOWN", "RULE_MCP_ROUTER_NOT_MOUNTED"):
                self.assertNotIn(code, codes)

            self.write(tmp, router, "# Routing\n\nNo server named here.\n")
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            self.assertIn("RULE_MCP_SERVER_UNROUTED", [f["code"] for f in findings])

            self.write(tmp, router, "# Routing\n\nUse `local-demo` and `local-ghost`.\n")
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            self.assertIn("RULE_MCP_SERVER_UNKNOWN", [f["code"] for f in findings])

            self.write(tmp, router, "# Routing\n\nUse `local-demo`.\n")
            opencode["instructions"] = [".agents/rules/missing.md"]
            self.write_json(opencode_path, opencode)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            codes = [f["code"] for f in findings]
            self.assertIn("RULE_INSTRUCTION_MISSING", codes)
            self.assertIn("RULE_MCP_ROUTER_NOT_MOUNTED", codes)

            os.unlink(os.path.join(tmp, *router.split("/")))
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            self.assertIn("RULE_MCP_ROUTER_MISSING", [f["code"] for f in findings])


if __name__ == "__main__":
    unittest.main()
