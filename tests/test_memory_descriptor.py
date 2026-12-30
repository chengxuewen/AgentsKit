# -*- coding: utf-8 -*-
"""Descriptor/resolver and recursive mirror contract tests."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agents_kit.memory import (  # noqa: E402
    BASIC_MEMORY_READ_ONLY_TOOLS,
    BASIC_MEMORY_VERSION,
    memory_descriptor,
    memory_descriptor_json,
    memory_generated_files,
    parse_memory_config,
    prune_memory_cache,
)
from agents_kit.model import MemorySpec  # noqa: E402
from agents_kit.render_docs import render_memory_section  # noqa: E402


class MemoryDescriptorTest(unittest.TestCase):
    def test_descriptor_default_custom_and_unsupported_backends(self):
        spec = parse_memory_config("basic-memory", present=True)
        data = memory_descriptor(spec)
        self.assertTrue(data["supported"])
        self.assertTrue(data["mcp_enabled"])
        self.assertEqual(data["server_name"], "local-memory-basic-memory")
        self.assertEqual(data["registry_alias"], "local-memory-basic-memory")
        self.assertEqual(data["version"], BASIC_MEMORY_VERSION)
        self.assertEqual(tuple(data["read_only_tools"]), BASIC_MEMORY_READ_ONLY_TOOLS)
        self.assertEqual(len(data["read_only_tools"]), 11)
        self.assertIn("memory-index", data["refresh_command"])
        parsed = json.loads(memory_descriptor_json(spec))
        self.assertEqual(parsed["backend"], "basic-memory")

        custom = MemorySpec(
            backend="basic-memory",
            digest="tiny",
            workspace=".cache/agents-kit/memory/custom",
            mcp_server="custom-memory",
            configured=True,
        )
        cdata = memory_descriptor(custom)
        self.assertEqual(cdata["server_name"], "custom-memory")
        self.assertEqual(cdata["registry_alias"], "local-memory-basic-memory")

        for backend in ("markdown", "none"):
            d = memory_descriptor(parse_memory_config(backend, present=True))
            self.assertTrue(d["supported"])
            self.assertFalse(d["mcp_enabled"])
            self.assertEqual(d["server_name"], "")

        for backend in ("reme", "sqlite-fts5"):
            d = memory_descriptor(parse_memory_config(backend, present=True))
            self.assertFalse(d["supported"])
            self.assertEqual(d["tier"], "unsupported")
            self.assertTrue(d["reason"])
            self.assertEqual(d["read_only_tools"], [])

        self.assertFalse(memory_descriptor(MemorySpec())["mcp_enabled"])

    def test_render_marker_direct_write_wording_en_and_zh(self):
        spec = parse_memory_config("basic-memory", present=True)
        en = render_memory_section([], "en", memory=spec)
        zh = render_memory_section([], "zh-CN", memory=spec)
        self.assertIn("directly to `.agents/memorys/*.md`", en)
        self.assertIn("append-only", en)
        self.assertIn("secret precheck", en)
        self.assertIn("agents sync", en)
        self.assertIn("memory-index", en)
        self.assertNotIn("Propose durable memory", en)
        self.assertIn("直接受控写入", zh)
        self.assertNotIn("先提案", zh)
        self.assertLessEqual(len(en.encode("utf-8")), 800)


class RecursiveMirrorTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = self._tmp.name
        self.source = os.path.join(self.repo, ".agents")
        self.memory_dir = os.path.join(self.source, "memorys")
        os.makedirs(os.path.join(self.memory_dir, "decisions"))
        self.spec = MemorySpec(
            backend="basic-memory",
            digest="tiny",
            workspace=".cache/agents-kit/memory/basic-memory",
            mcp_server="local-memory-basic-memory",
            configured=True,
        )

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.repo, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def test_recursive_create_update_prune_and_relative_paths(self):
        self.write(".agents/memorys/status.md", "# Status\n")
        self.write(".agents/memorys/decisions/INDEX.md", "# Index\n\n- D1\n")
        self.write(".agents/memorys/decisions/D0001-D0001.md", "# Decisions\n\n## D1\n\nKeep A.\n")
        files = memory_generated_files(self.repo, self.source, self.spec)
        rels = sorted(item.path for item in files)
        self.assertEqual(
            rels,
            [
                ".cache/agents-kit/memory/basic-memory/notes/decisions/D0001-D0001.md",
                ".cache/agents-kit/memory/basic-memory/notes/decisions/INDEX.md",
                ".cache/agents-kit/memory/basic-memory/notes/status.md",
            ],
        )
        by_path = {item.path: item.content for item in files}
        self.assertIn(b"Keep A.", by_path[rels[0]])

        # Materialize then remove one nested file and prune by relative path.
        for item in files:
            full = os.path.join(self.repo, *item.path.split("/"))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "wb") as handle:
                handle.write(item.content)
        os.unlink(os.path.join(self.memory_dir, "decisions", "D0001-D0001.md"))
        files = memory_generated_files(self.repo, self.source, self.spec)
        removed = prune_memory_cache(
            self.repo, self.spec, [item.path for item in files], dry_run=True
        )
        self.assertEqual(
            removed,
            [".cache/agents-kit/memory/basic-memory/notes/decisions/D0001-D0001.md"],
        )
        removed = prune_memory_cache(self.repo, self.spec, [item.path for item in files])
        self.assertEqual(
            removed,
            [".cache/agents-kit/memory/basic-memory/notes/decisions/D0001-D0001.md"],
        )
        self.assertFalse(
            os.path.exists(
                os.path.join(
                    self.repo,
                    ".cache/agents-kit/memory/basic-memory/notes/decisions/D0001-D0001.md",
                )
            )
        )

    def test_secret_skipped_and_nested_symlink_rejected(self):
        self.write(".agents/memorys/status.md", "# Status\n")
        self.write(".agents/memorys/decisions/secret.md", "token = 'abcdefghijklmnopqrstuvwxyz123456'\n")
        files = memory_generated_files(self.repo, self.source, self.spec)
        self.assertEqual(
            [item.path for item in files],
            [".cache/agents-kit/memory/basic-memory/notes/status.md"],
        )
        if os.name != "nt":
            outside_dir = tempfile.mkdtemp()
            try:
                outside = os.path.join(outside_dir, "outside.md")
                with open(outside, "w", encoding="utf-8") as handle:
                    handle.write("# Outside\n")
                os.symlink(outside, os.path.join(self.memory_dir, "decisions", "link.md"))
                os.symlink(outside_dir, os.path.join(self.memory_dir, "escape"))
                files = memory_generated_files(self.repo, self.source, self.spec)
                self.assertEqual(
                    [item.path for item in files],
                    [".cache/agents-kit/memory/basic-memory/notes/status.md"],
                )
            finally:
                import shutil

                shutil.rmtree(outside_dir)


if __name__ == "__main__":
    unittest.main()
