# -*- coding: utf-8 -*-
"""Tests for explicit multi-workspace manifest operations."""

from __future__ import annotations

import hashlib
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

    def file_sha(self, path):
        with open(path, "rb") as handle:
            return hashlib.sha256(handle.read()).hexdigest()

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
            generated_security = self.read_text(os.path.join(tmp, ".codebuddy", "rules", "common", "security.md"))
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
            self.assertNotIn("wrote .mcp.json", proc.stdout)
            self.assertIn("wrote .codebuddy/rules/common/security.md", proc.stdout)
            deck_rule = self.read_text(os.path.join(tmp, ".codebuddy", "rules", "common", "security.md"))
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

    def test_workspace_init_dry_run_existing_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "workspace", "init"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn(".agents", proc.stderr)
            os.makedirs(os.path.join(tmp, ".agents"))
            proc = self.run_cli(["--repo", tmp, "workspace", "init", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["dry_run"])
            self.assertEqual(data["manifest"], ".agents/workspace.json")
            self.assertEqual(data["members"][0]["path"], ".")
            self.assertEqual(data["written"], [".agents/workspace.json"])
            manifest_path = os.path.join(tmp, ".agents", "workspace.json")
            self.assertFalse(os.path.exists(manifest_path))
            proc = self.run_cli(["--repo", tmp, "workspace", "init", "--dry-run"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("would write .agents/workspace.json", proc.stdout)
            self.assertIn("workspace manifest ready", proc.stdout)
            proc = self.run_cli(["--repo", tmp, "workspace", "init", "--id", "main"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("wrote .agents/workspace.json", proc.stdout)
            manifest = self.read_json(manifest_path)
            self.assertEqual(manifest["schema"], 1)
            self.assertEqual(
                manifest["members"],
                [{"id": "main", "path": ".", "parent": None, "inherit": []}],
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "validate", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(json.loads(proc.stdout)["valid"])
            before = self.read_text(manifest_path)
            proc = self.run_cli(["--repo", tmp, "workspace", "init"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("already exists", proc.stderr)
            self.assertEqual(before, self.read_text(manifest_path))
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            proc = self.run_cli(["--repo", tmp, "workspace", "init", "--id", "../bad"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("workspace member id is invalid", proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "workspace.json")))
            proc = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "workspace", "init", "--dry-run"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("将写入 .agents/workspace.json", proc.stdout)
            self.assertIn("工作区清单已就绪", proc.stdout)

    def test_workspace_adopt_discovery_write_idempotent_and_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp)
            for rel in (
                "3rdparty/MediaServo",
                "3rdparty/MediaServo/deck",
                "a/child",
                "b/child",
                ".cache/ignored",
            ):
                os.makedirs(os.path.join(tmp, *rel.split("/"), ".agents"), exist_ok=True)
            self.write(
                os.path.join(tmp, "3rdparty", "MediaServo", "deck"),
                ".agents/rules/common/deck.md",
                "# Deck Rule\n\nDeck-specific rule.\n",
            )
            manifest_path = os.path.join(tmp, ".agents", "workspace.json")
            proc = self.run_cli(["--repo", tmp, "workspace", "adopt", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["manifest_present"])
            self.assertTrue(data["migratable"])
            self.assertTrue(data["valid"])
            self.assertEqual(data["would_write"], [".agents/workspace.json"])
            self.assertEqual(data["written"], [])
            by_path = {item["path"]: item for item in data["members"]}
            self.assertEqual(
                set(by_path.keys()),
                {".", "3rdparty/MediaServo", "3rdparty/MediaServo/deck", "a/child", "b/child"},
            )
            root_id = by_path["."]["id"]
            self.assertEqual(by_path["3rdparty/MediaServo"]["parent"], root_id)
            self.assertEqual(
                by_path["3rdparty/MediaServo/deck"]["parent"],
                by_path["3rdparty/MediaServo"]["id"],
            )
            self.assertEqual(
                by_path["3rdparty/MediaServo"]["inherit"],
                ["mcp", "rules", "skills", "agents", "teams"],
            )
            self.assertEqual(
                sorted([by_path["a/child"]["id"], by_path["b/child"]["id"]]),
                ["child", "child-2"],
            )
            self.assertFalse(os.path.exists(manifest_path))

            proc = self.run_cli(["--repo", tmp, "workspace", "adopt", "--write", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["manifest_present"])
            self.assertFalse(data["migratable"])
            self.assertEqual(data["written"], [".agents/workspace.json"])
            self.assertEqual(data["would_write"], [])
            manifest = self.read_json(manifest_path)
            self.assertEqual(manifest["schema"], 1)
            self.assertEqual(len(manifest["members"]), 5)
            self.assertEqual(manifest["members"][0]["inherit"], [])
            proc = self.run_cli(["--repo", tmp, "workspace", "validate", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            validated = json.loads(proc.stdout)
            self.assertTrue(validated["valid"])
            self.assertEqual(validated["origins"].get("rules/common/deck.md"), "deck")
            proc = self.run_cli(["--repo", tmp, "workspace", "list"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("deck path=3rdparty/MediaServo/deck", proc.stdout)

            before = self.read_text(manifest_path)
            proc = self.run_cli(["--repo", tmp, "workspace", "adopt", "--write"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("manifest: present (valid=yes)", proc.stdout)
            self.assertIn("no workspace manifest changes", proc.stdout)
            self.assertEqual(before, self.read_text(manifest_path))

        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp)
            os.makedirs(os.path.join(tmp, "child", ".agents"))
            proc = self.run_cli(
                ["--repo", tmp, "workspace", "adopt", "--inherit", "none", "--write", "--json"]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            manifest = self.read_json(os.path.join(tmp, ".agents", "workspace.json"))
            self.assertEqual(manifest["members"][1]["inherit"], [])

        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp)
            proc = self.run_cli(["--repo", tmp, "workspace", "adopt", "--inherit", "bogus"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("--inherit", proc.stderr)
            proc = self.run_cli(["--repo", tmp, "workspace", "adopt", "--check", "--write"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("mutually exclusive", proc.stderr)
            proc = self.run_cli(["--repo", tmp, "workspace", "adopt", "--id", "../bad"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("workspace member id is invalid", proc.stderr)

            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "a", "path": "a", "parent": "b", "inherit": []},
                    {"id": "b", "path": "b", "parent": "a", "inherit": []},
                ],
            )
            os.makedirs(os.path.join(tmp, "a", ".agents"))
            os.makedirs(os.path.join(tmp, "b", ".agents"))
            before = self.read_text(os.path.join(tmp, ".agents", "workspace.json"))
            proc = self.run_cli(["--repo", tmp, "workspace", "adopt", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["manifest_present"])
            self.assertFalse(data["valid"])
            self.assertEqual(data["written"], [])
            codes = [finding["code"] for finding in data["findings"]]
            self.assertIn("WORKSPACE_CYCLE", codes)
            proc = self.run_cli(["--repo", tmp, "workspace", "adopt", "--write"])
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(before, self.read_text(os.path.join(tmp, ".agents", "workspace.json")))

        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            self.init_root(tmp)
            child = os.path.join(tmp, "linked")
            os.makedirs(child)
            try:
                os.symlink(outside, os.path.join(child, ".agents"))
            except (OSError, NotImplementedError):
                return
            proc = self.run_cli(["--repo", tmp, "workspace", "adopt", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual([member["path"] for member in data["members"]], ["."])
            self.assertTrue(
                any(item["path"] == "linked/.agents" for item in data["skipped"]),
                data["skipped"],
            )

    def test_workspace_promote_memory_plan_merge_copy_and_bidirectional(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp)
            child = os.path.join(tmp, "child")
            os.makedirs(os.path.join(child, ".agents", "memorys"))
            self.write(tmp, ".agents/memorys/status.md", "# Root status\n\nShared root insight.\n")
            self.write(tmp, ".agents/memorys/decisions.md", "# Root decisions\n\nShared decision.\n")
            self.write(child, ".agents/memorys/status.md", "# Child status\n\nChild local note.\n")
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "child", "path": "child", "parent": "root", "inherit": ["rules", "skills"]},
                ],
            )
            child_status = os.path.join(child, ".agents", "memorys", "status.md")
            child_decisions = os.path.join(child, ".agents", "memorys", "decisions.md")
            before_child = self.read_text(child_status)

            proc = self.run_cli(
                [
                    "--repo", tmp, "workspace", "promote-memory",
                    "--from", "root", "--to", "child", "--files", "status,decisions",
                    "--diff", "--json",
                ]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["write"])
            self.assertFalse(data["applied"])
            self.assertTrue(data["ok"])
            self.assertEqual(data["counts"]["update"], 1)
            self.assertEqual(data["counts"]["create"], 1)
            self.assertEqual(
                sorted(data["would_write"]),
                ["child/.agents/memorys/decisions.md", "child/.agents/memorys/status.md"],
            )
            self.assertEqual(data["written"], [])
            self.assertIn("# Root status", data["diff"])
            self.assertEqual(before_child, self.read_text(child_status))
            self.assertFalse(os.path.exists(child_decisions))

            proc = self.run_cli(
                [
                    "--repo", tmp, "workspace", "promote-memory",
                    "--from", "root", "--to", "child", "--files", "status,decisions",
                    "--write", "--json",
                ]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["write"])
            self.assertTrue(data["applied"])
            self.assertEqual(
                sorted(data["written"]),
                ["child/.agents/memorys/decisions.md", "child/.agents/memorys/status.md"],
            )
            merged = self.read_text(child_status)
            self.assertIn("# Child status", merged)
            self.assertIn("# Root status", merged)
            self.assertLess(merged.index("# Child status"), merged.index("# Root status"))
            self.assertEqual(
                self.read_text(child_decisions),
                "# Root decisions\n\nShared decision.\n",
            )

            proc = self.run_cli(
                [
                    "--repo", tmp, "workspace", "promote-memory",
                    "--from", "root", "--to", "child", "--files", "status,decisions",
                    "--write", "--json",
                ]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["counts"]["unchanged"], 2)
            self.assertEqual(data["written"], [])
            self.assertEqual(data["would_write"], [])

            # Copy mode conflicts on a differing target unless --force is explicit.
            before_child = self.read_text(child_status)
            proc = self.run_cli(
                [
                    "--repo", tmp, "workspace", "promote-memory",
                    "--from", "root", "--to", "child", "--files", "status",
                    "--mode", "copy", "--write", "--json",
                ]
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["ok"])
            self.assertFalse(data["applied"])
            self.assertEqual(data["written"], [])
            self.assertEqual(data["would_write"], [])
            self.assertEqual(data["counts"]["conflict"], 1)
            self.assertIn("--force", data["conflicts"][0]["reason"])
            self.assertEqual(before_child, self.read_text(child_status))

            proc = self.run_cli(
                [
                    "--repo", tmp, "workspace", "promote-memory",
                    "--from", "root", "--to", "child", "--files", "status",
                    "--mode", "copy", "--force", "--write", "--json",
                ]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["written"], ["child/.agents/memorys/status.md"])
            self.assertEqual(
                self.read_text(child_status),
                "# Root status\n\nShared root insight.\n",
            )
            proc = self.run_cli(
                [
                    "--repo", tmp, "workspace", "promote-memory",
                    "--from", "root", "--to", "child", "--files", "status",
                    "--mode", "copy", "--json",
                ]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["counts"]["unchanged"], 1)

            # Descendant -> ancestor promotion is explicit too.
            self.write(child, ".agents/memorys/decisions.md", "# Child decision\n\nPromote upward.\n")
            proc = self.run_cli(
                [
                    "--repo", tmp, "workspace", "promote-memory",
                    "--from", "child", "--to", "root", "--files", "decisions",
                    "--mode", "copy", "--force", "--write", "--json",
                ]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(
                self.read_text(os.path.join(tmp, ".agents", "memorys", "decisions.md")),
                "# Child decision\n\nPromote upward.\n",
            )
            human = self.run_cli(
                [
                    "--repo", tmp, "workspace", "promote-memory",
                    "--from", "root", "--to", "child", "--files", "status",
                ]
            )
            self.assertEqual(human.returncode, 0, human.stdout + human.stderr)
            self.assertIn("Workspace memory promote (root -> child, mode=merge)", human.stdout)
            self.assertIn("unchanged child/.agents/memorys/status.md", human.stdout)
            zh = self.run_cli(
                [
                    "--lang", "zh-CN", "--repo", tmp, "workspace", "promote-memory",
                    "--from", "root", "--to", "child", "--files", "status",
                ]
            )
            self.assertEqual(zh.returncode, 0, zh.stdout + zh.stderr)
            self.assertIn("工作区记忆 promote", zh.stdout)

    def test_workspace_promote_memory_errors_and_forbidden(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp)
            child = os.path.join(tmp, "child")
            os.makedirs(os.path.join(child, ".agents", "memorys"))
            self.write(tmp, ".agents/memorys/status.md", "# Root status\n\nShared.\n")
            self.write(tmp, ".agents/memorys/empty.md", "   \n")
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "child", "path": "child", "parent": "root", "inherit": []},
                ],
            )
            cases = [
                (["--to", "child", "--files", "status"], "requires --from MEMBER and --to MEMBER"),
                (["--from", "root", "--files", "status"], "requires --from MEMBER and --to MEMBER"),
                (["--from", "root", "--to", "child"], "requires --files"),
                (["--from", "root", "--to", "root", "--files", "status"], "must be different members"),
                (["--from", "root", "--to", "missing", "--files", "status"], "workspace member not found"),
                (["--from", "root", "--to", "child", "--files", "../bad"], "memory file name"),
                (["--from", "root", "--to", "child", "--files", "status", "--mode", "bogus"], "--mode"),
                (["--from", "root", "--to", "child", "--files", "missing"], "source memory file not found"),
                (["--from", "root", "--to", "child", "--files", "empty"], "source memory file is empty"),
            ]
            for extra, expected in cases:
                proc = self.run_cli(["--repo", tmp, "workspace", "promote-memory"] + extra)
                self.assertEqual(proc.returncode, 2, " ".join(extra) + proc.stdout + proc.stderr)
                self.assertIn(expected, proc.stderr)

            target_path = os.path.join(child, ".agents", "memorys", "status.md")
            self.write(
                child,
                ".agents/targets.json",
                json.dumps({
                    "schema": 3,
                    "hosts": [],
                    "forbidden_paths": [".agents/memorys/status.md"],
                }),
            )
            proc = self.run_cli(
                [
                    "--repo", tmp, "workspace", "promote-memory",
                    "--from", "root", "--to", "child", "--files", "status", "--write",
                ]
            )
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("target memory path is forbidden", proc.stderr)
            self.assertFalse(os.path.exists(target_path))

            self.write(
                child,
                ".agents/targets.json",
                json.dumps({"schema": 3, "hosts": []}),
            )
            os.makedirs(target_path)
            proc = self.run_cli(
                [
                    "--repo", tmp, "workspace", "promote-memory",
                    "--from", "root", "--to", "child", "--files", "status", "--write", "--json",
                ]
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["ok"])
            self.assertEqual(data["counts"]["conflict"], 1)
            self.assertIn("not a regular file", data["conflicts"][0]["reason"])
            self.assertEqual(data["written"], [])

        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(
                [
                    "--repo", tmp, "workspace", "promote-memory",
                    "--from", "root", "--to", "child", "--files", "status",
                ]
            )
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("workspace manifest not found", proc.stderr)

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
                    {"id": "drive", "path": "C:/outside", "parent": "root", "inherit": []},
                ],
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "validate", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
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
            drift_findings = [f for f in json.loads(proc.stdout)["findings"] if f["code"] == "MCP_DRIFT"]
            self.assertTrue(drift_findings)
            self.assertIn("run agents-kit workspace sync", drift_findings[0]["message"])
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

    def test_workspace_inheritance_check_list_conflict_and_json_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp)
            self.write(
                tmp,
                ".agents/skills/shared-skill/SKILL.md",
                "---\nname: shared-skill\ndescription: Shared skill\n---\n\n# Shared\n",
            )
            child = os.path.join(tmp, "child")
            self.write(
                child,
                ".agents/teams/demo-team.md",
                "---\nname: demo-team\ndescription: Demo\nteam\nlead: tech-lead\nmembers: [tech-lead]\n"
                "skills: [shared-skill]\n---\n\n# Demo Team\n",
            )
            self.write(
                child,
                ".agents/skills/child-workflow/SKILL.md",
                "---\nname: child-workflow\ntier: workflow\ndescription: Child workflow\n"
                "requires: [shared-skill]\n---\n\n# Child Workflow\n",
            )
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "child", "path": "child", "parent": "root", "inherit": ["skills", "teams"]},
                ],
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            data = json.loads(proc.stdout)
            self.assertNotIn("TEAM_SKILL_REF_MISSING", [f["code"] for f in data["findings"]])
            self.assertNotIn("SKILL_REQUIRES_UNKNOWN", [f["code"] for f in data["findings"]])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            self.write(tmp, ".agents/targets.json", json.dumps({"schema": 3, "hosts": []}))
            for name, label in (("a", "A"), ("b", "B")):
                self.write(tmp, name + "/.agents/rules/x.md", "# %s\n" % label)
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "a", "path": "a", "parent": "root", "inherit": []},
                    {"id": "b", "path": "b", "parent": "root", "inherit": []},
                ],
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "list", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            listing = json.loads(proc.stdout)
            self.assertFalse(listing["valid"])
            self.assertIn("WORKSPACE_CONFLICT", [f["code"] for f in listing["findings"]])
            proc = self.run_cli(["--repo", tmp, "workspace", "validate", "--json"])
            self.assertEqual(proc.returncode, 1)
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            proc = self.run_cli(["--repo", tmp, "workspace", "validate", "--json"])
            self.assertEqual(proc.returncode, 2)
            data = json.loads(proc.stdout)
            self.assertFalse(data["ok"])
            self.assertIn("workspace manifest not found", data["error"])

    def test_workspace_sync_containment_symlinks_binary_assets_and_stale_prune(self):
        # Root host target paths cannot write into child member subtrees.
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, ".agents/agents/role.md", "---\nname: role\ndescription: r\n---\n\n# Role\n")
            self.write(
                tmp,
                ".agents/targets.json",
                json.dumps({
                    "schema": 3,
                    "hosts": [{
                        "label": "opencode", "kind": "opencode", "enabled": True,
                        "surfaces": ["agents"], "agents_source": ".agents/agents",
                        "agents_target": "child/.agents/evil",
                    }],
                }),
            )
            self.write(tmp, ".agents/mcp.json", json.dumps({"schema": 2, "servers": {}}))
            os.makedirs(os.path.join(tmp, "child", ".agents"))
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "child", "path": "child", "parent": "root", "inherit": []},
                ],
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "sync"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("must not write into member child", proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, "child", ".agents", "evil", "role.md")))
        # Workspace source symlinks are rejected by validation (no read/render).
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents", "rules"))
            outside = os.path.join(tmp, "secret.txt")
            with open(outside, "w", encoding="utf-8") as handle:
                handle.write("SECRET")
            os.symlink(outside, os.path.join(tmp, ".agents", "rules", "leak.md"))
            self.write(tmp, ".agents/targets.json", json.dumps({"schema": 3, "hosts": []}))
            self.manifest(tmp, [{"id": "root", "path": ".", "parent": None, "inherit": []}])
            proc = self.run_cli(["--repo", tmp, "workspace", "validate", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("WORKSPACE_SYMLINK_SOURCE", codes)
            proc = self.run_cli(["--repo", tmp, "workspace", "sync"])
            self.assertEqual(proc.returncode, 2)
        # Binary/executable skill assets survive workspace aggregation; stale outputs prune.
        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp, hosts="opencode,project,codebuddy")
            skill = os.path.join(tmp, ".agents", "skills", "ws-demo")
            os.makedirs(os.path.join(skill, "assets"))
            self.write(skill, "SKILL.md", "---\nname: ws-demo\ndescription: WS demo\n---\n\n# WS\n")
            with open(os.path.join(skill, "assets", "raw.bin"), "wb") as handle:
                handle.write(b"\x00\xffworkspace")
            script = os.path.join(skill, "run.sh")
            self.write(skill, "run.sh", "#!/bin/sh\necho ws\n")
            os.chmod(script, 0o755)
            self.write(tmp, ".agents/agents/old.md", "---\nname: old\ndescription: old\n---\n\n# Old\n")
            self.manifest(tmp, [{"id": "root", "path": ".", "parent": None, "inherit": []}])
            proc = self.run_cli(["--repo", tmp, "workspace", "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            with open(os.path.join(tmp, ".codebuddy", "skills", "ws-demo", "assets", "raw.bin"), "rb") as handle:
                self.assertEqual(handle.read(), b"\x00\xffworkspace")
            if os.name != "nt":
                self.assertTrue(os.stat(os.path.join(tmp, ".codebuddy", "skills", "ws-demo", "run.sh")).st_mode & 0o100)
            os.unlink(os.path.join(tmp, ".agents", "agents", "old.md"))
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            self.assertIn("ADAPTER_STALE", [f["code"] for f in json.loads(proc.stdout)["findings"]])
            proc = self.run_cli(["--repo", tmp, "workspace", "sync", "--prune"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".opencode", "agents", "old.md")))
            self.assertFalse(os.path.exists(os.path.join(tmp, ".codebuddy", "agents", "old.md")))
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_workspace_check_propagates_adapter_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp, hosts="opencode,project,codebuddy")
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            targets = self.read_json(targets_path)
            for host in targets["hosts"]:
                if host["label"] == "codebuddy":
                    host["surfaces"].append("instructions")
            self.write_json(targets_path, targets)
            self.manifest(tmp, [{"id": "root", "path": ".", "parent": None, "inherit": []}])
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertIn("ADAPTER_SURFACE_UNSUPPORTED", [f["code"] for f in data["findings"]])
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertIn("ADAPTER_SURFACE_UNSUPPORTED", [f["code"] for f in data["findings"]])
            self.assertGreaterEqual(data["warnings"], 1)

    def test_workspace_check_root_markers_pack_lock_and_path_collisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp, hosts="opencode,project")
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.manifest(tmp, [{"id": "root", "path": ".", "parent": None, "inherit": []}])
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            # Pack ledger tamper is detected by workspace check too.
            lock = self.read_json(os.path.join(tmp, ".agents", "kit.lock"))
            first_pack_file = sorted(lock["packs"]["files"].keys())[0]
            with open(os.path.join(tmp, *first_pack_file.split("/")), "a", encoding="utf-8") as handle:
                handle.write("\nworkspace tamper\n")
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("DRIFT_PACK_MISMATCH", codes)
            # Root AGENTS marker content drift is detected/rendered by workspace sync.
            self.write(
                tmp,
                "AGENTS.md",
                "# Hub\n\n<!-- BEGIN:agents-skills -->\n### Skills Index\n\nstale\n<!-- END:agents-skills -->\n",
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("DRIFT_MARKER_CONTENT", codes)
            proc = self.run_cli(["--repo", tmp, "workspace", "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertNotIn("stale\n", self.read_text(os.path.join(tmp, "AGENTS.md")))
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            os.makedirs(os.path.join(tmp, "a", ".agents"))
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "lower", "path": "a", "parent": "root", "inherit": []},
                    {"id": "upper", "path": "A", "parent": "root", "inherit": []},
                ],
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "validate", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("WORKSPACE_DUPLICATE_PATH", codes)


    def test_workspace_lock_snapshot_check_upgrade_and_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp)
            child = os.path.join(tmp, "child")
            os.makedirs(child)
            self.init_root(child)
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "child", "path": "child", "parent": "root", "inherit": ["rules", "skills"]},
                ],
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            lock_rel = os.path.join(tmp, ".agents", "workspace.lock")
            self.assertFalse(os.path.exists(lock_rel))
            proc = self.run_cli(["--repo", tmp, "workspace", "lock", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["write"])
            self.assertEqual(data["would_write"], [".agents/workspace.lock"])
            self.assertEqual(data["written"], [])
            self.assertFalse(os.path.exists(lock_rel))
            proc = self.run_cli(["--repo", tmp, "workspace", "lock", "--write", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["written"], [".agents/workspace.lock"])
            self.assertEqual([m["id"] for m in data["members"]], ["root", "child"])
            self.assertTrue(all(m["lock_present"] for m in data["members"]))
            self.assertTrue(all(m["kit_version"] == "0.1.0" for m in data["members"]))
            ws_lock = self.read_json(lock_rel)
            self.assertEqual(ws_lock["schema"], 1)
            self.assertEqual(ws_lock["kit_version"], "0.1.0")
            self.assertEqual(
                ws_lock["manifest_sha256"],
                self.file_sha(os.path.join(tmp, ".agents", "workspace.json")),
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "lock"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("no workspace lock changes", proc.stdout)
            zh = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "workspace", "lock"])
            self.assertEqual(zh.returncode, 0, zh.stdout + zh.stderr)
            self.assertIn("无工作区锁变更", zh.stdout)
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

            # Member pack ledger drift is checked with member-prefixed finding paths.
            child_lock_path = os.path.join(child, ".agents", "kit.lock")
            child_pack_files = sorted(self.read_json(child_lock_path)["packs"]["files"])
            child_pack_rel = child_pack_files[0]
            child_pack_path = os.path.join(child, *child_pack_rel.split("/"))
            original_pack = self.read_text(child_pack_path)
            with open(child_pack_path, "a", encoding="utf-8") as handle:
                handle.write("\nchild tamper\n")
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            findings = json.loads(proc.stdout)["findings"]
            pack_drift = [f for f in findings if f["code"] == "DRIFT_PACK_MISMATCH"]
            self.assertTrue(pack_drift)
            self.assertEqual(pack_drift[0]["path"], "child/" + child_pack_rel)
            with open(child_pack_path, "w", encoding="utf-8") as handle:
                handle.write(original_pack)
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

            # Member kit.lock changes cause workspace-lock drift until refreshed.
            child_lock = self.read_json(child_lock_path)
            child_lock["kit_version"] = "0.0.9"
            self.write_json(child_lock_path, child_lock)
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            findings = json.loads(proc.stdout)["findings"]
            drift = [f for f in findings if f["code"] == "WORKSPACE_LOCK_DRIFT"]
            self.assertTrue(drift)
            self.assertEqual(drift[0]["path"], "child/.agents/kit.lock")
            proc = self.run_cli(["--repo", tmp, "workspace", "lock", "--write", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

            # Manifest byte changes make workspace.lock stale.
            manifest_path = os.path.join(tmp, ".agents", "workspace.json")
            with open(manifest_path, "a", encoding="utf-8") as handle:
                handle.write("\n")
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("WORKSPACE_LOCK_STALE", codes)
            proc = self.run_cli(["--repo", tmp, "workspace", "lock", "--write", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

            # Malformed workspace.lock is reported as invalid.
            self.write(tmp, ".agents/workspace.lock", "{invalid\n")
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            codes = [f["code"] for f in json.loads(proc.stdout)["findings"]]
            self.assertIn("WORKSPACE_LOCK_INVALID", codes)

            # Workspace upgrade plans/applies old member pack files and refreshes workspace.lock.
            rel = ".agents/rules/common/security.md"
            target_path = os.path.join(ROOT, *rel.split("/"))
            target_text = self.read_text(target_path)
            child_rule = os.path.join(child, *rel.split("/"))
            old_text = "# old child security\n"
            with open(child_rule, "w", encoding="utf-8") as handle:
                handle.write(old_text)
            old_sha = hashlib.sha256(old_text.encode("utf-8")).hexdigest()
            child_lock = self.read_json(child_lock_path)
            child_lock["kit_version"] = "0.0.9"
            child_lock["packs"]["files"][rel]["sha256"] = old_sha
            self.write_json(child_lock_path, child_lock)
            child_targets_path = os.path.join(child, ".agents", "targets.json")
            child_targets = self.read_json(child_targets_path)
            child_targets["kit_version"] = "0.0.9"
            self.write_json(child_targets_path, child_targets)

            proc = self.run_cli(["--repo", tmp, "workspace", "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            plan = json.loads(proc.stdout)
            self.assertTrue(plan["dry_run"])
            self.assertTrue(plan["ok"])
            self.assertEqual(plan["counts"]["update"], 1)
            action = [
                item
                for item in plan["actions"]
                if item["path"] == "child/" + rel and item["member"] == "child"
            ][0]
            self.assertEqual(action["action"], "update")
            self.assertEqual(action["member_relative_path"], rel)
            self.assertEqual(self.read_text(child_rule), old_text)
            self.assertEqual(self.read_json(child_lock_path)["packs"]["files"][rel]["sha256"], old_sha)

            proc = self.run_cli(
                ["--repo", tmp, "workspace", "upgrade", "--to", "0.1.0", "--json"],
                env_extra={"AGENTS_KIT_DEV": ROOT},
            )
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("released non-dev kit", proc.stderr)
            self.assertEqual(self.read_text(child_rule), old_text)

            proc = self.run_cli(["--repo", tmp, "workspace", "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            applied = json.loads(proc.stdout)
            self.assertTrue(applied["applied"])
            self.assertTrue(applied["workspace_lock_updated"])
            self.assertIn("child/" + rel, applied["written"])
            self.assertIn("child/.agents/kit.lock", applied["written"])
            self.assertIn("child/.agents/targets.json", applied["written"])
            self.assertIn(".agents/workspace.lock", applied["written"])
            member_by_id = {item["id"]: item for item in applied["members"]}
            self.assertEqual(member_by_id["root"]["written"], [])
            self.assertIn(rel, member_by_id["child"]["written"])
            self.assertTrue(member_by_id["child"]["lock_updated"])
            self.assertTrue(member_by_id["child"]["targets_updated"])
            self.assertEqual(self.read_text(child_rule), target_text)
            self.assertEqual(self.read_json(child_lock_path)["kit_version"], "0.1.0")
            self.assertEqual(self.read_json(child_targets_path)["kit_version"], "0.1.0")
            refreshed = self.read_json(os.path.join(tmp, ".agents", "workspace.lock"))
            child_entry = [m for m in refreshed["members"] if m["id"] == "child"][0]
            self.assertEqual(child_entry["kit_version"], "0.1.0")
            self.assertEqual(
                child_entry["lock_sha256"],
                self.file_sha(child_lock_path),
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "workspace", "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "workspace", "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            noop = json.loads(proc.stdout)
            self.assertTrue(noop["applied"])
            self.assertEqual(noop["written"], [])
            self.assertFalse(noop["workspace_lock_updated"])
            proc = self.run_cli(["--repo", tmp, "workspace", "upgrade", "--dry-run"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("workspace upgrade dry-run plan", proc.stdout)
            zh = self.run_cli(["--repo", tmp, "--lang", "zh-CN", "workspace", "upgrade", "--dry-run"])
            self.assertEqual(zh.returncode, 0, zh.stdout + zh.stderr)
            self.assertIn("workspace upgrade dry-run 计划", zh.stdout)

    def test_workspace_upgrade_blocks_incomplete_member_and_writes_rejects(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp)
            child = os.path.join(tmp, "child")
            os.makedirs(os.path.join(child, ".agents"))
            self.write_json(
                os.path.join(child, ".agents", "targets.json"),
                {"schema": 3, "hosts": [], "packs": []},
            )
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "child", "path": "child", "parent": "root", "inherit": []},
                ],
            )
            proc = self.run_cli(["--repo", tmp, "workspace", "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            plan = json.loads(proc.stdout)
            self.assertFalse(plan["ok"])
            self.assertEqual([item["id"] for item in plan["blocked"]], ["child"])
            self.assertEqual(plan["skipped"], [])
            proc = self.run_cli(["--repo", tmp, "workspace", "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            applied = json.loads(proc.stdout)
            self.assertFalse(applied["applied"])
            self.assertEqual(applied["written"], [])
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "workspace.lock")))

        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp)
            child = os.path.join(tmp, "child")
            os.makedirs(child)
            self.init_root(child)
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "child", "path": "child", "parent": "root", "inherit": ["rules"]},
                ],
            )
            rel = ".agents/rules/common/security.md"
            child_rule = os.path.join(child, *rel.split("/"))
            local_text = "# local child edit\n"
            with open(child_rule, "w", encoding="utf-8") as handle:
                handle.write(local_text)
            child_lock_path = os.path.join(child, ".agents", "kit.lock")
            child_lock = self.read_json(child_lock_path)
            child_lock["packs"]["files"][rel]["sha256"] = hashlib.sha256(b"# older baseline\n").hexdigest()
            self.write_json(child_lock_path, child_lock)
            proc = self.run_cli(["--repo", tmp, "workspace", "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            blocked = json.loads(proc.stdout)
            self.assertFalse(blocked["applied"])
            self.assertTrue(blocked["conflicts"])
            self.assertEqual(self.read_text(child_rule), local_text)
            self.assertFalse(os.path.exists(child_rule + ".rej"))
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "workspace.lock")))
            proc = self.run_cli(
                ["--repo", tmp, "workspace", "upgrade", "--to", "0.1.0", "--write-rejects", "--json"]
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            rejects = json.loads(proc.stdout)
            self.assertEqual(rejects["mode"], "write-rejects")
            self.assertEqual(
                [item["path"] for item in rejects["rejects"]],
                ["child/" + rel],
            )
            self.assertIn("child/" + rel + ".rej", rejects["written"])
            self.assertEqual(self.read_text(child_rule), local_text)
            self.assertTrue(os.path.isfile(child_rule + ".rej"))
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "workspace.lock")))
            proc = self.run_cli(["--repo", tmp, "workspace", "upgrade", "--dry-run", "--write-rejects"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            human = self.run_cli(["--repo", tmp, "workspace", "upgrade", "--to", "0.1.0"])
            self.assertEqual(human.returncode, 1, human.stdout + human.stderr)
            self.assertIn("workspace upgrade blocked", human.stdout)
            human_rejects = self.run_cli(
                ["--repo", tmp, "workspace", "upgrade", "--to", "0.1.0", "--write-rejects"]
            )
            self.assertEqual(human_rejects.returncode, 0, human_rejects.stdout + human_rejects.stderr)
            self.assertIn("workspace upgrade reject candidates", human_rejects.stdout)
            zh = self.run_cli(
                ["--lang", "zh-CN", "--repo", tmp, "workspace", "upgrade", "--to", "0.1.0"]
            )
            self.assertEqual(zh.returncode, 1, zh.stdout + zh.stderr)
            self.assertIn("workspace upgrade 已阻止", zh.stdout)
            proc = self.run_cli(["workspace", "upgrade", "--help"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("--write-rejects", proc.stdout)
            self.assertIn("Docs: docs/12-cli-reference.md#workspace", proc.stdout)


    def test_workspace_upgrade_rolls_back_member_writes_on_failure(self):
        from unittest import mock

        if ROOT not in sys.path:
            sys.path.insert(0, ROOT)
        from agents_kit.i18n import Translator
        from agents_kit.services import workspace as workspace_service
        from agents_kit.services.workspace import apply_workspace_upgrade

        with tempfile.TemporaryDirectory() as tmp:
            self.init_root(tmp)
            child = os.path.join(tmp, "child")
            os.makedirs(child)
            self.init_root(child)
            self.manifest(
                tmp,
                [
                    {"id": "root", "path": ".", "parent": None, "inherit": []},
                    {"id": "child", "path": "child", "parent": "root", "inherit": ["rules"]},
                ],
            )
            rel = ".agents/rules/common/security.md"
            child_rule = os.path.join(child, *rel.split("/"))
            old_text = "# old child security\n"
            with open(child_rule, "w", encoding="utf-8") as handle:
                handle.write(old_text)
            child_lock_path = os.path.join(child, ".agents", "kit.lock")
            child_lock = self.read_json(child_lock_path)
            child_lock["kit_version"] = "0.0.9"
            child_lock["packs"]["files"][rel]["sha256"] = hashlib.sha256(
                old_text.encode("utf-8")
            ).hexdigest()
            self.write_json(child_lock_path, child_lock)
            child_targets_path = os.path.join(child, ".agents", "targets.json")
            child_targets = self.read_json(child_targets_path)
            child_targets["kit_version"] = "0.0.9"
            self.write_json(child_targets_path, child_targets)
            before_lock = self.read_text(child_lock_path)
            before_targets = self.read_text(child_targets_path)
            with mock.patch.object(
                workspace_service,
                "_workspace_lock_text",
                side_effect=OSError("simulated workspace lock failure"),
            ):
                with self.assertRaises(OSError) as caught:
                    apply_workspace_upgrade(
                        tmp, Translator("en"), to_version="0.1.0", dev_mode=False
                    )
            self.assertIn("simulated workspace lock failure", str(caught.exception))
            self.assertEqual(self.read_text(child_rule), old_text)
            self.assertEqual(self.read_text(child_lock_path), before_lock)
            self.assertEqual(self.read_text(child_targets_path), before_targets)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "workspace.lock")))
            for _, _, names in os.walk(tmp):
                for name in names:
                    self.assertNotIn(".agents-kit-", name)
                    self.assertFalse(name.endswith(".tmp"))


if __name__ == "__main__":
    unittest.main()
