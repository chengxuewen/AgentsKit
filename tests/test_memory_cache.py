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
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tests._support import cli_env  # noqa: E402

SIDECAR = os.path.join(ROOT, "scripts", "agents", "memory-cache.py")


class MemoryCacheSidecarTest(unittest.TestCase):
    def run_sidecar(self, root, *args):
        return subprocess.run(
            [sys.executable, SIDECAR, "--root", root] + list(args),
            cwd=ROOT,
            env=cli_env(),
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
            proc, context = self.json_run(tmp, "context", "--path", "notes/safe.md")
            self.assertIn("Safe project note", context["text"])
            proc, error = self.json_run(tmp, "context", "--path", "other/not-included.md", expected=2)
            self.assertEqual(error["code"], "FILE_EXCLUDED")
            proc, error = self.json_run(
                tmp, "context", "--path", "notes/secret.md", "--include", "notes/**/*.md", expected=2
            )
            self.assertEqual(error["code"], "FILE_EXCLUDED")
            proc, context = self.json_run(
                tmp, "context", "--path", "notes/safe.md", "--include", "notes/**/*.md"
            )
            self.assertIn("Safe project note", context["text"])
            empty = self.write(tmp, ".agents/memorys/empty.md", "")
            proc, context = self.json_run(tmp, "context", "--path", ".agents/memorys/empty.md")
            self.assertEqual(context["text"], "")
            self.assertEqual(context["start_line"], 1)

            proc, error = self.json_run(
                tmp, "--cache-dir", ".agents/memorys", "index", expected=2
            )
            self.assertEqual(error["code"], "CACHE_PATH_FORBIDDEN")
            proc, error = self.json_run(
                tmp, "propose", "--staging-dir", ".agents/memorys",
                "--title", "Bad target", "--body", "x", expected=2,
            )
            self.assertEqual(error["code"], "STAGING_PATH_FORBIDDEN")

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

    def test_rejects_symlinked_cache_and_staging_ancestors(self):
        if os.name == "nt":
            self.skipTest("symlink assertion is POSIX-oriented")
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            self.write(tmp, ".agents/memorys/status.md", "# Status\n\nSafe memory entry.\n")
            try:
                os.symlink(outside, os.path.join(tmp, ".cache"))
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            proc, data = self.json_run(tmp, "index", expected=2)
            self.assertEqual(data["code"], "SYMLINK_REJECTED")
            self.assertFalse(os.path.exists(os.path.join(outside, "agents-kit")))

            staging_link = os.path.join(tmp, "staging-link")
            os.symlink(outside, staging_link)
            proc, data = self.json_run(
                tmp,
                "propose",
                "--staging-dir",
                "staging-link",
                "--title",
                "Symlink test",
                "--body",
                "Must not write outside.",
                expected=2,
            )
            self.assertEqual(data["code"], "SYMLINK_REJECTED")
            self.assertEqual(os.listdir(outside), [])

    def test_serve_mcp_tools_and_staging_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(
                tmp,
                ".agents/memorys/status.md",
                "# Status\n\n## Cache\n\nCold Markdown is canonical; MCP uses SQLite FTS5.\n",
            )
            before = sorted(os.listdir(os.path.join(tmp, ".agents", "memorys")))
            requests = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                 "params": {"name": "memory_search", "arguments": {"query": "SQLite FTS5"}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                 "params": {"name": "memory_status", "arguments": {}}},
                {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                 "params": {"name": "memory_propose",
                            "arguments": {"title": "MCP serve", "body": "Keep cold canonical.",
                                          "evidence": [".agents/memorys/status.md:1-3"]}}},
            ]
            payload = "\n".join(json.dumps(item) for item in requests) + "\n"
            proc = subprocess.run(
                [sys.executable, SIDECAR, "--root", tmp, "serve"],
                cwd=ROOT,
                input=payload,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            replies = {}
            for line in proc.stdout.splitlines():
                if line.strip():
                    msg = json.loads(line)
                    replies[msg.get("id")] = msg
            self.assertEqual(replies[1]["result"]["serverInfo"]["name"], "agents-kit-memory-cache")
            self.assertEqual(replies[1]["result"]["capabilities"], {"tools": {}})
            names = [tool["name"] for tool in replies[2]["result"]["tools"]]
            self.assertEqual(names, ["memory_search", "memory_get", "memory_status", "memory_propose"])
            search_payload = json.loads(replies[3]["result"]["content"][0]["text"])
            self.assertTrue(search_payload["ok"])
            self.assertEqual(search_payload["results"][0]["path"], ".agents/memorys/status.md")
            status_payload = json.loads(replies[4]["result"]["content"][0]["text"])
            self.assertTrue(status_payload["cache_exists"])
            self.assertFalse(status_payload["stale"])
            propose_payload = json.loads(replies[5]["result"]["content"][0]["text"])
            self.assertTrue(propose_payload["written"])
            self.assertEqual(propose_payload["status"], "draft")
            self.assertTrue(os.path.isfile(propose_payload["path"]))
            self.assertEqual(before, sorted(os.listdir(os.path.join(tmp, ".agents", "memorys"))))

    def test_serve_negative_paths_corrupt_recovery_and_strict_args(self):
        with tempfile.TemporaryDirectory() as tmp:
            status_file = self.write(
                tmp,
                ".agents/memorys/status.md",
                "# Status\n\n## Search\n\nSafe searchable token.\n",
            )
            self.write(tmp, "notes/secret.md", "token = 'abcdefghijklmnopqrstuvwxyz123456'\n")
            before = sorted(os.listdir(os.path.join(tmp, ".agents", "memorys")))
            requests = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2099-01-01", "capabilities": {}}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                 "params": {"name": "memory_get", "arguments": {"path": "notes/secret.md"}}},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                 "params": {"name": "memory_get", "arguments": {"path": ".agents/memorys/status.md", "start": 1, "end": 2}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                 "params": {"name": "memory_search", "arguments": {"query": "token", "limit": True}}},
                {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                 "params": {"name": "unknown_tool", "arguments": {}}},
                {"jsonrpc": "2.0", "id": 6, "method": "unknown/method", "params": {}},
                {"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                 "params": {"name": "memory_propose",
                            "arguments": {"title": "x", "body": "y", "evidence": [1]}}},
                {"jsonrpc": "2.0", "id": 8, "method": "tools/call",
                 "params": {"name": "memory_propose",
                            "arguments": {"title": "x", "body": "y", "target": "docs/escape.md"}}},
            ]
            lines = "\n".join(json.dumps(item) for item in requests)
            payload = "not json\n{}\n" + lines + "\n"
            proc = subprocess.run(
                [sys.executable, SIDECAR, "--root", tmp, "--json", "serve"],
                cwd=ROOT,
                input=payload,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            replies = []
            for line in proc.stdout.splitlines():
                if line.strip():
                    replies.append(json.loads(line))
            self.assertEqual(replies[0]["error"]["code"], -32700)
            self.assertEqual(replies[1]["error"]["code"], -32600)
            by_id = {msg.get("id"): msg for msg in replies[2:]}
            self.assertEqual(by_id[1]["result"]["protocolVersion"], "2024-11-05")
            get_bad = json.loads(by_id[2]["result"]["content"][0]["text"])
            self.assertFalse(get_bad["ok"])
            self.assertEqual(get_bad["code"], "FILE_EXCLUDED")
            get_ok = json.loads(by_id[3]["result"]["content"][0]["text"])
            self.assertTrue(get_ok["ok"])
            self.assertIn("# Status", get_ok["text"])
            limit_bad = json.loads(by_id[4]["result"]["content"][0]["text"])
            self.assertEqual(limit_bad["code"], "INVALID_ARGUMENT")
            unknown_tool = json.loads(by_id[5]["result"]["content"][0]["text"])
            self.assertEqual(unknown_tool["code"], "TOOL_UNKNOWN")
            self.assertEqual(by_id[6]["error"]["code"], -32601)
            evidence_bad = json.loads(by_id[7]["result"]["content"][0]["text"])
            self.assertEqual(evidence_bad["code"], "INVALID_ARGUMENT")
            target_bad = json.loads(by_id[8]["result"]["content"][0]["text"])
            self.assertEqual(target_bad["code"], "PROPOSE_TARGET_INVALID")
            self.assertEqual(before, sorted(os.listdir(os.path.join(tmp, ".agents", "memorys"))))

            # Corrupt disposable cache is rebuilt transparently by serve search.
            import sqlite3

            self.json_run(tmp, "index")
            cache_path = os.path.join(tmp, ".cache", "agents-kit", "memory", "memory.sqlite")
            with open(cache_path, "wb") as handle:
                handle.write(b"corrupt")
            proc = subprocess.run(
                [sys.executable, SIDECAR, "--root", tmp, "serve"],
                cwd=ROOT,
                input=json.dumps({
                    "jsonrpc": "2.0", "id": 9, "method": "tools/call",
                    "params": {"name": "memory_search", "arguments": {"query": "searchable token"}},
                }) + "\n",
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            reply = json.loads(proc.stdout.splitlines()[0])
            search_data = json.loads(reply["result"]["content"][0]["text"])
            self.assertTrue(search_data["ok"])
            self.assertTrue(search_data["rebuilt"])
            self.assertEqual(search_data["results"][0]["path"], ".agents/memorys/status.md")
            self.assertTrue(os.path.isfile(status_file))

            # Intact meta but missing chunk table is also detected and rebuilt.
            conn = sqlite3.connect(cache_path)
            conn.execute("DROP TABLE chunks")
            conn.commit()
            conn.close()
            proc = subprocess.run(
                [sys.executable, SIDECAR, "--root", tmp, "serve"],
                cwd=ROOT,
                input=json.dumps({
                    "jsonrpc": "2.0", "id": 10, "method": "tools/call",
                    "params": {"name": "memory_search", "arguments": {"query": "searchable token"}},
                }) + "\n",
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            search_data = json.loads(json.loads(proc.stdout.splitlines()[0])["result"]["content"][0]["text"])
            self.assertTrue(search_data["ok"])
            self.assertTrue(search_data["rebuilt"])

            # Malformed UTF-8 and lone-surrogate inputs do not crash serve.
            bad_input = (
                b"\xff\xfe\n"
                + json.dumps({"jsonrpc": "2.0", "id": 11, "method": "ping"}).encode("utf-8")
                + b"\n"
                + json.dumps({
                    "jsonrpc": "2.0", "id": 12, "method": "tools/call",
                    "params": {"name": "memory_propose", "arguments": {"title": "\ud800", "body": "x"}},
                }).encode("utf-8")
                + b"\n"
            )
            proc = subprocess.run(
                [sys.executable, SIDECAR, "--root", tmp, "serve"],
                cwd=ROOT,
                input=bad_input,
                capture_output=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", errors="replace"))
            replies = [json.loads(line) for line in proc.stdout.decode("utf-8").splitlines() if line.strip()]
            self.assertEqual(replies[0]["error"]["code"], -32700)
            self.assertEqual(replies[1]["id"], 11)
            self.assertIsNone(replies[1].get("error"))
            self.assertEqual(replies[2]["id"], 12)

    def test_serve_rejects_exact_over_limit_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, ".agents/memorys/status.md", "# Status\n\nBoundary test.\n")
            max_bytes = 1024 * 1024
            payload = b" " * max_bytes + b"\n" + b'{"jsonrpc":"2.0","id":1,"method":"ping"}\n'
            proc = subprocess.run(
                [sys.executable, SIDECAR, "--root", tmp, "serve"],
                cwd=ROOT,
                input=payload,
                capture_output=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", errors="replace"))
            replies = [json.loads(line) for line in proc.stdout.decode("utf-8").splitlines() if line.strip()]
            self.assertEqual(len(replies), 2)
            self.assertEqual(replies[0]["error"]["code"], -32600)
            self.assertIn("maximum message size", replies[0]["error"]["message"])
            self.assertEqual(replies[1]["id"], 1)
            self.assertIsNone(replies[1].get("error"))

    def test_stale_rebuild_lock_is_reclaimed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, ".agents/memorys/status.md", "# Status\n\nRecover stale lock.\n")
            cache_dir = os.path.join(tmp, ".cache", "agents-kit", "memory")
            os.makedirs(cache_dir, exist_ok=True)
            lock_path = os.path.join(cache_dir, "memory.sqlite.lock")
            with open(lock_path, "w", encoding="ascii") as handle:
                handle.write("pid=999999999\n")
            os.utime(lock_path, (1, 1))
            proc, data = self.json_run(tmp, "index")
            self.assertTrue(data["rebuilt"])
            self.assertFalse(os.path.exists(lock_path))

    def test_served_memory_get_uses_cached_includes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, "docs/guide.md", "# Guide\n\nIndexed design guidance token.\n")
            proc, data = self.json_run(tmp, "index", "--include", "docs/**/*.md")
            self.assertTrue(data["rebuilt"])
            requests = [
                {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                 "params": {"name": "memory_search", "arguments": {"query": "Indexed design guidance"}}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                 "params": {"name": "memory_get", "arguments": {"path": "docs/guide.md"}}},
            ]
            proc = subprocess.run(
                [sys.executable, SIDECAR, "--root", tmp, "serve"],
                cwd=ROOT,
                input="\n".join(json.dumps(item) for item in requests) + "\n",
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            replies = {json.loads(line)["id"]: json.loads(line) for line in proc.stdout.splitlines() if line.strip()}
            search_data = json.loads(replies[1]["result"]["content"][0]["text"])
            self.assertTrue(search_data["ok"])
            self.assertEqual(search_data["results"][0]["path"], "docs/guide.md")
            get_data = json.loads(replies[2]["result"]["content"][0]["text"])
            self.assertTrue(get_data["ok"])
            self.assertIn("Indexed design guidance token", get_data["text"])

    def test_sidecar_is_standalone_and_not_imported_by_core(self):
        self.assertTrue(os.path.isfile(SIDECAR))
        with open(SIDECAR, encoding="utf-8") as handle:
            text = handle.read()
        self.assertNotIn("from agents_kit", text)
        self.assertNotIn("import agents_kit", text)
        template = os.path.join(ROOT, "templates", "memory-cache.py.tmpl")
        self.assertTrue(os.path.isfile(template))
        with open(SIDECAR, "rb") as handle:
            sidecar_bytes = handle.read()
        with open(template, "rb") as handle:
            self.assertEqual(handle.read(), sidecar_bytes)
        for dirpath, _, filenames in os.walk(os.path.join(ROOT, "agents_kit")):
            for filename in filenames:
                if filename.endswith(".py"):
                    with open(os.path.join(dirpath, filename), encoding="utf-8") as handle:
                        source = handle.read()
                    self.assertNotIn("import sqlite3", source, filename)
                    self.assertNotIn("from sqlite3", source, filename)
                    self.assertNotIn("import memory_cache", source, filename)
                    self.assertNotIn("from memory_cache", source, filename)
                    self.assertNotIn("import memory-cache", source, filename)


if __name__ == "__main__":
    unittest.main()
