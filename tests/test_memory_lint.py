# -*- coding: utf-8 -*-
"""Tests for optional structured memory templates and lint checks."""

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


class MemoryLintTest(unittest.TestCase):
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

    def set_memory_lint(self, tmp, config):
        path = os.path.join(tmp, ".agents", "targets.json")
        data = self.read_json(path)
        if config is None:
            data.pop("memory_lint", None)
        else:
            data["memory_lint"] = config
        self.write_json(path, data)

    def setup_structured_repo(self, tmp):
        proc = self.run_cli(["--repo", tmp, "init", "--memory", "markdown"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.write(tmp, ".agents/memorys/status.md", "# Status\n\nCurrent phase: test.\nSee D2 and PIT-1.\n")
        self.write(
            tmp,
            ".agents/memorys/conventions.md",
            "# Conventions\n\n## C1: Run checks\nRun `python3 -m unittest`.\n",
        )
        self.write(
            tmp,
            ".agents/memorys/decisions.md",
            "# Decisions\n\n## D2: Second decision (2026-12-29)\n\n"
            "- Verified by `python3 -m unittest`.\n",
        )
        self.write(
            tmp,
            ".agents/memorys/pitfalls.md",
            "# Pitfalls\n\n## PIT-1: Trap (2026-12-29)\n\n"
            "- Symptom: problem\n- Root cause: cause\n- Fix: fix\n"
            "- Verification: `python3 -m unittest`\n- Prevention: rule\n",
        )
        self.write(tmp, ".agents/memorys/backlog.md", "# Backlog\n\n- item\n")
        self.write(tmp, ".agents/memorys/history-archive.md", "# History Archive\n\nOld block.\n")
        self.write(
            tmp,
            ".agents/memorys/decisions/D0001-D0001.md",
            "# Decisions chunk\n\n## D1: First decision (2026-12-29)\n\n- Context.\n",
        )
        self.write(
            tmp,
            ".agents/memorys/decisions/INDEX.md",
            "# Decisions master index\n\n"
            "| D1 | First decision | [D0001-D0001.md](D0001-D0001.md) |\n"
            "| D2 | Second decision | [active](../decisions.md) |\n",
        )
        self.set_memory_lint(tmp, {"profile": "structured"})
        proc = self.run_cli(["--repo", tmp, "sync"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return os.path.join(tmp, ".agents", "targets.json")

    def check_findings(self, tmp):
        proc = self.run_cli(["--repo", tmp, "check", "--json"])
        self.assertIsNotNone(proc.stdout, proc.stderr)
        return proc.returncode, json.loads(proc.stdout)["findings"]

    def test_memory_lint_config_defaults_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, ".agents/targets.json", json.dumps({"schema": 3, "hosts": []}))
            cfg, _resolved, _legacy = load_targets_from_path(path)
            self.assertEqual(cfg.memory_lint.profile, "off")
            self.assertEqual(cfg.memory_lint.allow_ids, [])
            self.assertFalse(cfg.memory_lint.evidence_lint)
            self.assertEqual(cfg.memory_lint.max_status_bytes, 8000)
            self.assertEqual(cfg.memory_lint.max_file_bytes, 262144)
            self.assertEqual(cfg.memory_lint.max_chunk_entries, 64)

            self.write_json(
                path,
                {
                    "schema": 3,
                    "hosts": [],
                    "memory_lint": {
                        "profile": "structured",
                        "allow_ids": ["PIT-99", "D999"],
                        "evidence_lint": True,
                        "max_status_bytes": 1000,
                        "max_file_bytes": 2000,
                        "max_chunk_entries": 2,
                    },
                },
            )
            cfg, _resolved, _legacy = load_targets_from_path(path)
            spec = cfg.memory_lint
            self.assertEqual(spec.profile, "structured")
            self.assertEqual(spec.allow_ids, ["PIT-99", "D999"])
            self.assertTrue(spec.evidence_lint)
            self.assertEqual(spec.max_status_bytes, 1000)
            self.assertEqual(spec.max_file_bytes, 2000)
            self.assertEqual(spec.max_chunk_entries, 2)

            invalid = [
                [],
                "structured",
                {"profile": "unsupported"},
                {"profile": "structured", "extra": True},
                {"profile": "structured", "allow_ids": "PIT-1"},
                {"profile": "structured", "allow_ids": [1]},
                {"profile": "structured", "evidence_lint": "yes"},
                {"profile": "structured", "max_status_bytes": 0},
                {"profile": "structured", "max_file_bytes": -1},
                {"profile": "structured", "max_chunk_entries": True},
            ]
            for bad in invalid:
                with self.subTest(bad=bad):
                    self.write_json(path, {"schema": 3, "hosts": [], "memory_lint": bad})
                    with self.assertRaises(ConfigError):
                        load_targets_from_path(path)

    def test_structured_valid_memory_passes_and_default_is_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_structured_repo(tmp)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)
            memory_codes = [f["code"] for f in findings if f["code"].startswith("MEMORY_")]
            self.assertEqual(memory_codes, [])

        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init", "--memory", "markdown"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.write(
                tmp,
                ".agents/memorys/conventions.md",
                "# Conventions\n\n## C1: One\n\n## C1: Duplicate\n\nSee D999.\n",
            )
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)
            self.assertFalse(
                [f for f in findings if f["code"] in ("MEMORY_DUPLICATE_ID", "MEMORY_DANGLING_REFERENCE")]
            )

    def test_duplicate_ids_and_chunk_range_and_index_freshness(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_structured_repo(tmp)
            path = os.path.join(tmp, ".agents", "memorys", "conventions.md")
            original = self.read(path)
            self.write(
                tmp,
                ".agents/memorys/conventions.md",
                original + "\n## C1: Duplicate\n",
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1)
            self.assertIn("MEMORY_DUPLICATE_ID", [f["code"] for f in findings])
            self.write(tmp, ".agents/memorys/conventions.md", original)

            path = os.path.join(tmp, ".agents", "memorys", "pitfalls.md")
            original = self.read(path)
            self.write(
                tmp,
                ".agents/memorys/pitfalls.md",
                original + "\n## PIT-1: Duplicate\n",
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1)
            self.assertIn("MEMORY_DUPLICATE_ID", [f["code"] for f in findings])
            self.write(tmp, ".agents/memorys/pitfalls.md", original)

            path = os.path.join(tmp, ".agents", "memorys", "decisions.md")
            original = self.read(path)
            self.write(
                tmp,
                ".agents/memorys/decisions.md",
                original + "\n## D2: Duplicate\n",
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1)
            self.assertIn("MEMORY_DUPLICATE_ID", [f["code"] for f in findings])
            self.write(tmp, ".agents/memorys/decisions.md", original)

            chunk = ".agents/memorys/decisions/D0001-D0002.md"
            self.write(tmp, chunk, "# Chunk\n\n## D3: Out of range\n")
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1)
            self.assertIn("MEMORY_CHUNK_RANGE", [f["code"] for f in findings])
            os.unlink(os.path.join(tmp, *chunk.split("/")))

            index_path = os.path.join(tmp, ".agents", "memorys", "decisions", "INDEX.md")
            original_index = self.read(index_path)
            self.write(
                tmp,
                ".agents/memorys/decisions/INDEX.md",
                original_index.replace("| D1 |", "| D0 |"),
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1)
            self.assertIn("MEMORY_INDEX_STALE", [f["code"] for f in findings])
            os.unlink(index_path)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1)
            self.assertIn("MEMORY_INDEX_STALE", [f["code"] for f in findings])

    def test_citation_resolution_allowlist_size_bounds_and_evidence_lint(self):
        with tempfile.TemporaryDirectory() as tmp:
            targets_path = self.setup_structured_repo(tmp)
            status_path = os.path.join(tmp, ".agents", "memorys", "status.md")
            original_status = self.read(status_path)
            self.write(
                tmp,
                ".agents/memorys/status.md",
                original_status + "\nExternal references D999 C999 PIT-99.\n",
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1)
            dangling = [f for f in findings if f["code"] == "MEMORY_DANGLING_REFERENCE"]
            self.assertGreaterEqual(len(dangling), 3)

            self.set_memory_lint(
                tmp,
                {"profile": "structured", "allow_ids": ["D999", "C999", "PIT-99"]},
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)
            self.assertFalse([f for f in findings if f["code"] == "MEMORY_DANGLING_REFERENCE"])
            self.write(tmp, ".agents/memorys/status.md", original_status)

            self.set_memory_lint(
                tmp,
                {"profile": "structured", "max_status_bytes": 20},
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1)
            self.assertIn("MEMORY_SIZE_EXCEEDED", [f["code"] for f in findings])
            self.set_memory_lint(
                tmp,
                {
                    "profile": "structured",
                    "max_status_bytes": 100000,
                    "max_file_bytes": 100000,
                    "max_chunk_entries": 1,
                },
            )
            self.write(
                tmp,
                ".agents/memorys/decisions/D0001-D0001.md",
                "# Chunk\n\n## D1: First\n\n## D2: Second in chunk\n",
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1)
            self.assertIn("MEMORY_SIZE_EXCEEDED", [f["code"] for f in findings])
            self.write(
                tmp,
                ".agents/memorys/decisions/D0001-D0001.md",
                "# Decisions chunk\n\n## D1: First decision (2026-12-29)\n\n- Context.\n",
            )

            self.set_memory_lint(
                tmp,
                {"profile": "structured", "evidence_lint": True},
            )
            decisions_path = os.path.join(tmp, ".agents", "memorys", "decisions.md")
            original_decisions = self.read(decisions_path)
            self.write(
                tmp,
                ".agents/memorys/decisions.md",
                "# Decisions\n\n## D2: Second decision (2026-12-29)\n\n"
                "- This is verified by magic.\n",
            )
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1)
            self.assertIn("MEMORY_UNEVIDENCED_CLAIM", [f["code"] for f in findings])
            self.write(tmp, ".agents/memorys/decisions.md", original_decisions)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)

    def test_digest_latest_consistency_against_root_docs_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_structured_repo(tmp)
            agents_path = os.path.join(tmp, "AGENTS.md")
            original = self.read(agents_path)
            tampered = original.replace(
                "<!-- BEGIN:agents-memory -->\n", "<!-- BEGIN:agents-memory -->\nstale digest\n", 1
            )
            self.assertNotEqual(tampered, original)
            self.write(tmp, "AGENTS.md", tampered)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 1)
            self.assertIn("MEMORY_DIGEST_STALE", [f["code"] for f in findings])
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            rc, findings = self.check_findings(tmp)
            self.assertEqual(rc, 0, findings)


if __name__ == "__main__":
    unittest.main()
