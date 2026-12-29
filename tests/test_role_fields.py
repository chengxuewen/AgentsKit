# -*- coding: utf-8 -*-
"""Tests for adapter role-field capabilities and dropped-field policies."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agents_kit.adapters.common import role_field_capabilities  # noqa: E402
from agents_kit.config import ConfigError, load_targets_from_path  # noqa: E402
from tests._support import run_cli as _shared_run_cli  # noqa: E402


class RoleFieldsTest(unittest.TestCase):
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

    def setup_role_repo(self, tmp):
        proc = self.run_cli(["--repo", tmp, "init"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.write(
            tmp,
            ".agents/skills/repo-audit/SKILL.md",
            "---\nname: repo-audit\ndescription: Audit repository.\n---\n\n# Audit\n",
        )
        self.write(
            tmp,
            ".agents/agents/custom-reviewer.md",
            "---\n"
            "name: custom-reviewer\n"
            "description: Custom reviewer role\n"
            "mode: subagent\n"
            "read_only: true\n"
            "tools: [read, grep, glob, edit]\n"
            "skills: [repo-audit]\n"
            "model: inherit\n"
            "---\n\n# Custom Reviewer\n\nReview only.\n",
        )
        return os.path.join(tmp, ".agents", "targets.json")

    def set_role_fields(self, tmp, config):
        path = os.path.join(tmp, ".agents", "targets.json")
        data = self.read_json(path)
        if config is None:
            data.pop("role_fields", None)
        else:
            data["role_fields"] = config
        self.write_json(path, data)

    def test_role_fields_config_defaults_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, ".agents/targets.json", json.dumps({"schema": 3, "hosts": []}))
            cfg, _resolved, _legacy = load_targets_from_path(path)
            self.assertEqual(cfg.role_fields.policy, "warn")
            for policy in ("warn", "preserve", "strict", "off"):
                self.write_json(
                    path,
                    {"schema": 3, "hosts": [], "role_fields": {"policy": policy}},
                )
                cfg, _resolved, _legacy = load_targets_from_path(path)
                self.assertEqual(cfg.role_fields.policy, policy)
            for bad in ([], "warn", {"policy": "unknown"}, {"extra": True}, {"policy": 1}):
                with self.subTest(bad=bad):
                    self.write_json(
                        path, {"schema": 3, "hosts": [], "role_fields": bad}
                    )
                    with self.assertRaises(ConfigError):
                        load_targets_from_path(path)

    def test_capabilities_expose_mapped_and_dropped_fields(self):
        caps = role_field_capabilities("opencode")
        self.assertIn("permissions", caps["supported"])
        self.assertIn("read_only", caps["mapped"])
        self.assertNotIn("skills", caps["supported"])
        self.assertNotIn("tools", caps["supported"])
        buddy = role_field_capabilities("codebuddy")
        self.assertIn("tools", buddy["supported"])
        self.assertIn("skills", buddy["supported"])
        self.assertEqual(role_field_capabilities("unknown")["supported"], [])

    def test_default_warn_reports_dropped_fields_without_changing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_role_repo(tmp)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            card = self.read(os.path.join(tmp, ".opencode", "agents", "custom-reviewer.md"))
            self.assertIn("permissions:", card)
            self.assertNotIn("tools:", card)
            self.assertNotIn("Preserved role fields", card)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            found = [f for f in data["findings"] if f["code"] == "ROLE_FIELD_DROPPED"]
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0]["severity"], "warning")
            self.assertEqual(found[0]["path"], ".agents/agents/custom-reviewer.md")
            self.assertIn("skills", found[0]["message"])
            self.assertIn("tools", found[0]["message"])

    def test_strict_policy_fails_check_and_off_policy_silences(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_role_repo(tmp)
            self.set_role_fields(tmp, {"policy": "strict"})
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            found = [f for f in data["findings"] if f["code"] == "ROLE_FIELD_DROPPED"]
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0]["severity"], "error")

        with tempfile.TemporaryDirectory() as tmp:
            self.setup_role_repo(tmp)
            self.set_role_fields(tmp, {"policy": "off"})
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertNotIn("ROLE_FIELD_DROPPED", codes)

    def test_preserve_policy_emits_deterministic_body_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_role_repo(tmp)
            self.set_role_fields(tmp, {"policy": "preserve"})
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            card_path = os.path.join(tmp, ".opencode", "agents", "custom-reviewer.md")
            card = self.read(card_path)
            self.assertIn("Preserved role fields", card)
            self.assertIn("skills", card)
            self.assertIn("repo-audit", card)
            self.assertIn("tools", card)
            self.assertIn("permissions:", card)
            self.assertNotIn("tools:", card)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertNotIn("ROLE_FIELD_DROPPED", codes)
            before = self.read(card_path)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(self.read(card_path), before)
            proc = self.run_cli(["--repo", tmp, "sync", "--dry-run", "--diff"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(proc.stdout.strip(), "")

    def test_codebuddy_unknown_field_warning_uses_shared_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init", "--hosts", "codebuddy"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.write(
                tmp,
                ".agents/agents/buddy-role.md",
                "---\nname: buddy-role\ndescription: Buddy role\nmode: subagent\n"
                "model: inherit\nhobby: chess\n---\n\n# Buddy\n",
            )
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            card = self.read(os.path.join(tmp, ".codebuddy", "agents", "buddy-role.md"))
            self.assertNotIn("hobby", card)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            found = [
                f for f in json.loads(proc.stdout)["findings"] if f["code"] == "ROLE_FIELD_DROPPED"
            ]
            self.assertTrue(any("hobby" in f["message"] for f in found))


if __name__ == "__main__":
    unittest.main()
