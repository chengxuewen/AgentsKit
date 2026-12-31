# -*- coding: utf-8 -*-
"""Tests for optional resident-context/document budget lint and inventory."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agents_kit import decision_archive  # noqa: E402
from agents_kit.config import ConfigError, load_targets_from_path  # noqa: E402
from tests._support import run_cli as _shared_run_cli  # noqa: E402


class BudgetLintTest(unittest.TestCase):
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

    def set_budget(self, tmp, config):
        path = os.path.join(tmp, ".agents", "targets.json")
        data = self.read_json(path)
        if config is None:
            data.pop("budget_lint", None)
        else:
            data["budget_lint"] = config
        self.write_json(path, data)

    def init_repo(self, tmp):
        proc = self.run_cli(["--repo", tmp, "init", "--mcp", "none"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.write(tmp, "docs/architecture.md", "# Arch\n")
        self.write(tmp, "docs/plans/p.md", "# Plan\n")
        self.write(tmp, "docs/other.md", "# Doc\n")
        self.write(
            tmp,
            ".agents/templates/CONTEXT-BUDGET.md",
            "total={{instructions_total}}/{{instructions_cap}} status={{status_size}}/{{status_cap}} "
            "agents={{agents_size}}/{{agents_cap}} active={{active_decisions_size}}/"
            "{{active_decisions_cap}} chunks={{chunks_count}} chunk_cap={{chunk_cap}} "
            "entries={{chunk_entries_cap}} arch={{architecture_size}}/{{architecture_cap}} "
            "doc={{doc_cap}} plan={{plan_cap}}\n{{instruction_rows}}\n{{rule_rows}}\n{{skill_rows}}\n",
        )
        self.write(
            tmp,
            ".opencode/opencode.json",
            json.dumps({"instructions": ["AGENTS.md"]}, indent=2) + "\n",
        )
        self.write(tmp, "AGENTS.md", "# Hub\n")
        self.write(tmp, ".agents/memorys/status.md", "# Status\n")
        self.write(tmp, ".agents/memorys/conventions.md", "# Conventions\n")
        self.write(tmp, ".agents/memorys/decisions.md", "# Decisions\n\n## D1: First\n")
        self.write(tmp, ".agents/memorys/pitfalls.md", "# Pitfalls\n")
        self.write(tmp, ".agents/memorys/backlog.md", "# Backlog\n")
        proc = self.run_cli(["--repo", tmp, "sync"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def budget_config(self):
        return {
            "profile": "strict",
            "instructions": {"file": ".opencode/opencode.json", "max_total_bytes": 5000},
            "files": [
                {"path": ".agents/memorys/status.md", "max_bytes": 5000},
                {"path": "AGENTS.md", "max_bytes": 10000},
            ],
            "docs": {
                "root": "docs",
                "default_max_bytes": 5000,
                "file_caps": [{"path": "docs/architecture.md", "max_bytes": 1000}],
                "prefix_caps": [{"prefix": "docs/plans/", "max_bytes": 2000}],
            },
            "decisions": {
                "active_max_bytes": 5000,
                "chunk_max_bytes": 5000,
                "chunk_max_entries": 2,
            },
            "inventory": {
                "path": "docs/governance/CONTEXT-BUDGET.md",
                "template": ".agents/templates/CONTEXT-BUDGET.md",
                "rules_dir": ".agents/rules",
                "skills_dir": ".agents/skills",
            },
        }

    def codes(self, tmp):
        proc = self.run_cli(["--repo", tmp, "check", "--json"])
        return proc.returncode, [f["code"] for f in json.loads(proc.stdout)["findings"]]

    def test_budget_config_defaults_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, ".agents/targets.json", json.dumps({"schema": 3, "hosts": []}))
            cfg, _r, _l = load_targets_from_path(path)
            self.assertEqual(cfg.budget_lint, {})
            self.write_json(path, {"schema": 3, "hosts": [], "budget_lint": self.budget_config()})
            cfg, _r, _l = load_targets_from_path(path)
            self.assertEqual(cfg.budget_lint["instructions"]["max_total_bytes"], 5000)
            self.assertEqual(cfg.budget_lint["docs"]["prefix_caps"][0]["prefix"], "docs/plans/")
            invalid = [
                [],
                "strict",
                {"profile": "bad"},
                {"profile": "strict"},
                {"profile": "strict", "extra": True},
                {"profile": "strict", "instructions": {"file": "../x", "max_total_bytes": 1}},
                {"profile": "strict", "instructions": {"file": "a", "max_total_bytes": 0}},
                {"profile": "strict", "files": [{"path": "a", "max_bytes": -1}]},
                {"profile": "strict", "files": [{"path": "a"}]},
                {"profile": "strict", "docs": {"root": "docs", "default_max_bytes": 1, "extra": 1}},
                {"profile": "strict", "docs": {"root": "docs", "default_max_bytes": 0}},
                {"profile": "strict", "docs": {"root": "docs", "default_max_bytes": 1, "prefix_caps": [{"prefix": "../x", "max_bytes": 1}]}},
                {"profile": "strict", "decisions": {"active_max_bytes": 1}},
                {"profile": "strict", "inventory": {"path": ".agents/x.md", "template": "t", "rules_dir": "r", "skills_dir": "s"}},
                {"profile": "strict", "inventory": {"path": "out.md", "template": "../t", "rules_dir": "r", "skills_dir": "s"}},
            ]
            for bad in invalid:
                with self.subTest(bad=bad):
                    self.write_json(path, {"schema": 3, "hosts": [], "budget_lint": bad})
                    with self.assertRaises(ConfigError):
                        load_targets_from_path(path)

    def test_budget_check_sync_inventory_and_negative_proofs(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_repo(tmp)
            self.set_budget(tmp, self.budget_config())
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            inv = self.read(os.path.join(tmp, "docs/governance/CONTEXT-BUDGET.md"))
            self.assertIn("total=", inv)
            self.assertIn(".agents/rules/", inv)
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 0, codes)
            # Read-only check does not modify the inventory.
            before = self.read(os.path.join(tmp, "docs/governance/CONTEXT-BUDGET.md"))
            self.assertEqual(self.codes(tmp)[0], 0)
            self.assertEqual(self.read(os.path.join(tmp, "docs/governance/CONTEXT-BUDGET.md")), before)

            # Status over cap.
            status = ".agents/memorys/status.md"
            status_orig = self.read(os.path.join(tmp, *status.split("/")))
            self.write(tmp, status, "x" * 5001)
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 1, codes)
            self.assertIn("BUDGET_FILE_EXCEEDED", codes)
            self.write(tmp, status, status_orig)

            # Doc cap overrides (architecture cap 1000, plan cap 2000, default 5000).
            self.write(tmp, "docs/architecture.md", "x" * 1001)
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 1, codes)
            self.assertIn("BUDGET_DOC_EXCEEDED", codes)
            self.write(tmp, "docs/architecture.md", "# Arch\n")
            self.write(tmp, "docs/plans/p.md", "x" * 2001)
            rc, codes = self.codes(tmp)
            self.assertIn("BUDGET_DOC_EXCEEDED", codes)
            self.write(tmp, "docs/plans/p.md", "# Plan\n")
            self.write(tmp, "docs/other.md", "x" * 5001)
            rc, codes = self.codes(tmp)
            self.assertIn("BUDGET_DOC_EXCEEDED", codes)
            self.write(tmp, "docs/other.md", "# Doc\n")

            # Instructions total/missing.
            oc = ".opencode/opencode.json"
            oc_orig = self.read(os.path.join(tmp, *oc.split("/")))
            data = json.loads(oc_orig)
            self.write(tmp, "big.md", "x" * 6001)
            data["instructions"] = data.get("instructions", []) + ["missing-file.md", "big.md"]
            self.write(tmp, oc, json.dumps(data, indent=2) + "\n")
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 1, codes)
            self.assertIn("BUDGET_INSTRUCTIONS_MISSING", codes)
            self.assertIn("BUDGET_INSTRUCTIONS_EXCEEDED", codes)
            self.write(tmp, oc, oc_orig)
            os.unlink(os.path.join(tmp, "big.md"))

            # Inventory drift -> red -> sync repairs; missing -> red -> sync repairs.
            inv_path = "docs/governance/CONTEXT-BUDGET.md"
            inv_orig = self.read(os.path.join(tmp, *inv_path.split("/")))
            self.write(tmp, inv_path, "stale\n")
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 1, codes)
            self.assertIn("BUDGET_INVENTORY_STALE", codes)
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            self.assertEqual(self.read(os.path.join(tmp, *inv_path.split("/"))), inv_orig)
            os.unlink(os.path.join(tmp, *inv_path.split("/")))
            rc, codes = self.codes(tmp)
            self.assertIn("BUDGET_INVENTORY_MISSING", codes)
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            self.assertEqual(self.read(os.path.join(tmp, *inv_path.split("/"))), inv_orig)

            # Decisions archive caps/contiguity/index/active tail.
            self.write(tmp, ".agents/memorys/decisions.md", "# Decisions\n\n## D1: First\n" + "x" * 5001)
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 1, codes)
            self.assertIn("BUDGET_ACTIVE_DECISIONS_EXCEEDED", codes)
            self.write(tmp, ".agents/memorys/decisions.md", "# Decisions\n\n## D3: Active\n")
            self.write(
                tmp,
                ".agents/memorys/decisions/D0001-D0001.md",
                "# Chunk\n\n## D1: First\n\n## D2: Second\n\n## D3: Third\n",
            )
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 1, codes)
            self.assertIn("BUDGET_CHUNK_ENTRIES_EXCEEDED", codes)
            self.assertIn("BUDGET_CHUNK_RANGE", codes)
            self.assertIn("BUDGET_DECISIONS_INDEX_MISSING", codes)
            self.assertIn("BUDGET_ACTIVE_TAIL_ORDER", codes)
            os.unlink(os.path.join(tmp, ".agents/memorys/decisions/D0001-D0001.md"))
            self.write(
                tmp,
                ".agents/memorys/decisions/D0001-D0002.md",
                "# Chunk\n\n## D1: First\n\n## D2: Second\n",
            )
            decision_archive.write_index(tmp)
            self.assertEqual(self.run_cli(["--repo", tmp, "sync"]).returncode, 0)
            rc, codes = self.codes(tmp)
            self.assertEqual(rc, 0, codes)


if __name__ == "__main__":
    unittest.main()
