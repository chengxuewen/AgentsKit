# -*- coding: utf-8 -*-
"""Tests for template-driven repository documents and marker data sources."""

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


class RepoTemplatesTest(unittest.TestCase):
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

    def init_repo(self, tmp):
        proc = self.run_cli(["--repo", tmp, "init"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.write(
            tmp,
            "pixi.toml",
            "[environments]\nserena = { features = [\"serena\"] }\n"
            "[tasks]\nmcp-serena = \"serena start-mcp-server\"\n",
        )
        self.write(tmp, ".agents/memorys/status.md", "# Status\n")
        self.write(tmp, ".agents/memorys/conventions.md", "# Conventions\n\n## C1: Check\n")
        self.write(tmp, ".agents/memorys/decisions.md", "# Decisions\n\n## D1: First\n")
        self.write(tmp, ".agents/memorys/pitfalls.md", "# Pitfalls\n\n## PIT-1: Trap\n")
        self.write(tmp, ".agents/memorys/backlog.md", "# Backlog\n")
        self.write(
            tmp,
            ".agents/skills/demo/SKILL.md",
            "---\nname: demo\ndescription: \"Demo skill description.\"\n---\n\n# Demo\n\nBody.\n",
        )
        self.write(tmp, ".agents/check-legs.txt", "alpha\nbeta\n")
        self.write(
            tmp,
            ".agents/templates/CONSTRAINTS.md",
            "# Constraints\n\n<!-- BEGIN:check-legs -->\n<!-- END:check-legs -->\n",
        )
        self.write(tmp, ".agents/templates/skill-registry.md", "| Skill | Purpose |\n|---|---|\n{{rows}}")
        self.write(
            tmp,
            ".agents/templates/memory-digest.md",
            "Latest D{{latest}}; count {{count}}; {{chunks_label}}; {{active_label}}; {{active_link}}",
        )
        self.write(
            tmp,
            "AGENTS.md",
            "# Project Hub\n\nKeep this narrative.\n\n"
            "<!-- BEGIN:project-skills -->\nold\n<!-- END:project-skills -->\n\n"
            "<!-- BEGIN:project-memory -->\nold\n<!-- END:project-memory -->\n",
        )
        return proc

    def set_repo_templates(self, tmp, config):
        path = os.path.join(tmp, ".agents", "targets.json")
        data = self.read_json(path)
        if config is None:
            data.pop("repo_templates", None)
        else:
            data["repo_templates"] = config
        self.write_json(path, data)

    def config(self):
        return {
            "CONSTRAINTS.md": {
                "template": ".agents/templates/CONSTRAINTS.md",
                "markers": {
                    "check-legs": {
                        "kind": "lines",
                        "file": ".agents/check-legs.txt",
                        "join": ", ",
                        "width": 88,
                    }
                },
            },
            "AGENTS.md": {
                "markers": {
                    "project-skills": {
                        "kind": "skills",
                        "limit": 90,
                        "links": False,
                        "first_sentence": True,
                        "strip_cjk": True,
                        "template": ".agents/templates/skill-registry.md",
                    },
                    "project-memory": {
                        "kind": "decisions",
                        "template": ".agents/templates/memory-digest.md",
                        "active": ".agents/memorys/decisions.md",
                        "archive": ".agents/memorys/decisions",
                    },
                }
            },
        }

    def check_findings(self, tmp):
        proc = self.run_cli(["--repo", tmp, "check", "--json"])
        return proc.returncode, json.loads(proc.stdout)["findings"]

    def test_repo_templates_config_defaults_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, ".agents/targets.json", json.dumps({"schema": 3, "hosts": []}))
            cfg, _resolved, _legacy = load_targets_from_path(path)
            self.assertEqual(cfg.repo_templates, {})
            self.write_json(path, {"schema": 3, "hosts": [], "repo_templates": self.config()})
            cfg, _resolved, _legacy = load_targets_from_path(path)
            self.assertEqual(cfg.repo_templates["CONSTRAINTS.md"]["markers"]["check-legs"]["kind"], "lines")
            invalid = [
                [],
                "x",
                {"../escape.md": {"template": "a.md"}},
                {".agents/inside.md": {"template": "a.md"}},
                {"OUT.md": {"template": "../a.md"}},
                {"OUT.md": {"template": "a.md", "extra": True}},
                {"OUT.md": {}},
                {"OUT.md": {"markers": []}},
                {"OUT.md": {"markers": {"m": {"kind": "unknown"}}}},
                {"OUT.md": {"markers": {"m": {"kind": "lines"}}}},
                {"OUT.md": {"markers": {"m": {"kind": "lines", "file": "../x", "extra": 1}}}},
                {"OUT.md": {"markers": {"m": {"kind": "skills", "limit": 0}}}},
                {"OUT.md": {"markers": {"m": {"kind": "skills", "links": "yes"}}}},
                {"OUT.md": {"markers": {"m": {"kind": "decisions", "active": "a"}}}},
                {"OUT.md": {"markers": {"bad name": {"kind": "lines", "file": "x"}}}},
            ]
            for bad in invalid:
                with self.subTest(bad=bad):
                    self.write_json(path, {"schema": 3, "hosts": [], "repo_templates": bad})
                    with self.assertRaises(ConfigError):
                        load_targets_from_path(path)

    def test_render_sync_check_and_negative_drift_proofs(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.set_repo_templates(tmp, self.config())
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            constraints = self.read(os.path.join(tmp, "CONSTRAINTS.md"))
            self.assertIn("alpha, beta", constraints)
            agents = self.read(os.path.join(tmp, "AGENTS.md"))
            self.assertIn("Keep this narrative.", agents)
            self.assertIn("| `demo` | Demo skill description. |", agents)
            self.assertIn("Latest D1; count 1; 0 verbatim chunks (D0-D0); active tail D1-D1;", agents)
            self.assertIn("[`.agents/memorys/decisions.md`](.agents/memorys/decisions.md)", agents)
            before = {rel: self.read(os.path.join(tmp, rel)) for rel in ("AGENTS.md", "CONSTRAINTS.md")}
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)
            for rel, content in before.items():
                self.assertEqual(self.read(os.path.join(tmp, rel)), content)

            # Planted drift: stale marker-derived document -> red -> sync repairs.
            self.write(tmp, "CONSTRAINTS.md", "# Constraints\n\nstale\n")
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            codes = [f["code"] for f in findings]
            self.assertIn("TEMPLATE_DOC_DRIFT", codes)
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)

            # Planted source drift: data source change makes generated output stale.
            self.write(tmp, ".agents/check-legs.txt", "alpha\nbeta\ngamma\n")
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            codes = [f["code"] for f in findings]
            self.assertIn("TEMPLATE_DOC_DRIFT", codes)
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            self.assertIn("gamma", self.read(os.path.join(tmp, "CONSTRAINTS.md")))
            self.assertEqual(self.run_cli(["--repo", tmp, "check", "--json"]).returncode, 0)

            # Missing generated dest -> red -> sync recreates from template.
            os.unlink(os.path.join(tmp, "CONSTRAINTS.md"))
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            self.assertIn("TEMPLATE_DOC_MISSING", [f["code"] for f in findings])
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            self.assertEqual(self.run_cli(["--repo", tmp, "check", "--json"]).returncode, 0)

            # Invalid/missing source raises a template finding, never silent output.
            os.unlink(os.path.join(tmp, ".agents/templates/memory-digest.md"))
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1, findings)
            self.assertIn("TEMPLATE_DOC_INVALID", [f["code"] for f in findings])


if __name__ == "__main__":
    unittest.main()
