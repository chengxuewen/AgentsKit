# -*- coding: utf-8 -*-
"""Tests for optional skill trigger-matrix and reference/format lint."""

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


class SkillLintTest(unittest.TestCase):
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

    def set_skill_lint(self, tmp, config):
        path = os.path.join(tmp, ".agents", "targets.json")
        data = self.read_json(path)
        if config is None:
            data.pop("skill_lint", None)
        else:
            data["skill_lint"] = config
        self.write_json(path, data)

    def init_repo(self, tmp):
        proc = self.run_cli(["--repo", tmp, "init"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        proc = self.run_cli(["--repo", tmp, "sync"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def write_skill(self, tmp, name, description="Demo skill", body="# Demo\n\nBody.\n"):
        self.write(
            tmp,
            ".agents/skills/%s/SKILL.md" % name,
            '---\nname: %s\ndescription: "%s"\n---\n\n%s' % (name, description, body),
        )

    def check_findings(self, tmp):
        proc = self.run_cli(["--repo", tmp, "check", "--json"])
        data = json.loads(proc.stdout)
        return proc.returncode, data["findings"]

    def test_skill_lint_config_defaults_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, ".agents/targets.json", json.dumps({"schema": 3, "hosts": []}))
            cfg, _resolved, _legacy = load_targets_from_path(path)
            spec = cfg.skill_lint
            self.assertEqual(spec.profile, "off")
            self.assertIsNone(spec.triggers_file)
            self.assertEqual(spec.triggers_severity, "warning")
            self.assertEqual(spec.allow_commands, [])
            self.assertEqual(spec.allow_paths, [])

            self.write_json(
                path,
                {
                    "schema": 3,
                    "hosts": [],
                    "skill_lint": {
                        "profile": "strict",
                        "triggers_file": "TRIGGERS.md",
                        "triggers_severity": "error",
                        "allow_commands": ["external-cmd"],
                        "allow_paths": [".agents/mcp.local.json"],
                    },
                },
            )
            spec = load_targets_from_path(path)[0].skill_lint
            self.assertEqual(spec.profile, "strict")
            self.assertEqual(spec.triggers_file, "TRIGGERS.md")
            self.assertEqual(spec.triggers_severity, "error")
            self.assertEqual(spec.allow_commands, ["external-cmd"])
            self.assertEqual(spec.allow_paths, [".agents/mcp.local.json"])

            invalid = [
                [],
                "strict",
                {"profile": "unknown"},
                {"profile": "strict", "extra": True},
                {"profile": "strict", "triggers_file": "../TRIGGERS.md"},
                {"profile": "strict", "triggers_file": "/abs/TRIGGERS.md"},
                {"profile": "strict", "triggers_file": 1},
                {"profile": "strict", "triggers_severity": "info"},
                {"profile": "strict", "allow_commands": "x"},
                {"profile": "strict", "allow_paths": [1]},
            ]
            for bad in invalid:
                with self.subTest(bad=bad):
                    self.write_json(path, {"schema": 3, "hosts": [], "skill_lint": bad})
                    with self.assertRaises(ConfigError):
                        load_targets_from_path(path)

    def test_default_off_leaves_existing_skill_gate_behavior(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.write_skill(
                tmp,
                "legacy",
                description="bad \\q escape",
                body="# Legacy\n\nSee @missing.md and `/missing-skill`.\n",
            )
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)
            codes = [f["code"] for f in findings]
            for code in (
                "SKILL_FRONTMATTER_INVALID",
                "SKILL_REFERENCE_MISSING",
                "SKILL_COMMAND_REF_MISSING",
                "SKILL_LINK_BROKEN",
                "SKILL_TRIGGER_UNROUTED",
            ):
                self.assertNotIn(code, codes)

    def test_strict_frontmatter_and_reference_checks_with_skips_and_allowlists(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.set_skill_lint(tmp, {"profile": "strict"})
            self.write_skill(
                tmp,
                "refs",
                description="bad \\q escape",
                body=(
                    "# Refs\n\n"
                    "Broken: @references/missing.md `/bad-cmd` [x](references/gone.md) `references/missing.sh`\n"
                    "Valid: [ok](references/ok.md) @references/ok.md `/repo-audit`\n"
                    "```markdown\n@ignored.md `/ignored-cmd` [x](ignored.md)\n```\n"
                ),
            )
            self.write(tmp, ".agents/skills/refs/references/ok.md", "# Ok\n")
            self.write_skill(tmp, "repo-audit")
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            codes = [f["code"] for f in findings]
            self.assertIn("SKILL_FRONTMATTER_INVALID", codes)
            self.assertIn("SKILL_REFERENCE_MISSING", codes)
            self.assertIn("SKILL_COMMAND_REF_MISSING", codes)
            self.assertIn("SKILL_LINK_BROKEN", codes)
            self.assertIn("SKILL_PATH_MISSING", codes)
            # Valid refs and fenced examples are not reported.
            messages = [f["message"] for f in findings]
            self.assertFalse(any("ignored.md" in m or "ignored-cmd" in m for m in messages))
            self.assertFalse(any("references/ok.md" in m for m in messages))

            self.set_skill_lint(
                tmp,
                {"profile": "strict", "allow_commands": ["bad-cmd"]},
            )
            self.write_skill(
                tmp,
                "refs",
                description="valid \"escaped\" description",
                body="# Refs\n\nSee `/bad-cmd` and `/repo-audit`.\n",
            )
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)
            codes = [f["code"] for f in findings]
            self.assertNotIn("SKILL_FRONTMATTER_INVALID", codes)
            self.assertNotIn("SKILL_COMMAND_REF_MISSING", codes)

    def test_trigger_matrix_ownership_and_severity(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.write_skill(tmp, "alpha")
            self.write_skill(tmp, "beta")
            self.write_skill(tmp, "gamma")
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            self.write(
                tmp,
                ".agents/skills/TRIGGERS.md",
                "# Triggers\n\n"
                "| Intent | Trigger phrases | Owning skill | Hand-off |\n"
                "|---|---|---|---|\n"
                "| A | `alpha` | `alpha` | - |\n"
                "| B | `beta` | `beta` | - |\n"
                "| C | `beta2` | `beta` | - |\n"
                "| D | `unknown` | `missing` | - |\n",
            )
            self.set_skill_lint(
                tmp,
                {"profile": "strict", "triggers_file": "TRIGGERS.md"},
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)
            found = [f for f in findings if f["code"].startswith("SKILL_TRIGGER_")]
            codes = [f["code"] for f in found]
            self.assertIn("SKILL_TRIGGER_UNROUTED", codes)
            self.assertIn("SKILL_TRIGGER_DUPLICATE_OWNER", codes)
            self.assertIn("SKILL_TRIGGER_OWNER_UNKNOWN", codes)
            self.assertTrue(all(f["severity"] == "warning" for f in found))

            self.set_skill_lint(
                tmp,
                {
                    "profile": "strict",
                    "triggers_file": "TRIGGERS.md",
                    "triggers_severity": "error",
                },
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            self.assertTrue(
                all(f["severity"] == "error" for f in findings if f["code"].startswith("SKILL_TRIGGER_"))
            )

            self.write(
                tmp,
                ".agents/skills/TRIGGERS.md",
                "# Triggers\n\n"
                "| Intent | Trigger phrases | Owning skill | Hand-off |\n"
                "|---|---|---|---|\n"
                "| A | `alpha` | `alpha` | - |\n"
                "| B | `beta` | `beta` | - |\n"
                "| C | `gamma` | `gamma` | - |\n",
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)
            self.assertFalse([f for f in findings if f["code"].startswith("SKILL_TRIGGER_")])

            os.unlink(os.path.join(tmp, ".agents", "skills", "TRIGGERS.md"))
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            self.assertIn("SKILL_TRIGGERS_FILE_MISSING", [f["code"] for f in findings])


if __name__ == "__main__":
    unittest.main()
