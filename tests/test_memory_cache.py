# -*- coding: utf-8 -*-
"""Tests for the optional reference memory hot-cache sidecar."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIDECAR = os.path.join(ROOT, "scripts", "agents", "memory-cache.py")


class MemoryCacheSidecarTest(unittest.TestCase):
    def run_sidecar(self, root, *args):
        env = dict(os.environ)
        env.pop("AGENTS_KIT_MEMORY_CACHE", None)
        return subprocess.run(
            [sys.executable, SIDECAR, "--root", root] + list(args),
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

    def write(self, root, rel, content, mode="w"):
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        kwargs = {"encoding": "utf-8"} if mode == "w" else {}
        with open(path, mode, **kwargs) as handle:
            handle.write(content)
        return path

    def json_run(self, root, *args, expected=0):
        proc = self.run_sidecar(root, "--json", *args)
        self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
        return proc, json.loads(proc.stdout)

    def test_index_search_context_status_stale_and_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            status_file = self.write(
                tmp,
                ".agents/memorys/status.md",
                "# Status\n\n## Cache\n\nCold Markdown is canonical. Hot cache uses SQLite FTS5.\n\n## CJK\n\n中文记忆：热缓存可以重建。\n",
            )
            decisions = self.write(
                tmp,
                ".agents/memorys/decisions.md",
                "# Decisions\n\n## Memory\n\nUse cold Markdown as the single source of truth.\n",
            )
            proc, data = self.json_run(tmp, "status")
            self.assertFalse(data["cache_exists"])
            self.assertTrue(data["stale"])
            self.assertEqual(data["source_count"], 2)
            proc, data = self.json_run(tmp, "search", "--query", "SQLite", expected=2)
            self.assertEqual(data["code"], "CACHE_MISSING")

            proc, data = self.json_run(tmp, "index")
            self.assertTrue(data["rebuilt"])
            self.assertEqual(data["source_count"], 2)
            self.assertGreaterEqual(data["chunk_count"], 3)
            self.assertTrue(data["trigram"] in (True, False))
            cache_path = data["cache_path"]

            proc, data = self.json_run(tmp, "status")
            self.assertTrue(data["cache_exists"])
            self.assertFalse(data["stale"])
            self.assertEqual(data["source_count"], 2)
            self.assertTrue(data["fts5"])

            proc, result = self.json_run(tmp, "search", "--query", "SQLite FTS5")
            self.assertFalse(result["stale"])
            self.assertEqual(len(result["results"]), 1)
            hit = result["results"][0]
            self.assertEqual(hit["path"], ".agents/memorys/status.md")
            self.assertEqual(hit["heading"], "Cache")
            self.assertGreaterEqual(hit["start_line"], 1)
            self.assertLessEqual(hit["start_line"], hit["end_line"])
            with open(status_file, "rb") as handle:
                self.assertEqual(hit["sha256"], hashlib.sha256(handle.read()).hexdigest())
            self.assertIn("SQLite FTS5", hit["excerpt"])

            proc, result = self.json_run(tmp, "search", "--query", "中文记忆")
            self.assertEqual(len(result["results"]), 1)
            self.assertEqual(result["results"][0]["path"], ".agents/memorys/status.md")

            proc, result = self.json_run(tmp, "search", "--query", "((unterminated")
            self.assertEqual(result["results"], [])

            proc, context = self.json_run(
                tmp, "context", "--path", ".agents/memorys/status.md", "--start", "1", "--end", "3"
            )
            self.assertEqual(context["path"], ".agents/memorys/status.md")
            self.assertEqual(context["start_line"], 1)
            self.assertEqual(context["end_line"], 3)
            self.assertIn("# Status", context["text"])
            self.assertIn("## Cache", context["text"])

            # Cold edit makes the cache stale; rebuild makes it fresh and drops removed files.
            with open(status_file, "a", encoding="utf-8") as handle:
                handle.write("\nAppended fresh token.\n")
            proc, data = self.json_run(tmp, "status")
            self.assertTrue(data["stale"])
            proc, result = self.json_run(tmp, "search", "--query", "SQLite")
            self.assertTrue(result["stale"])
            proc, data = self.json_run(tmp, "rebuild")
            self.assertEqual(data["source_count"], 2)
            os.unlink(decisions)
            proc, data = self.json_run(tmp, "rebuild")
            self.assertEqual(data["source_count"], 1)
            proc, result = self.json_run(tmp, "search", "--query", "single source")
            self.assertEqual(result["results"], [])

            # Corrupt cache reports an explicit error; rebuild recovers.
            with open(cache_path, "wb") as handle:
                handle.write(b"not-a-sqlite-database")
            proc, data = self.json_run(tmp, "search", "--query", "SQLite", expected=2)
            self.assertEqual(data["code"], "CACHE_CORRUPT")
            proc, data = self.json_run(tmp, "rebuild")
            self.assertTrue(data["rebuilt"])
            proc, result = self.json_run(tmp, "search", "--query", "SQLite")
            self.assertEqual(len(result["results"]), 1)

    def test_excludes_secrets_symlinks_binary_and_safe_propose(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside_dir:
            self.write(tmp, ".agents/memorys/status.md", "# Status\n\nSafe memory entry.\n")
            self.write(tmp, ".agents/mcp.local.json", '{"servers":{"x":{"env":{"TOKEN":"supersecretvalue123"}}}}\n')
            self.write(tmp, "notes/secret.md", "token = 'abcdefghijklmnopqrstuvwxyz123456'\n")
            self.write(tmp, "notes/binary.md", b"\x00\xff\xfe", mode="wb")
            outside = os.path.join(outside_dir, "outside.md")
            with open(outside, "w", encoding="utf-8") as handle:
                handle.write("OUTSIDE_SECRET_MARKER\n")
            if os.name != "nt":
                os.symlink(outside, os.path.join(tmp, "notes", "link.md")) if os.path.isdir(os.path.join(tmp, "notes")) else None
                os.makedirs(os.path.join(tmp, "notes"), exist_ok=True)
                link_path = os.path.join(tmp, "notes", "link.md")
                if not os.path.lexists(link_path):
                    os.symlink(outside, link_path)
            self.write(tmp, "notes/safe.md", "# Notes\n\nSafe project note about warm cache.\n")
            proc, data = self.json_run(tmp, "index", "--include", ".agents/memorys/**/*.md", "--include", "notes/**/*.md")
            self.assertEqual(data["source_count"], 2)
            warnings = "\n".join(data.get("warnings") or [])
            self.assertIn("secret-like", warnings)
            self.assertIn("binary", warnings)
            if os.name != "nt":
                self.assertIn("symlink", warnings)
            proc, result = self.json_run(tmp, "search", "--query", "OUTSIDE_SECRET_MARKER")
            self.assertEqual(result["results"], [])
            proc, result = self.json_run(tmp, "search", "--query", "supersecretvalue123")
            self.assertEqual(result["results"], [])
            proc, result = self.json_run(tmp, "search", "--query", "warm cache")
            self.assertEqual(len(result["results"]), 1)

            proc, error = self.json_run(tmp, "context", "--path", "../outside.md", expected=2)
            self.assertEqual(error["code"], "PATH_ESCAPE")
            if os.name != "nt":
                proc, error = self.json_run(tmp, "context", "--path", "notes/link.md", expected=2)
                self.assertEqual(error["code"], "SYMLINK_REJECTED")

            staging = os.path.join(tmp, "staging-out")
            before = sorted(os.listdir(os.path.join(tmp, ".agents", "memorys")))
            proc, data = self.json_run(
                tmp, "propose", "--staging-dir", staging,
                "--title", "Remember cold source", "--body", "Only approved facts enter cold Markdown.",
                "--evidence", ".agents/memorys/status.md:1-3",
            )
            self.assertTrue(data["written"])
            self.assertTrue(data["proposal_id"].startswith("mem-"))
            proposal_path = data["path"]
            with open(proposal_path, encoding="utf-8") as handle:
                proposal = json.load(handle)
            self.assertEqual(proposal["status"], "draft")
            self.assertEqual(proposal["target"], ".agents/memorys/decisions.md")
            self.assertEqual(proposal["evidence"], [".agents/memorys/status.md:1-3"])
            self.assertEqual(before, sorted(os.listdir(os.path.join(tmp, ".agents", "memorys"))))
            proc, again = self.json_run(
                tmp, "propose", "--staging-dir", staging,
                "--title", "Remember cold source", "--body", "Only approved facts enter cold Markdown.",
                "--evidence", ".agents/memorys/status.md:1-3",
            )
            self.assertFalse(again["written"])
            self.assertEqual(again["proposal_id"], data["proposal_id"])
            proc, error = self.json_run(tmp, "propose", "--staging-dir", staging, "--title", "bad", "--body", "x", "--target", "docs/x.md", expected=2)
            self.assertEqual(error["code"], "PROPOSE_TARGET_INVALID")
            proc, error = self.json_run(tmp, "context", "--path", ".agents/mcp.local.json", expected=2)
            self.assertEqual(error["code"], "FILE_EXCLUDED")

    def test_sidecar_is_standalone_and_not_imported_by_core(self):
        self.assertTrue(os.path.isfile(SIDECAR))
        with open(SIDECAR, encoding="utf-8") as handle:
            text = handle.read()
        self.assertNotIn("from agents_kit", text)
        self.assertNotIn("import agents_kit", text)
        for dirpath, _, filenames in os.walk(os.path.join(ROOT, "agents_kit")):
            for filename in filenames:
                if filename.endswith(".py"):
                    with open(os.path.join(dirpath, filename), encoding="utf-8") as handle:
                        source = handle.read()
                    self.assertNotIn("memory-cache", source, filename)
                    self.assertNotIn("memory_cache", source, filename)


if __name__ == "__main__":
    unittest.main()
