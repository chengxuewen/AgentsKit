# -*- coding: utf-8 -*-
"""Regression tests for security/trust-boundary hardening batch."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tests._support import run_cli as _shared_run_cli  # noqa: E402


class SecurityHardeningTest(unittest.TestCase):
    def run_cli(self, args, env_extra=None):
        return _shared_run_cli(args, env_extra=env_extra)

    def write_json(self, path, data):
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")

    def test_check_reports_invalid_journal_and_recover_rejects_protected_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            self.write_json(os.path.join(tmp, ".agents", "targets.json"), {"schema": 3, "hosts": [], "packs": []})
            journal_dir = os.path.join(tmp, ".cache", "agents-kit", "transaction")
            os.makedirs(journal_dir)
            self.write_json(
                os.path.join(journal_dir, "journal.json"),
                {
                    "schema": 1,
                    "transaction_id": "evil",
                    "state": "active",
                    "entries": [{"path": ".git/hooks/pre-commit", "kind": "missing"}],
                    "created_dirs": [],
                },
            )
            checked = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(checked.returncode, 1, checked.stdout + checked.stderr)
            data = json.loads(checked.stdout)
            self.assertTrue(
                any(item["code"] == "TRANSACTION_JOURNAL_INVALID" for item in data["findings"]),
                data["findings"],
            )
            recovered = self.run_cli(["--repo", tmp, "recover", "--write", "--json"])
            self.assertEqual(recovered.returncode, 2, recovered.stdout + recovered.stderr)
            self.assertIn("protected VCS metadata", recovered.stdout + recovered.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".git", "hooks", "pre-commit")))

            # targets.forbidden_paths is also enforced during recovery.
            self.write_json(
                os.path.join(tmp, ".agents", "targets.json"),
                {"schema": 3, "hosts": [], "packs": [], "forbidden_paths": ["secret.txt"]},
            )
            self.write_json(
                os.path.join(journal_dir, "journal.json"),
                {
                    "schema": 1,
                    "transaction_id": "forbidden",
                    "state": "active",
                    "entries": [{"path": "secret.txt", "kind": "missing"}],
                    "created_dirs": [],
                },
            )
            with open(os.path.join(tmp, "secret.txt"), "w", encoding="utf-8") as handle:
                handle.write("keep\n")
            blocked = self.run_cli(["--repo", tmp, "recover", "--write", "--json"])
            self.assertEqual(blocked.returncode, 2, blocked.stdout + blocked.stderr)
            self.assertIn("forbidden path", blocked.stdout + blocked.stderr)
            with open(os.path.join(tmp, "secret.txt"), encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "keep\n")

    def test_orphan_journal_directory_blocks_new_transaction_until_recover(self):
        from agents_kit.transaction import ApplyTransaction

        with tempfile.TemporaryDirectory() as tmp:
            journal_dir = os.path.join(tmp, ".cache", "agents-kit", "transaction")
            os.makedirs(journal_dir)
            with self.assertRaises(OSError) as blocked:
                ApplyTransaction(tmp).prepare(["file.txt"])
            self.assertIn("recover --write", str(blocked.exception))
            recovered = self.run_cli(["--repo", tmp, "recover", "--write", "--json"])
            self.assertEqual(recovered.returncode, 0, recovered.stdout + recovered.stderr)
            self.assertTrue(json.loads(recovered.stdout)["orphan_cleaned"])
            txn = ApplyTransaction(tmp)
            txn.prepare(["file.txt"])
            txn.write_bytes("file.txt", b"ok\n")
            txn.commit()
            self.assertTrue(os.path.isfile(os.path.join(tmp, "file.txt")))

    def test_diff_does_not_follow_external_symlink(self):
        from agents_kit.model import PlannedFile, RenderPlan
        from agents_kit.plan import plan_diff

        if os.name == "nt":
            self.skipTest("symlink assertion is POSIX-oriented")
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            secret = os.path.join(outside, "secret.txt")
            with open(secret, "w", encoding="utf-8") as handle:
                handle.write("TOP-SECRET-CONTENT\n")
            try:
                os.symlink(secret, os.path.join(tmp, "out.txt"))
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            diff = plan_diff(tmp, RenderPlan(files=[PlannedFile("out.txt", "new\n")]))
            self.assertNotIn("TOP-SECRET-CONTENT", diff)
            self.assertIn("symlink", diff)

    def test_delete_rejects_symlink_parent(self):
        from agents_kit.guard import GuardError
        from agents_kit.transaction import ApplyTransaction

        if os.name == "nt":
            self.skipTest("symlink assertion is POSIX-oriented")
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            target = os.path.join(outside, "victim.txt")
            with open(target, "w", encoding="utf-8") as handle:
                handle.write("keep\n")
            try:
                os.symlink(outside, os.path.join(tmp, "link"))
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            with self.assertRaises(GuardError):
                ApplyTransaction(tmp).delete("link/victim.txt")
            self.assertTrue(os.path.isfile(target))

    def test_pack_lock_reserved_destination_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            self.write_json(os.path.join(tmp, ".agents", "targets.json"), {"schema": 3, "hosts": [], "packs": ["rules/common"]})
            self.write_json(
                os.path.join(tmp, ".agents", "kit.lock"),
                {
                    "schema": 1,
                    "kit_version": "0.1.0",
                    "packs": {
                        "selected": ["rules/common"],
                        "files": {".agents/targets.json": {"sha256": "0" * 64, "pack": "rules/common"}},
                    },
                },
            )
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("pack destination", proc.stdout + proc.stderr)
            self.assertTrue(os.path.isfile(os.path.join(tmp, ".agents", "targets.json")))

    def test_prune_forbidden_path_fails_closed(self):
        from agents_kit.adapters.render import prune_stale_entries
        from agents_kit.guard import GuardError

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "stale.md")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("Generated by agents-kit; do not hand-edit.\n")
            with self.assertRaises(GuardError):
                prune_stale_entries(tmp, [("stale.md", "file")], forbidden_paths=["stale.md"])
            self.assertTrue(os.path.isfile(path))
            pruned = prune_stale_entries(tmp, [("stale.md", "file")], forbidden_paths=[])
            self.assertEqual(pruned, ["stale.md"])
            self.assertFalse(os.path.exists(path))

    def test_generated_hook_and_shim_guard_dev_overrides_and_version(self):
        from agents_kit.kit_templates import PRE_COMMIT_HOOK

        self.assertIn("AGENTS_KIT_FORBID_DEV", PRE_COMMIT_HOOK)
        with open(os.path.join(ROOT, "templates", "agents-kit.shim.tmpl"), encoding="utf-8") as handle:
            shim = handle.read()
        self.assertIn("A-Za-z0-9._+-", shim)
        self.assertIn("re.match", shim)

    def test_corrupt_mcp_catalog_is_config_error_not_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = os.path.join(tmp, "catalog.json")
            with open(bad, "wb") as handle:
                handle.write(b"\xff\xfe")
            proc = self.run_cli(["--repo", ROOT, "mcp", "list", "--json"], env_extra={"AGENTS_KIT_MCP_CATALOG": bad})
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["ok"])
            self.assertNotIn("Traceback", proc.stderr)

    def test_commit_manifest_failure_preserves_active_journal(self):
        from agents_kit.transaction import ApplyTransaction

        with tempfile.TemporaryDirectory() as tmp:
            txn = ApplyTransaction(tmp)
            txn.prepare(["file.txt"])
            txn.write_bytes("file.txt", b"new\n")

            def fail(_data):
                raise OSError("disk full")

            txn._write_manifest = fail
            with self.assertRaises(OSError):
                txn.commit()
            manifest = os.path.join(tmp, ".cache", "agents-kit", "transaction", "journal.json")
            self.assertTrue(os.path.isfile(manifest))
            with open(manifest, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle)["state"], "active")
            with open(os.path.join(tmp, "file.txt"), encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "new\n")
            recovered = self.run_cli(["--repo", tmp, "recover", "--write", "--json"])
            self.assertEqual(recovered.returncode, 0, recovered.stdout + recovered.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, "file.txt")))

    def test_stamp_temp_write_does_not_follow_symlink(self):
        from agents_kit.mcp.stamp import STAMP_REL, write_sync_stamp

        if os.name == "nt":
            self.skipTest("symlink assertion is POSIX-oriented")
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            victim = os.path.join(outside, "victim.txt")
            with open(victim, "w", encoding="utf-8") as handle:
                handle.write("keep\n")
            stamp_path = os.path.join(tmp, *STAMP_REL.split("/"))
            os.makedirs(os.path.dirname(stamp_path), exist_ok=True)
            try:
                os.symlink(victim, stamp_path + ".tmp")
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            written = write_sync_stamp(tmp, {"schema": 1, "ok": True})
            self.assertTrue(written)
            with open(victim, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "keep\n")
            self.assertTrue(os.path.isfile(stamp_path))

    def test_memory_cache_temp_ignores_dangling_predictable_symlink(self):
        import importlib.util

        if os.name == "nt":
            self.skipTest("symlink assertion is POSIX-oriented")
        script = os.path.join(ROOT, "scripts", "agents", "memory-cache.py")
        spec = importlib.util.spec_from_file_location("agentskit_memory_cache_test", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            os.makedirs(os.path.join(tmp, ".agents", "memorys"))
            with open(os.path.join(tmp, ".agents", "memorys", "status.md"), "w", encoding="utf-8") as handle:
                handle.write("# Status\n\nHello memory.\n")
            cache_dir = os.path.join(tmp, ".cache", "agent-memory-test")
            os.makedirs(cache_dir)
            victim = os.path.join(outside, "victim.txt")
            link = os.path.join(cache_dir, "memory.sqlite.tmp.%d" % os.getpid())
            try:
                os.symlink(victim, link)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            result = module._build_index(tmp, [".agents/memorys/**/*.md"], ".cache/agent-memory-test")
            self.assertTrue(result["ok"])
            self.assertFalse(os.path.exists(victim))
            self.assertTrue(os.path.exists(os.path.join(cache_dir, "memory.sqlite")))

    def test_canonical_agents_check_is_case_insensitive(self):
        from agents_kit.guard import is_canonical_agents_path

        for value in (".agents", ".Agents", ".AGENTS/agents/foo.md", "./.Agents/x"):
            self.assertTrue(is_canonical_agents_path(value), value)
        for value in (".agents-other/x", "docs/.agents/x", ".agent"):
            self.assertFalse(is_canonical_agents_path(value), value)

    def test_cache_stamp_respects_forbidden_paths(self):
        from agents_kit.guard import GuardError
        from agents_kit.mcp.stamp import STAMP_REL, write_sync_stamp

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(GuardError):
                write_sync_stamp(tmp, {"schema": 1}, forbidden_paths=[".cache/agents-kit"])
            self.assertFalse(os.path.exists(os.path.join(tmp, *STAMP_REL.split("/"))))

    def test_build_release_rejects_symlinked_package_file(self):
        import importlib.util

        script = os.path.join(ROOT, "scripts", "build_release.py")
        spec = importlib.util.spec_from_file_location("agentskit_build_release", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            if os.name == "nt":
                self.skipTest("symlink assertion is POSIX-oriented")
            secret = os.path.join(outside, "secret.py")
            with open(secret, "w", encoding="utf-8") as handle:
                handle.write("TOKEN='secret'\n")
            try:
                os.symlink(secret, os.path.join(tmp, "leak.py"))
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            with self.assertRaises(SystemExit):
                module._iter_files(tmp)


    def test_adapter_source_ancestor_symlink_and_symlinked_source_root_rejected(self):
        if os.name == "nt":
            self.skipTest("symlink assertion is POSIX-oriented")
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            proc = self.run_cli(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            os.makedirs(os.path.join(outside, "sub"))
            with open(os.path.join(outside, "sub", "leak.md"), "w", encoding="utf-8") as handle:
                handle.write("# Leak\n\nOUTSIDE_RULE_MARKER\n")
            try:
                os.symlink(outside, os.path.join(tmp, "link"))
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            with open(targets_path, encoding="utf-8") as handle:
                targets = json.load(handle)
            host = next(item for item in targets["hosts"] if item.get("kind") == "opencode")
            host["surfaces"] = ["rules"]
            host["rules_source"] = "link/sub"
            self.write_json(targets_path, targets)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("symlink", proc.stderr)
            self.assertNotIn("OUTSIDE_RULE_MARKER", proc.stdout)

        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            proc = self.run_cli(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            outside_agents = os.path.join(outside, "agents")
            shutil.move(os.path.join(tmp, ".agents"), outside_agents)
            try:
                os.symlink(outside_agents, os.path.join(tmp, ".agents"))
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("symlink", proc.stderr)

    def test_rule_and_skill_symlink_files_are_reported_without_reading_outside(self):
        if os.name == "nt":
            self.skipTest("symlink assertion is POSIX-oriented")
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            proc = self.run_cli(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            outside_rule = os.path.join(outside, "leak.md")
            with open(outside_rule, "w", encoding="utf-8") as handle:
                handle.write("# Leak\n\nOUTSIDE_RULE_MARKER\n")
            rules_dir = os.path.join(tmp, ".agents", "rules")
            os.makedirs(rules_dir, exist_ok=True)
            skill_dir = os.path.join(tmp, ".agents", "skills", "leak-skill")
            os.makedirs(skill_dir, exist_ok=True)
            try:
                os.symlink(outside_rule, os.path.join(rules_dir, "leak.md"))
                os.symlink(outside_rule, os.path.join(skill_dir, "SKILL.md"))
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            codes = [item["code"] for item in json.loads(proc.stdout)["findings"]]
            self.assertIn("RULE_FILE_SYMLINK", codes)
            self.assertIn("SKILL_FILE_SYMLINK", codes)
            self.assertNotIn("OUTSIDE_RULE_MARKER", proc.stdout)

    def test_transaction_delete_tree_rolls_back_and_commits(self):
        from agents_kit.transaction import ApplyTransaction

        with tempfile.TemporaryDirectory() as tmp:
            rel = ".opencode/skills/demo"
            root = os.path.join(tmp, *rel.split("/"))
            os.makedirs(os.path.join(root, "nested", "empty"))
            with open(os.path.join(root, "SKILL.md"), "w", encoding="utf-8") as handle:
                handle.write("# Demo\n")
            with open(os.path.join(root, "nested", "file.txt"), "w", encoding="utf-8") as handle:
                handle.write("data\n")
            txn = ApplyTransaction(tmp)
            txn.delete_tree(rel)
            self.assertFalse(os.path.exists(root))
            self.assertEqual(txn.rollback(), [])
            self.assertTrue(os.path.isfile(os.path.join(root, "SKILL.md")))
            self.assertTrue(os.path.isfile(os.path.join(root, "nested", "file.txt")))
            self.assertTrue(os.path.isdir(os.path.join(root, "nested", "empty")))
            txn2 = ApplyTransaction(tmp)
            txn2.delete_tree(rel)
            txn2.commit()
            self.assertFalse(os.path.exists(root))
            self.assertFalse(os.path.exists(os.path.join(tmp, ".cache", "agents-kit", "transaction")))

    def test_apply_desired_state_rolls_back_plan_prune_cache_and_callback(self):
        from agents_kit.desired import DesiredState, apply_desired_state
        from agents_kit.model import MemorySpec, PlannedFile, RenderPlan

        with tempfile.TemporaryDirectory() as tmp:
            gen = os.path.join(tmp, "gen.md")
            with open(gen, "w", encoding="utf-8") as handle:
                handle.write("old\n")
            stale_root = os.path.join(tmp, "stale-dir")
            os.makedirs(os.path.join(stale_root, "sub"))
            with open(os.path.join(stale_root, "sub", "old.txt"), "w", encoding="utf-8") as handle:
                handle.write("stale\n")
            workspace = ".cache/agents-kit/memory/basic-memory"
            notes = os.path.join(tmp, *workspace.split("/"), "notes")
            os.makedirs(notes)
            stale_note = os.path.join(notes, "old.md")
            with open(stale_note, "w", encoding="utf-8") as handle:
                handle.write("# Old\n")
            state = DesiredState(
                plan=RenderPlan(files=[PlannedFile("gen.md", "new\n", source="test")]),
                stale_findings=[],
                stale_entries=[("stale-dir", "dir")],
                adapter_warnings=[],
                memory_warnings=[],
                mcp_warnings=[],
            )
            memory = MemorySpec(backend="basic-memory", workspace=workspace, configured=True)

            def fail(_txn):
                raise RuntimeError("injected callback failure")

            with self.assertRaises(RuntimeError):
                apply_desired_state(
                    tmp,
                    state,
                    memory_spec=memory,
                    forbidden_paths=[],
                    dry_run=False,
                    show_diff=False,
                    prune=True,
                    report_callback=fail,
                )
            with open(gen, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "old\n")
            self.assertTrue(os.path.isfile(os.path.join(stale_root, "sub", "old.txt")))
            self.assertTrue(os.path.isfile(stale_note))
            self.assertFalse(os.path.exists(os.path.join(tmp, ".cache", "agents-kit", "transaction")))

    def test_apply_desired_state_blocks_forbidden_cache_prune_before_writes(self):
        from agents_kit.desired import DesiredState, apply_desired_state
        from agents_kit.guard import GuardError
        from agents_kit.model import MemorySpec, PlannedFile, RenderPlan

        with tempfile.TemporaryDirectory() as tmp:
            gen = os.path.join(tmp, "gen.md")
            with open(gen, "w", encoding="utf-8") as handle:
                handle.write("old\n")
            workspace = ".cache/agents-kit/memory/basic-memory"
            notes = os.path.join(tmp, *workspace.split("/"), "notes")
            os.makedirs(notes)
            stale_rel = workspace + "/notes/old.md"
            with open(os.path.join(tmp, *stale_rel.split("/")), "w", encoding="utf-8") as handle:
                handle.write("# Old\n")
            state = DesiredState(
                plan=RenderPlan(files=[PlannedFile("gen.md", "new\n", source="test")]),
                stale_findings=[],
                stale_entries=[],
                adapter_warnings=[],
                memory_warnings=[],
                mcp_warnings=[],
            )
            memory = MemorySpec(backend="basic-memory", workspace=workspace, configured=True)
            with self.assertRaises(GuardError):
                apply_desired_state(
                    tmp,
                    state,
                    memory_spec=memory,
                    forbidden_paths=[stale_rel],
                    dry_run=False,
                    show_diff=False,
                    prune=False,
                )
            with open(gen, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "old\n")
            self.assertTrue(os.path.isfile(os.path.join(tmp, *stale_rel.split("/"))))

    def test_recover_rejects_symlinked_journal_ancestor_without_deleting_outside(self):
        if os.name == "nt":
            self.skipTest("symlink assertion is POSIX-oriented")
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            victim_dir = os.path.join(outside, "agents-kit", "transaction")
            os.makedirs(victim_dir)
            victim = os.path.join(victim_dir, "victim.txt")
            with open(victim, "w", encoding="utf-8") as handle:
                handle.write("keep\n")
            try:
                os.symlink(outside, os.path.join(tmp, ".cache"))
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            proc = self.run_cli(["--repo", tmp, "recover", "--write", "--json"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("symlink", proc.stderr)
            self.assertTrue(os.path.isfile(victim))

if __name__ == "__main__":
    unittest.main()
