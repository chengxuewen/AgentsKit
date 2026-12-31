# -*- coding: utf-8 -*-
"""Tests for optional inventory and quota lint checks."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agents_kit.config import ConfigError, load_targets_from_path  # noqa: E402
from tests._support import run_cli as _shared_run_cli  # noqa: E402


class InventoryQuotaTest(unittest.TestCase):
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

    def git(self, tmp, *args):
        return subprocess.run(["git", "-C", tmp, *args], capture_output=True, text=True)

    def set_config(self, tmp, key, value):
        path = os.path.join(tmp, ".agents", "targets.json")
        data = self.read_json(path)
        if value is None:
            data.pop(key, None)
        else:
            data[key] = value
        self.write_json(path, data)

    def init_repo(self, tmp):
        proc = self.run_cli(["--repo", tmp, "init", "--mcp", "none"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        proc = self.run_cli(["--repo", tmp, "sync"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.write(tmp, ".agents/example_rules/common/a.md", "# A\n")
        self.write(tmp, ".agents/example_rules/common/b.md", "# B\n")
        self.write(tmp, ".agents/example_rules/on-demand/d.md", "# D\n")
        self.write(tmp, ".agents/example_rules/lang/x.md", "# X\n")
        self.write(
            tmp,
            ".agents/example_rules/README.md",
            "```text\n.agents/example_rules/\n"
            "├── common/\n│   ├── a.md\n│   └── b.md\n"
            "├── on-demand/\n│   └── d.md\n"
            "└── lang/\n```\n\nMentions on-demand/d.md and lang/.\n",
        )
        self.write(
            tmp,
            "AGENTS.md",
            "# Hub\n\n## STRUCTURE\n\n```text\nrepo/\n"
            "├── .agents/\n├── .gitignore\n├── .mcp.json\n├── .opencode/\n"
            "├── AGENTS.md\n├── extra.txt\n├── other/\n└── scripts/\n```\n\n## NEXT\n",
        )
        self.write(tmp, "extra.txt", "x\n")
        self.write(tmp, "other/file.txt", "y\n")
        self.assertEqual(self.git(tmp, "init", "-q").returncode, 0)
        self.assertEqual(self.git(tmp, "add", "-A").returncode, 0)
        return proc

    def check_findings(self, tmp):
        proc = self.run_cli(["--repo", tmp, "check", "--json"])
        return proc.returncode, json.loads(proc.stdout)["findings"]

    def codes(self, tmp):
        rc, findings = self.check_findings(tmp)
        return rc, [f["code"] for f in findings]

    def test_inventory_quota_config_defaults_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, ".agents/targets.json", json.dumps({"schema": 3, "hosts": []}))
            cfg, _r, _l = load_targets_from_path(path)
            self.assertEqual(cfg.inventory_lint, {})
            self.assertEqual(cfg.quota_lint, {})
            valid_inv = {
                "profile": "strict",
                "structure": {"file": "AGENTS.md", "section": "STRUCTURE"},
                "directories": [{
                    "readme": ".agents/rules/README.md",
                    "root": ".agents/rules",
                    "flat_sections": ["common", "on-demand"],
                    "placeholders": ["xxx.md"],
                }],
            }
            self.write_json(path, {"schema": 3, "hosts": [], "inventory_lint": valid_inv})
            cfg, _r, _l = load_targets_from_path(path)
            self.assertEqual(cfg.inventory_lint["structure"]["file"], "AGENTS.md")
            for bad in (
                [],
                "strict",
                {"profile": "bad"},
                {"profile": "strict"},
                {"profile": "strict", "extra": True},
                {"profile": "strict", "structure": {"file": "AGENTS.md"}},
                {"profile": "strict", "structure": {"file": "../x", "section": "S"}},
                {"profile": "strict", "directories": [{"readme": "r", "root": "x", "flat_sections": ["a/b"]}]},
                {"profile": "strict", "directories": [{"readme": "r", "root": "x", "placeholders": ["a/b"]}]},
            ):
                with self.subTest(bad=bad):
                    self.write_json(path, {"schema": 3, "hosts": [], "inventory_lint": bad})
                    with self.assertRaises(ConfigError):
                        load_targets_from_path(path)
            valid_quota = {
                "profile": "strict",
                "caps_file": ".agents/rules/common/agents.md",
                "caps_section": "Role Roster and Quotas",
                "roles_dir": ".agents/agents",
                "mcp_file": ".agents/mcp.json",
                "teams_dir": ".agents/teams",
                "teams_ignore": ["routing.md"],
            }
            self.write_json(path, {"schema": 3, "hosts": [], "quota_lint": valid_quota})
            cfg, _r, _l = load_targets_from_path(path)
            self.assertEqual(cfg.quota_lint["mcp_file"], ".agents/mcp.json")
            for bad in (
                [],
                {"profile": "bad"},
                {"profile": "strict"},
                {"profile": "strict", "caps_file": "a", "caps_section": "S", "roles_dir": "r", "mcp_file": "m", "teams_dir": "t", "extra": 1},
                {"profile": "strict", "caps_file": "../x", "caps_section": "S", "roles_dir": "r", "mcp_file": "m", "teams_dir": "t"},
                {"profile": "strict", "caps_file": "a", "caps_section": "S", "roles_dir": "r", "mcp_file": "m", "teams_dir": "t", "teams_ignore": ["a/b"]},
            ):
                with self.subTest(bad=bad):
                    self.write_json(path, {"schema": 3, "hosts": [], "quota_lint": bad})
                    with self.assertRaises(ConfigError):
                        load_targets_from_path(path)

    def test_inventory_lint_red_green_and_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            # Default off: adding untracked/undocumented entries is green.
            self.write(tmp, "newtop/file.txt", "z\n")
            self.assertEqual(self.git(tmp, "add", "-A").returncode, 0)
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 0, codes)
            self.set_config(tmp, "inventory_lint", {
                "profile": "strict",
                "structure": {"file": "AGENTS.md", "section": "STRUCTURE"},
                "directories": [{
                    "readme": ".agents/example_rules/README.md",
                    "root": ".agents/example_rules",
                    "flat_sections": ["common", "on-demand"],
                    "placeholders": ["xxx.md"],
                }],
            })
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 1, codes)
            self.assertIn("INVENTORY_STRUCTURE_OMITS", codes)
            # Repair structure tree; then break README coverage in each way.
            self.write(
                tmp,
                "AGENTS.md",
                "# Hub\n\n## STRUCTURE\n\n```text\nrepo/\n"
                "├── .agents/\n├── .gitignore\n├── .mcp.json\n├── .opencode/\n"
                "├── AGENTS.md\n├── extra.txt\n├── newtop/\n├── other/\n└── scripts/\n```\n\n## NEXT\n",
            )
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 0, codes)
            readme = ".agents/example_rules/README.md"
            original = self.read(os.path.join(tmp, *readme.split("/")))
            self.write(tmp, readme, original.replace("b.md", "renamed.md"))
            self.write(tmp, ".agents/example_rules/common/ghost.md", "# G\n")
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 1, codes)
            self.assertIn("INVENTORY_OMITS_FILE", codes)
            self.assertIn("INVENTORY_ABSENT_FILE", codes)
            os.unlink(os.path.join(tmp, ".agents/example_rules/common/ghost.md"))
            self.write(tmp, readme, original.replace("lang", "zzz"))
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 1, codes)
            self.assertIn("INVENTORY_OMITS_DIR", codes)
            self.write(tmp, readme, original)
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 0, codes)
            import shutil
            shutil.rmtree(os.path.join(tmp, ".git"))
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 1, codes)
            self.assertIn("INVENTORY_UNAVAILABLE", codes)

    def test_quota_lint_red_green_roles_mcp_team(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.write(
                tmp,
                ".agents/example_quota.md",
                "# Quota\n\n## Role Roster and Quotas\n\n"
                "| Asset | Cap |\n|---|---|\n"
                "| role files | 1 |\n| MCP servers | 0 |\n| members per team | 1 |\n",
            )
            self.write(tmp, ".agents/example_roles/a.md", "role a\n")
            self.write(tmp, ".agents/example_roles/b.md", "role b\n")
            self.write(
                tmp,
                ".agents/example_quota_mcp.json",
                json.dumps({"schema": 2, "servers": {
                    "local-a": {"enabled": True},
                    "local-b": {"enabled": False},
                }}),
            )
            self.write(
                tmp,
                ".agents/example_teams/t1.md",
                "# Team\n\n## Members\n- `a`\n- `b`\n",
            )
            self.set_config(tmp, "quota_lint", {
                "profile": "strict",
                "caps_file": ".agents/example_quota.md",
                "caps_section": "Role Roster and Quotas",
                "roles_dir": ".agents/example_roles",
                "mcp_file": ".agents/example_quota_mcp.json",
                "teams_dir": ".agents/example_teams",
                "teams_ignore": ["routing.md"],
            })
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 1, codes)
            for code in ("QUOTA_ROLES_EXCEEDED", "QUOTA_MCP_EXCEEDED", "QUOTA_TEAM_MEMBERS_EXCEEDED"):
                self.assertIn(code, codes)
            # Fix all three caps -> green.
            os.unlink(os.path.join(tmp, ".agents/example_roles/b.md"))
            self.write(
                tmp,
                ".agents/example_quota_mcp.json",
                json.dumps({"schema": 2, "servers": {"local-a": {"enabled": False}}}),
            )
            self.write(tmp, ".agents/example_teams/t1.md", "# Team\n\n## Members\n- `a`\n")
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 0, codes)
            # Missing quota table -> red config finding.
            os.unlink(os.path.join(tmp, ".agents/example_quota.md"))
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 1, codes)
            self.assertIn("QUOTA_CONFIG_MISSING", codes)


if __name__ == "__main__":
    unittest.main()
