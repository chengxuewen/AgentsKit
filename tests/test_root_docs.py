# -*- coding: utf-8 -*-
"""Tests for optional root-document ownership, budget and digest controls."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agents_kit.config import ConfigError, load_targets_from_path  # noqa: E402
from agents_kit.memory import parse_memory_config  # noqa: E402
from tests._support import run_cli as _shared_run_cli  # noqa: E402


class RootDocsTest(unittest.TestCase):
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

    def init(self, tmp, args=None):
        proc = self.run_cli(["--repo", tmp] + (args or ["init"]))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def set_root_docs(self, tmp, config):
        path = os.path.join(tmp, ".agents", "targets.json")
        data = self.read_json(path)
        if config is None:
            data.pop("root_docs", None)
        else:
            data["root_docs"] = config
        self.write_json(path, data)

    def marker_text(self, tmp, marker):
        text = self.read(os.path.join(tmp, "AGENTS.md"))
        match = re.search(
            r"<!-- BEGIN:%s -->(.*?)<!-- END:%s -->" % (re.escape(marker), re.escape(marker)),
            text,
            re.S,
        )
        self.assertIsNotNone(match, "missing marker %s" % marker)
        return match.group(1).strip()

    def test_root_docs_config_defaults_custom_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(
                tmp,
                ".agents/targets.json",
                json.dumps({"schema": 3, "hosts": []}),
            )
            cfg, _resolved, _legacy = load_targets_from_path(path)
            spec = cfg.root_docs
            self.assertEqual(
                spec.markers,
                {
                    "skills": "agents-skills",
                    "memory": "agents-memory",
                    "mcp": "agents-mcp",
                },
            )
            self.assertEqual(list(spec.managed), ["skills", "memory", "mcp"])
            self.assertEqual(spec.skills_summary, "full")
            self.assertIsNone(spec.max_bytes)

            self.write_json(
                path,
                {
                    "schema": 3,
                    "hosts": [],
                    "root_docs": {
                        "markers": {"skills": "project-skills"},
                        "managed": ["mcp", "skills"],
                        "skills_summary": "compact",
                        "max_bytes": 4096,
                    },
                },
            )
            cfg, _resolved, _legacy = load_targets_from_path(path)
            spec = cfg.root_docs
            self.assertEqual(spec.markers["skills"], "project-skills")
            self.assertEqual(spec.markers["memory"], "agents-memory")
            self.assertEqual(spec.markers["mcp"], "agents-mcp")
            self.assertEqual(list(spec.managed), ["mcp", "skills"])
            self.assertEqual(spec.skills_summary, "compact")
            self.assertEqual(spec.max_bytes, 4096)

            invalid = [
                [],
                "off",
                {"unknown": True},
                {"markers": []},
                {"markers": {"unknown": "x"}},
                {"markers": {"skills": ""}},
                {"markers": {"skills": "bad name"}},
                {"markers": {"skills": "agents-mcp"}},
                {"managed": "mcp"},
                {"managed": ["unknown"]},
                {"managed": ["mcp", "mcp"]},
                {"skills_summary": "short"},
                {"max_bytes": 0},
                {"max_bytes": -1},
                {"max_bytes": "10"},
                {"max_bytes": True},
            ]
            for bad in invalid:
                with self.subTest(bad=bad):
                    self.write_json(
                        path, {"schema": 3, "hosts": [], "root_docs": bad}
                    )
                    with self.assertRaises(ConfigError):
                        load_targets_from_path(path)

            self.assertEqual(
                parse_memory_config(
                    {"backend": "markdown", "digest": "compact"}, present=True
                ).digest,
                "compact",
            )

    def test_custom_markers_render_drift_and_repair(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            self.set_root_docs(
                tmp,
                {
                    "markers": {
                        "skills": "project-skills",
                        "memory": "project-memory",
                        "mcp": "project-mcp",
                    }
                },
            )
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            text = self.read(os.path.join(tmp, "AGENTS.md"))
            for marker in ("project-skills", "project-memory", "project-mcp"):
                self.assertIn("<!-- BEGIN:%s -->" % marker, text)
                self.assertIn("<!-- END:%s -->" % marker, text)
            self.assertNotIn("BEGIN:agents-skills", text)
            self.assertNotIn("BEGIN:agents-mcp", text)

            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(json.loads(proc.stdout)["ok"])

            stale = text.replace(
                "<!-- BEGIN:project-mcp -->",
                "<!-- BEGIN:project-mcp -->\nstale probe",
                1,
            )
            self.write(tmp, "AGENTS.md", stale)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("DRIFT_MARKER_CONTENT", codes)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertNotIn("stale probe", self.read(os.path.join(tmp, "AGENTS.md")))
            proc = self.run_cli(["--repo", tmp, "sync", "--dry-run", "--diff"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(proc.stdout.strip(), "")

    def test_managed_subset_preserves_project_owned_markers_and_full_opt_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            project_markers = (
                "# Project Hub\n\n"
                "<!-- BEGIN:project-skills -->\nproject-owned stale content\n<!-- END:project-skills -->\n\n"
                "<!-- BEGIN:project-memory -->\nproject memory content\n<!-- END:project-memory -->\n"
            )
            self.write(tmp, "AGENTS.md", project_markers)
            self.set_root_docs(
                tmp,
                {
                    "markers": {
                        "skills": "project-skills",
                        "memory": "project-memory",
                        "mcp": "agents-mcp",
                    },
                    "managed": ["mcp"],
                },
            )
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            text = self.read(os.path.join(tmp, "AGENTS.md"))
            self.assertIn(project_markers, text)
            self.assertIn("<!-- BEGIN:agents-mcp -->", text)
            self.assertIn("local-codegraph", self.marker_text(tmp, "agents-mcp"))
            self.assertNotIn("BEGIN:agents-skills", text)
            self.assertNotIn("BEGIN:agents-memory", text)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(json.loads(proc.stdout)["ok"])

        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            self.set_root_docs(tmp, {"managed": []})
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, "AGENTS.md")))
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(json.loads(proc.stdout)["ok"])

        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            self.write(tmp, "AGENTS.md", "# Hub\n<!-- BEGIN:project-skills -->\nunclosed\n")
            before = self.read(os.path.join(tmp, "AGENTS.md"))
            self.set_root_docs(
                tmp,
                {
                    "markers": {"skills": "project-skills"},
                    "managed": ["mcp"],
                },
            )
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(self.read(os.path.join(tmp, "AGENTS.md")).startswith(before.rstrip()))
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertNotIn("DRIFT_MARKER_UNCLOSED", codes)

    def test_compact_skill_summary_and_budget_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            long_description = (
                "Long skill description used to verify compact root document rendering "
                "keeps the first part and trims the rest deterministically without changing "
                "the skill metadata or links in the generated table."
            )
            self.write(
                tmp,
                ".agents/skills/long-desc/SKILL.md",
                "---\nname: long-desc\ndescription: \"%s\"\n---\n\n# Long desc\n\nBody.\n"
                % long_description,
            )
            self.set_root_docs(
                tmp,
                {"skills_summary": "compact", "max_bytes": 100000},
            )
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            text = self.read(os.path.join(tmp, "AGENTS.md"))
            expected = long_description[:77].rstrip() + "..."
            self.assertIn(expected, text)
            self.assertNotIn(long_description, text)
            self.assertIn(".agents/skills/long-desc/SKILL.md", text)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

            self.set_root_docs(tmp, {"skills_summary": "full", "max_bytes": 100000})
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn(long_description, self.read(os.path.join(tmp, "AGENTS.md")))

            self.set_root_docs(tmp, {"skills_summary": "full", "max_bytes": 200})
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            findings = json.loads(proc.stdout)["findings"]
            budget = [f for f in findings if f["code"] == "ROOT_DOC_BUDGET_EXCEEDED"]
            self.assertEqual(len(budget), 1)
            self.assertEqual(budget[0]["path"], "AGENTS.md")
            self.assertEqual(budget[0]["severity"], "error")
            self.assertIn("200", budget[0]["message"])

            self.set_root_docs(tmp, {"skills_summary": "full", "max_bytes": 100000})
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertNotIn("ROOT_DOC_BUDGET_EXCEEDED", codes)

    def test_memory_compact_digest_is_pointer_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp, ["init", "--memory", "markdown"])
            status_path = os.path.join(tmp, ".agents", "memorys", "status.md")
            with open(status_path, "a", encoding="utf-8") as handle:
                handle.write("\nMEMORY_EXCERPT_CANARY should not be embedded in compact digest.\n")
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            targets = self.read_json(targets_path)
            targets["memory"] = {"backend": "markdown", "digest": "compact"}
            self.write_json(targets_path, targets)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            marker = self.marker_text(tmp, "agents-memory")
            self.assertNotIn("MEMORY_EXCERPT_CANARY", marker)
            self.assertIn("status.md", marker)
            self.assertIn("decisions.md", marker)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(json.loads(proc.stdout)["ok"])

    def test_root_docs_config_applies_to_workspace_sync_and_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            self.write_json(
                os.path.join(tmp, ".agents", "workspace.json"),
                {
                    "schema": 1,
                    "members": [
                        {"id": "root", "path": ".", "parent": None, "inherit": []}
                    ],
                },
            )
            self.set_root_docs(
                tmp,
                {
                    "markers": {"skills": "ws-skills", "memory": "ws-memory", "mcp": "ws-mcp"},
                    "skills_summary": "compact",
                    "max_bytes": 100000,
                },
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            text = self.read(os.path.join(tmp, "AGENTS.md"))
            self.assertIn("<!-- BEGIN:ws-skills -->", text)
            self.assertIn("<!-- BEGIN:ws-mcp -->", text)
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(json.loads(proc.stdout)["ok"])

            self.set_root_docs(
                tmp,
                {
                    "markers": {"skills": "ws-skills", "memory": "ws-memory", "mcp": "ws-mcp"},
                    "skills_summary": "compact",
                    "max_bytes": 100,
                },
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("ROOT_DOC_BUDGET_EXCEEDED", codes)


if __name__ == "__main__":
    unittest.main()
