# -*- coding: utf-8 -*-
"""Tests for the stdlib YAML-subset frontmatter parser."""

from __future__ import annotations

import unittest

from agents_kit.frontmatter import parse_frontmatter


class FrontmatterTest(unittest.TestCase):
    def test_block_scalar_and_nested_metadata(self):
        text = (
            "---\n"
            "name: demo\n"
            "description: >-\n"
            "  Use this skill when the user asks for\n"
            "  document workflows.\n"
            "metadata:\n"
            "  author: team\n"
            "  version: \"1.2\"\n"
            "allowed-tools: Bash(git:*) Read\n"
            "---\n\nBody\n"
        )
        meta, body = parse_frontmatter(text)
        self.assertEqual(meta["description"], "Use this skill when the user asks for document workflows.")
        self.assertEqual(meta["metadata"], {"author": "team", "version": "1.2"})
        self.assertEqual(meta["allowed-tools"], "Bash(git:*) Read")
        self.assertEqual(body.strip(), "Body")

    def test_inline_list_with_commas_in_quotes_and_literal_block(self):
        text = (
            "---\n"
            "paths: [\"src/**/*.rs\", \"tests/**/*.rs\"]\n"
            "notes: |\n"
            "  line one\n"
            "  line two\n"
            "read_only: false\n"
            "---\n"
            "Body\n"
        )
        meta, _ = parse_frontmatter(text)
        self.assertEqual(meta["paths"], ["src/**/*.rs", "tests/**/*.rs"])
        self.assertEqual(meta["notes"], "line one\nline two")
        self.assertFalse(meta["read_only"])

    def test_bom_closing_delimiters_and_quotings(self):
        text = (
            "\ufeff---\n"
            "name: \"true\"\n"
            "title: 'It''s'\n"
            "description: \"Say \\\"hi\\\"\"\n"
            "flag: true\n"
            "word: yes\n"
            "number: 007\n"
            "paths: [\"a,b\", 'c, d']\n"
            "meta: {\"a:b\": \"c:d\", k: v}\n"
            "---   \n"
            "Body\n"
        )
        meta, body = parse_frontmatter(text)
        self.assertEqual(meta["name"], "true")
        self.assertEqual(meta["title"], "It's")
        self.assertEqual(meta["description"], 'Say "hi"')
        self.assertIs(meta["flag"], True)
        self.assertEqual(meta["word"], "yes")
        self.assertEqual(meta["number"], "007")
        self.assertEqual(meta["paths"], ["a,b", "c, d"])
        self.assertEqual(meta["meta"], {"a:b": "c:d", "k": "v"})
        self.assertEqual(body, "Body")

        meta, body = parse_frontmatter("---\nname: x\n...\nBody\n")
        self.assertEqual(meta, {"name": "x"})
        self.assertEqual(body, "Body")
        meta, body = parse_frontmatter("\ufeffNo frontmatter\n")
        self.assertIsNone(meta)
        self.assertEqual(body, "No frontmatter\n")


if __name__ == "__main__":
    unittest.main()
