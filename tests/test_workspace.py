# -*- coding: utf-8 -*-
"""Tests for explicit multi-workspace manifest operations."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = ROOT
MEMORY_FILES = ("status.md", "conventions.md", "decisions.md", "pitfalls.md", "backlog.md")


class WorkspaceTest(unittest.TestCase):
    def run_cli(self, args, env_extra=None):
        env = dict(os.environ)
        env["PYTHONPATH"] = SRC + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env.pop("AGENTS_KIT_DEV", None)
        env.pop("AGENTS_KIT_BIN", None)
        env.pop("AGENTS_KIT_FORBID_DEV", None)
        if env_extra:
            env.update(env_extra)
        return subprocess.run(
            [sys.executable, "-m", "agents_kit"] + list(args),
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

    def read_json(self, path):
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)

    def write_json(self, path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")

    def write(self, root, rel, content):
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        return path

    def read_text(self, path):
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def write_memory(self, member_root, label):
        for name in MEMORY_FILES:
            self.write(
                member_root,
                ".agents/memorys/" + name,
                "# %s %s\n\n%s memory for %s.\n" % (name[:-3], label, label, label),
            )

    def init_root(self, tmp, hosts="opencode,project,codebuddy"):
        proc = self.run_cli(["--repo", tmp, "init", "--hosts", hosts])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc = self.run_cli(["--repo", tmp, "packs", "install", "minimal"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def manifest(self, tmp, members):
        self.write_json(os.path.join(tmp, ".agents", "workspace.json"), {"schema": 1, "members": members})

    def test_workspace_list_validate_aggregate_memory_and_sync(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp)
            child = os.path.join(tmp, "3rdparty", "MediaServo")
            deck = os.path.join(child, "deck")
            os.makedirs(os.path.join(child, ".agents"), exist_ok=True)
            os.makedirs(os.path.join(deck, ".agents"), exist_ok=True)
            self.write(
                child,
                ".agents/rules/common/security.md",
                "# Child Security\n\nChild-specific security rule.\n",
            )
            self.write(
                deck,
                ".agents/rules/common/security.md",
                "# Deck Security\n\nDeck-specific security rule.\n",
            )
            self.write(
                child,
                ".agents/skills/repo-audit/SKILL.md",
                "---\nname: repo-audit\ndescription: \"Child repo audit override.\"\n---\n\n# Child Repo Audit\n\nChild skill body.\n",
            )
            self.write(
                deck,
                ".agents/skills/repo-audit/SKILL.md",
                "---\nname: repo-audit\ndescription: \"Deck repo audit override.\"\n---\n\n# Deck Repo Audit\n\nDeck skill body.\n",
            )
            self.write(
                deck,
                ".agents/agents/custom-role.md",
                "---\nname: custom-role\ndescription: Deck custom read-only role\nmode: subagent\nread_only: true\n"
                "tools: [read, write, shell]\nskills: [repo-audit]\nmodel: inherit\n---\n\n# Custom Role\n\nRead only.\n",
            )
            self.write_memory(child, "child")
            self.write_memory(deck, "deck")
            self.manifest(
                tmp,
                [
                    {"id": "ms_rtc", "path": ".", "parent": None, "inherit": []},
                    {
                        "id": "mediaservo",
                        "path": "3rdparty/MediaServo",
                        "parent": "ms_rtc",
                        "inherit": ["mcp", "rules", "skills", "agents", "teams"],
                    },
                    {
                        "id": "deck",
                        "path": "3rdparty/MediaServo/deck",
                        "parent": "mediaservo",
                        "inherit": ["rules", "skills", "agents", "teams"],
                    },
                ],
            )
            child_before = sorted(
                os.path.relpath(os.path.join(dirpath, name), child)
                for dirpath, _, names in os.walk(child)
                for name in names
            )
            # Normal single-project sync stays root-only and ignores workspace children.
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            generated_security = self.read_text(os.path.join(tmp, ".codebuddy", "rules", "common", "security.mdc"))
            self.assertIn("# Security (common)", generated_security)
            self.assertNotIn("Deck-specific", generated_security)
            # List/list JSON + memory read-only ancestor summaries.
            proc = self.run_cli(["--repo", tmp, "workspace", "list", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            listing = json.loads(proc.stdout)
            self.assertEqual(listing["root_id"], "ms_rtc")
            by_id = {m["id"]: m for m in listing["members"]}
            self.assertEqual(by_id["deck"]["depth"], 2)
            self.assertEqual(by_id["deck"]["ancestors"], ["ms_rtc", "mediaservo"])
            self.assertFalse(by_id["mediaservo"]["has_targets"])
            self.assertEqual(
                by_id["deck"]["resolved"]["rules"]["origins"],
                ["ms_rtc", "deck"],
            )
            self.assertEqual(by_id["deck"]["resolved"]["mcp"]["origins"], [])
            self.assertIn("ms_rtc", by_id["mediaservo"]["resolved"]["rules"]["origins"])
            memory = by_id["deck"]["memory"]
            self.assertTrue(memory["local"]["writable"])
            self.assertEqual([a["id"] for a in memory["ancestors"]], ["ms_rtc", "mediaservo"])
            self.assertTrue(all(a["read_only"] for a in memory["ancestors"]))
            self.assertIn("child memory for child", memory["ancestors"][1]["files"]["status.md"])
            proc = self.run_cli(["--repo", tmp, "workspace", "list", "--json", "--node", "deck"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual([m["id"] for m in json.loads(proc.stdout)["members"]], ["deck"])
            # Validate reports shadow warnings (deeper wins) but stays valid.
            proc = self.run_cli(["--repo", tmp, "workspace", "validate", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            validated = json.loads(proc.stdout)
            self.assertTrue(validated["valid"])
            self.assertEqual(validated["origins"]["rules/common/security.md"], "deck")
            self.assertEqual(validated["origins"]["skills/repo-audit/SKILL.md"], "deck")
            self.assertIn("WORKSPACE_SHADOWED", [f["code"] for f in validated["findings"]])
            self.assertNotIn("WORKSPACE_CONFLICT", [f["code"] for f in validated["findings"]])
            # Workspace sync aggregates all members into root generated layer; children stay untouched.
            proc = self.run_cli(["--repo", tmp, "workspace", "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("wrote .mcp.json", proc.stdout)
            deck_rule = self.read_text(os.path.join(tmp, ".codebuddy", "rules", "common", "security.mdc"))
            self.assertIn("Deck-specific", deck_rule)
            deck_skill = self.read_text(os.path.join(tmp, ".codebuddy", "skills", "repo-audit", "SKILL.md"))
            self.assertIn("Deck Repo Audit", deck_skill)
            role = self.read_text(os.path.join(tmp, ".codebuddy", "agents", "custom-role.md"))
            tools_line = role.split("tools:", 1)[1].split("\n", 1)[0]
            self.assertNotIn("write", tools_line)
            self.assertNotIn("shell", tools_line)
            self.assertIn("permission:", role)
            self.assertTrue(os.path.isfile(os.path.join(tmp, ".opencode", "agents", "custom-role.md")))
            self.assertFalse(os.path.exists(os.path.join(child, ".opencode")))
            child_after = sorted(
                os.path.relpath(os.path.join(dirpath, name), child)
                for dirpath, _, names in os.walk(child)
                for name in names
            )
            self.assertEqual(child_before, child_after)
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            checked = json.loads(proc.stdout)
            self.assertTrue(checked["ok"])
            self.assertEqual(checked["errors"], 0)
            self.assertGreaterEqual(checked["warnings"], 1)
            self.assertIn("WORKSPACE_SHADOWED", [f["code"] for f in checked["findings"]])
            self.assertIn("deck", checked["memory"])

    def test_workspace_manifest_validation_and_cycle_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            proc = self.run_cli(["--repo", tmp, "workspace", "validate"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("workspace manifest not found", proc.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, ".agents/workspace.json", "{invalid")
            proc = self.run_cli(["--repo", tmp, "workspace", "validate"])
            self.assertEqual(proc.returncode, 2)
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "a", ".agents"))
            os.makedirs(os.path.join(tmp, "b", ".agents"))
            os.makedirs(os.path.join(tmp, ".agents"))
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "a", "path": "a", "parent": "b", "inherit": ["rules"]},
                    {"id": "b", "path": "b", "parent": "a", "inherit": ["rules"]},
                ],
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "validate", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("WORKSPACE_CYCLE", codes)
            proc = self.run_cli(["--repo", tmp, "workspace", "list", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "workspace", "sync"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("workspace validation failed", proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".mcp.json")))
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "escape", "path": "../outside", "parent": "root", "inherit": []},
                ],
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "validate", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("WORKSPACE_PATH_ESCAPE", codes)
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "root", "path": "dup", "parent": "root", "inherit": []},
                    {"id": "missing", "path": "missing-dir", "parent": "root", "inherit": []},
                ],
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "validate", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("WORKSPACE_DUPLICATE_ID", codes)
            self.assertIn("WORKSPACE_MEMBER_MISSING", codes)
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            members = [{"id": "n0", "path": ".", "parent": None, "inherit": []}]
            parent = "n0"
            path = "."
            for depth in range(1, 19):
                path = ("n%d" % depth) if path == "." else path + "/n%d" % depth
                os.makedirs(os.path.join(tmp, *path.split("/"), ".agents"))
                members.append({"id": "n%d" % depth, "path": path, "parent": parent, "inherit": ["rules"]})
                parent = "n%d" % depth
            self.manifest(tmp, members)
            proc = self.run_cli(["--repo", tmp, "workspace", "validate", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("WORKSPACE_DEPTH_EXCEEDED", codes)

    def test_workspace_conflicts_block_sync_without_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp)
            # Produce an initial generated layer to verify fail-closed leaves it untouched.
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            before_mcp = self.read_text(os.path.join(tmp, ".mcp.json"))
            for child in ("child-a", "child-b"):
                self.write(child and os.path.join(tmp, child) or tmp, ".agents/rules/common/conflict.md", "# %s\n\nDifferent %s.\n" % (child, child))
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "a", "path": "child-a", "parent": "root", "inherit": ["rules"]},
                    {"id": "b", "path": "child-b", "parent": "root", "inherit": ["rules"]},
                ],
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "validate", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("WORKSPACE_CONFLICT", codes)
            proc = self.run_cli(["--repo", tmp, "workspace", "sync"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("workspace validation failed", proc.stderr)
            self.assertEqual(before_mcp, self.read_text(os.path.join(tmp, ".mcp.json")))

    def test_workspace_root_mcp_override_node_scope_and_symlink_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp, hosts="opencode,project")
            # Root mcp override disables local-serena; child adds a custom server and enables it.
            self.write_json(
                os.path.join(tmp, ".agents", "mcp.json"),
                {
                    "schema": 2,
                    "launcher": "scripts/agents/mcp-launch.sh",
                    "servers": {
                        "local-codegraph": {"enabled": True},
                        "local-playwright": {"enabled": False},
                        "local-serena": {"enabled": False},
                        "local-mcap": {"enabled": False},
                    },
                },
            )
            self.write_json(
                os.path.join(tmp, "child", ".agents", "mcp.json"),
                {
                    "schema": 2,
                    "launcher": "scripts/agents/mcp-launch.sh",
                    "servers": {
                        "local-serena": {"enabled": True},
                        "child-custom": {"enabled": True, "type": "stdio", "command": "child-mcp"},
                    },
                },
            )
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "child", "path": "child", "parent": "root", "inherit": ["mcp"]},
                ],
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            generated = self.read_json(os.path.join(tmp, ".mcp.json"))
            names = set(generated["mcpServers"].keys())
            self.assertIn("local-codegraph", names)
            self.assertIn("child-custom", names)
            self.assertNotIn("local-serena", names)
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            # Node-scoped check ignores root generated-layer drift and only reports that member.
            tampered = self.read_json(os.path.join(tmp, ".mcp.json"))
            tampered["mcpServers"]["local-codegraph"]["args"] = ["tampered"]
            self.write_json(os.path.join(tmp, ".mcp.json"), tampered)
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            self.assertIn("MCP_DRIFT", [f["code"] for f in json.loads(proc.stdout)["findings"]])
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json", "--node", "child"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["node"], "child")
            self.assertEqual(list(data["memory"].keys()), ["child"])
            proc = self.run_cli(["--repo", tmp, "workspace", "sync", "--node", "child"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("only renders the root generated layer", proc.stderr)
            proc = self.run_cli(["--repo", tmp, "workspace", "list", "--node", "missing"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("workspace member not found", proc.stderr)
            # Symlink delivery is rejected for aggregated workspace sources.
            self.write_json(
                os.path.join(tmp, ".agents", "targets.json"),
                {
                    "schema": 3,
                    "kit_version": "0.1.0",
                    "hosts": [
                        {
                            "label": "codebuddy",
                            "kind": "codebuddy",
                            "enabled": True,
                            "delivery": {"skills": "symlink"},
                        }
                    ],
                },
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "sync"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("does not support symlink delivery", proc.stderr)


if __name__ == "__main__":
    unittest.main()
