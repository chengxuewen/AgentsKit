# -*- coding: utf-8 -*-
"""Tests for optional role/team structure and generated-tracked checks."""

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


class GovernanceLintTest(unittest.TestCase):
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

    def set_governance_lint(self, tmp, config):
        path = os.path.join(tmp, ".agents", "targets.json")
        data = self.read_json(path)
        if config is None:
            data.pop("governance_lint", None)
        else:
            data["governance_lint"] = config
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
        return proc

    def sync(self, tmp):
        proc = self.run_cli(["--repo", tmp, "sync"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def check_findings(self, tmp):
        proc = self.run_cli(["--repo", tmp, "check", "--json"])
        return proc.returncode, json.loads(proc.stdout)["findings"]

    def write_roles(self, tmp, acceptance=False):
        body = "\nMy acceptance: checks pass.\n" if acceptance else "\n# Role body\n"
        self.write(
            tmp,
            ".agents/agents/role-a.md",
            "---\nname: role-a\ndescription: Role A\nmode: subagent\n---\n%s"
            % body,
        )
        self.write(
            tmp,
            ".agents/agents/role-b.md",
            "---\nname: role-b\ndescription: Role B\nmode: subagent\n---\n%s"
            % body,
        )
        self.write(
            tmp,
            ".agents/teams/team-a.md",
            "---\nname: team-a\ndescription: Team A\nmode: primary\n"
            "lead: role-a\nmembers: [role-a, role-b]\n---\n\n# Team A\n",
        )

    def test_governance_lint_config_defaults_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, ".agents/targets.json", json.dumps({"schema": 3, "hosts": []}))
            spec = load_targets_from_path(path)[0].governance_lint
            self.assertEqual(spec.profile, "off")
            self.assertFalse(spec.require_acceptance)
            self.assertFalse(spec.generated_tracked)
            self.assertEqual(
                spec.generated_paths,
                ["AGENTS.md", ".mcp.json", ".opencode/opencode.json"],
            )

            self.write_json(
                path,
                {
                    "schema": 3,
                    "hosts": [],
                    "governance_lint": {
                        "profile": "strict",
                        "require_acceptance": True,
                        "generated_tracked": True,
                        "generated_paths": ["AGENTS.md", "dist/out.txt"],
                    },
                },
            )
            spec = load_targets_from_path(path)[0].governance_lint
            self.assertEqual(spec.profile, "strict")
            self.assertTrue(spec.require_acceptance)
            self.assertTrue(spec.generated_tracked)
            self.assertEqual(spec.generated_paths, ["AGENTS.md", "dist/out.txt"])

            invalid = [
                [],
                "strict",
                {"profile": "unknown"},
                {"profile": "strict", "extra": True},
                {"profile": "strict", "require_acceptance": "yes"},
                {"profile": "strict", "generated_tracked": "yes"},
                {"profile": "strict", "generated_paths": "AGENTS.md"},
                {"profile": "strict", "generated_paths": ["../escape"]},
                {"profile": "strict", "generated_paths": ["/abs"]},
            ]
            for bad in invalid:
                with self.subTest(bad=bad):
                    self.write_json(path, {"schema": 3, "hosts": [], "governance_lint": bad})
                    with self.assertRaises(ConfigError):
                        load_targets_from_path(path)

    def test_role_and_team_structure_lint_and_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.write_roles(tmp, acceptance=False)
            self.sync(tmp)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)
            codes = [f["code"] for f in findings]
            self.assertNotIn("ROLE_FIELD_MISSING", codes)
            self.assertNotIn("TEAM_FIELD_MISSING", codes)

            self.set_governance_lint(tmp, {"profile": "strict", "require_acceptance": True})
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            codes = [f["code"] for f in findings]
            self.assertIn("ROLE_ACCEPTANCE_MISSING", codes)
            self.assertEqual(codes.count("ROLE_ACCEPTANCE_MISSING"), 2)
            self.assertEqual(codes.count("ROLE_NAME_MISMATCH"), 0)

            self.write_roles(tmp, acceptance=True)
            self.sync(tmp)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)
            codes = [f["code"] for f in findings]
            self.assertNotIn("ROLE_ACCEPTANCE_MISSING", codes)

            self.write(
                tmp,
                ".agents/agents/bad-role.md",
                "---\nname: wrong-name\ndescription: Bad role\n---\n\n# Bad\n",
            )
            self.write(
                tmp,
                ".agents/teams/bad-team.md",
                "---\nname: bad-team\nmode: primary\n"
                "lead: missing-role\nmembers: [role-a, ghost-role]\n---\n\n# Bad team\n",
            )
            self.sync(tmp)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            codes = [f["code"] for f in findings]
            self.assertIn("ROLE_FIELD_MISSING", codes)
            self.assertIn("ROLE_NAME_MISMATCH", codes)
            self.assertIn("TEAM_FIELD_MISSING", codes)
            self.assertIn("TEAM_ROLE_MISSING", codes)

    def test_generated_tracked_requires_git_tracking_and_not_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.sync(tmp)
            self.set_governance_lint(
                tmp,
                {
                    "profile": "strict",
                    "generated_tracked": True,
                    "generated_paths": ["AGENTS.md", ".mcp.json", ".opencode/opencode.json"],
                },
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            self.assertIn("GENERATED_TRACKED_UNAVAILABLE", [f["code"] for f in findings])

        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.sync(tmp)
            self.set_governance_lint(
                tmp,
                {
                    "profile": "strict",
                    "generated_tracked": True,
                    "generated_paths": [
                        "AGENTS.md",
                        ".mcp.json",
                        ".opencode/opencode.json",
                        "dist/missing.gen",
                    ],
                },
            )
            subprocess = __import__("subprocess")
            subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            codes = [f["code"] for f in findings]
            self.assertIn("GENERATED_TRACKED_UNTRACKED", codes)
            self.assertIn("GENERATED_TRACKED_MISSING", codes)

            self.write(tmp, ".gitignore", ".mcp.json\n")
            rc, findings = self.check_findings(tmp)
            codes = [f["code"] for f in findings]
            self.assertIn("GENERATED_TRACKED_IGNORED", codes)

            subprocess.run(
                ["git", "add", "-f", "AGENTS.md", ".mcp.json", ".opencode/opencode.json"],
                cwd=tmp,
                check=True,
            )
            self.set_governance_lint(
                tmp,
                {
                    "profile": "strict",
                    "generated_tracked": True,
                    "generated_paths": ["AGENTS.md", ".mcp.json", ".opencode/opencode.json"],
                },
            )
            rc, findings = self.check_findings(tmp)
            codes = [f["code"] for f in findings]
            for code in (
                "GENERATED_TRACKED_UNTRACKED",
                "GENERATED_TRACKED_MISSING",
                "GENERATED_TRACKED_IGNORED",
                "GENERATED_TRACKED_UNAVAILABLE",
            ):
                self.assertNotIn(code, codes)
            self.assertEqual(rc, 0, findings)

    def test_reusable_governance_template_documents_patterns(self):
        path = os.path.join(ROOT, "templates", "governance-patterns.md")
        self.assertTrue(os.path.isfile(path))
        text = self.read(path)
        for needle in (
            "ok", "skip", "fail", "negative proof", "My acceptance", "evidence", "quota"
        ):
            self.assertIn(needle.lower(), text.lower())


if __name__ == "__main__":
    unittest.main()
