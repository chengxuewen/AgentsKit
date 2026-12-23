# -*- coding: utf-8 -*-
"""Tests for durable transaction journaling, crash recovery and CLI recover."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = ROOT


class TransactionJournalTest(unittest.TestCase):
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

    def read_text(self, path):
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def journal_manifest(self, tmp):
        return os.path.join(tmp, ".cache", "agents-kit", "transaction", "journal.json")

    def crash_process(self, tmp, code):
        env = dict(os.environ)
        env["PYTHONPATH"] = SRC + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env.pop("AGENTS_KIT_DEV", None)
        env.pop("AGENTS_KIT_BIN", None)
        env.pop("AGENTS_KIT_FORBID_DEV", None)
        proc = subprocess.run(
            [sys.executable, "-c", code, tmp],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )
        return proc

    def test_process_death_journal_recover_plan_and_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            a_path = os.path.join(tmp, "a.txt")
            delete_path = os.path.join(tmp, "delete.txt")
            link_path = os.path.join(tmp, "link.txt")
            with open(a_path, "w", encoding="utf-8") as handle:
                handle.write("old\n")
            if os.name != "nt":
                os.chmod(a_path, 0o600)
            with open(delete_path, "w", encoding="utf-8") as handle:
                handle.write("keep\n")
            try:
                os.symlink("old-link", link_path)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is not available on this platform")
            code = (
                "import os, sys\n"
                "sys.path.insert(0, %r)\n"
                "from agents_kit.transaction import ApplyTransaction\n"
                "tmp = sys.argv[1]\n"
                "txn = ApplyTransaction(tmp)\n"
                "txn.prepare(['a.txt', 'nested/b.txt', 'delete.txt', 'link.txt'])\n"
                "txn.write_bytes('a.txt', b'damaged\\n')\n"
                "txn.write_bytes('nested/b.txt', b'new\\n')\n"
                "txn.delete('delete.txt')\n"
                "txn.write_symlink('link.txt', 'new-link')\n"
                "os._exit(9)\n"
            ) % ROOT
            proc = self.crash_process(tmp, code)
            self.assertEqual(proc.returncode, 9, proc.stdout + proc.stderr)
            self.assertEqual(self.read_text(a_path), "damaged\n")
            self.assertEqual(self.read_text(os.path.join(tmp, "nested", "b.txt")), "new\n")
            self.assertFalse(os.path.exists(delete_path))
            self.assertEqual(os.readlink(link_path), "new-link")
            manifest = self.journal_manifest(tmp)
            self.assertTrue(os.path.isfile(manifest))
            journal = self.read_json(manifest)
            self.assertEqual(journal["state"], "active")
            self.assertEqual(
                [entry["path"] for entry in journal["entries"]],
                ["a.txt", "nested/b.txt", "delete.txt", "link.txt"],
            )
            self.assertEqual(journal["created_dirs"], ["nested"])

            if ROOT not in sys.path:
                sys.path.insert(0, ROOT)
            from agents_kit.transaction import ApplyTransaction
            with self.assertRaises(OSError) as blocked:
                ApplyTransaction(tmp)
            self.assertIn("recover --write", str(blocked.exception))

            plan = self.run_cli(["--repo", tmp, "recover", "--json"])
            self.assertEqual(plan.returncode, 0, plan.stdout + plan.stderr)
            plan_data = json.loads(plan.stdout)
            self.assertTrue(plan_data["present"])
            self.assertEqual(plan_data["state"], "active")
            self.assertEqual(plan_data["write"], False)
            self.assertEqual(plan_data["restored"], [])
            self.assertEqual(
                sorted(plan_data["would_restore"]),
                ["a.txt", "delete.txt", "link.txt", "nested/b.txt"],
            )
            self.assertEqual(plan_data["would_remove_dirs"], ["nested"])
            self.assertEqual(self.read_text(a_path), "damaged\n")
            self.assertTrue(os.path.isfile(manifest))
            zh_plan = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "recover"])
            self.assertEqual(zh_plan.returncode, 0, zh_plan.stdout + zh_plan.stderr)
            self.assertIn("事务日志", zh_plan.stdout)
            self.assertIn("--write", zh_plan.stdout)

            recovered = self.run_cli(["--repo", tmp, "recover", "--write", "--json"])
            self.assertEqual(recovered.returncode, 0, recovered.stdout + recovered.stderr)
            data = json.loads(recovered.stdout)
            self.assertTrue(data["cleaned"])
            self.assertEqual(
                sorted(data["restored"]),
                ["a.txt", "delete.txt", "link.txt", "nested/b.txt"],
            )
            self.assertEqual(data["removed_dirs"], ["nested"])
            self.assertEqual(self.read_text(a_path), "old\n")
            if os.name != "nt":
                self.assertEqual(os.stat(a_path).st_mode & 0o777, 0o600)
            self.assertEqual(self.read_text(delete_path), "keep\n")
            self.assertEqual(os.readlink(link_path), "old-link")
            self.assertFalse(os.path.exists(os.path.join(tmp, "nested")))
            self.assertFalse(os.path.exists(manifest))
            self.assertFalse(os.path.exists(os.path.dirname(manifest)))

            again = self.run_cli(["--repo", tmp, "recover", "--json"])
            self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
            self.assertFalse(json.loads(again.stdout)["present"])
            human = self.run_cli(["--repo", tmp, "recover"])
            self.assertEqual(human.returncode, 0, human.stdout + human.stderr)
            self.assertIn("no transaction journal found", human.stdout)
            zh = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "recover"])
            self.assertEqual(zh.returncode, 0, zh.stdout + zh.stderr)
            self.assertIn("未发现事务日志", zh.stdout)

    def test_committed_journal_cleanup_corrupt_fail_closed_and_orphan(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "file.txt")
            with open(target, "w", encoding="utf-8") as handle:
                handle.write("old\n")
            code = (
                "import os, sys\n"
                "sys.path.insert(0, %r)\n"
                "from agents_kit.transaction import ApplyTransaction\n"
                "txn = ApplyTransaction(sys.argv[1])\n"
                "txn.prepare(['file.txt'])\n"
                "txn.write_bytes('file.txt', b'new\\n')\n"
                "os._exit(9)\n"
            ) % ROOT
            proc = self.crash_process(tmp, code)
            self.assertEqual(proc.returncode, 9, proc.stdout + proc.stderr)
            manifest = self.journal_manifest(tmp)
            data = self.read_json(manifest)
            data["state"] = "committed"
            with open(manifest, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2)
                handle.write("\n")
            plan = self.run_cli(["--repo", tmp, "recover", "--json"])
            self.assertEqual(plan.returncode, 0, plan.stdout + plan.stderr)
            plan_data = json.loads(plan.stdout)
            self.assertEqual(plan_data["state"], "committed")
            self.assertEqual(plan_data["would_restore"], [])
            self.assertTrue(plan_data["would_cleanup"])
            cleaned = self.run_cli(["--repo", tmp, "recover", "--write", "--json"])
            self.assertEqual(cleaned.returncode, 0, cleaned.stdout + cleaned.stderr)
            data = json.loads(cleaned.stdout)
            self.assertTrue(data["cleaned"])
            self.assertEqual(data["restored"], [])
            self.assertEqual(self.read_text(target), "new\n")
            self.assertFalse(os.path.exists(manifest))

            # Corrupt backup hash fails closed without touching files or removing journal.
            clean = os.path.join(tmp, "file.txt")
            with open(clean, "w", encoding="utf-8") as handle:
                handle.write("old\n")
            proc = self.crash_process(tmp, code)
            self.assertEqual(proc.returncode, 9, proc.stdout + proc.stderr)
            journal = self.read_json(manifest)
            backup = os.path.join(os.path.dirname(manifest), journal["entries"][0]["backup"])
            with open(backup, "wb") as handle:
                handle.write(b"xxxx")
            bad = self.run_cli(["--repo", tmp, "recover", "--write", "--json"])
            self.assertEqual(bad.returncode, 2, bad.stdout + bad.stderr)
            self.assertIn("hash mismatch", json.loads(bad.stdout)["error"])
            self.assertEqual(self.read_text(target), "new\n")
            self.assertTrue(os.path.isfile(manifest))
            from agents_kit.gates.drift import journal_findings
            findings = journal_findings(tmp)
            self.assertEqual([item.code for item in findings], ["TRANSACTION_JOURNAL_INVALID"])
            self.assertEqual(findings[0].path, ".cache/agents-kit/transaction/journal.json")

            # Unsafe journal paths fail closed too.
            with open(manifest, "w", encoding="utf-8") as handle:
                json.dump(
                    {
                        "schema": 1,
                        "transaction_id": "bad",
                        "state": "active",
                        "entries": [{"path": "../escape", "kind": "missing"}],
                        "created_dirs": [],
                    },
                    handle,
                )
            traversal = self.run_cli(["--repo", tmp, "recover", "--write", "--json"])
            self.assertEqual(traversal.returncode, 2, traversal.stdout + traversal.stderr)
            self.assertIn("invalid transaction path", json.loads(traversal.stdout)["error"])

        with tempfile.TemporaryDirectory() as tmp:
            journal_dir = os.path.join(tmp, ".cache", "agents-kit", "transaction")
            os.makedirs(journal_dir)
            orphan_plan = self.run_cli(["--repo", tmp, "recover"])
            self.assertEqual(orphan_plan.returncode, 0, orphan_plan.stdout + orphan_plan.stderr)
            self.assertIn("orphan transaction journal", orphan_plan.stdout)
            orphan_plan_json = self.run_cli(["--repo", tmp, "recover", "--json"])
            self.assertTrue(json.loads(orphan_plan_json.stdout)["would_clean_orphan"])
            orphan = self.run_cli(["--repo", tmp, "recover", "--write", "--json"])
            self.assertEqual(orphan.returncode, 0, orphan.stdout + orphan.stderr)
            data = json.loads(orphan.stdout)
            self.assertFalse(data["present"])
            self.assertTrue(data["orphan_cleaned"])
            self.assertFalse(os.path.exists(journal_dir))

    def test_incomplete_rollback_retains_journal_until_recover(self):
        from unittest import mock

        if ROOT not in sys.path:
            sys.path.insert(0, ROOT)
        from agents_kit import transaction as transaction_mod
        from agents_kit.transaction import ApplyTransaction

        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "file.txt")
            with open(target, "w", encoding="utf-8") as handle:
                handle.write("old\n")
            txn = ApplyTransaction(tmp)
            txn.prepare(["file.txt"])
            txn.write_bytes("file.txt", b"new\n")
            with mock.patch.object(
                transaction_mod, "_restore_file_atomic", side_effect=OSError("simulated restore failure")
            ):
                errors = txn.rollback()
            self.assertTrue(errors)
            self.assertIn("simulated restore failure", errors[0])
            self.assertEqual(self.read_text(target), "new\n")
            manifest = self.journal_manifest(tmp)
            self.assertTrue(os.path.isfile(manifest))
            self.assertEqual(self.read_json(manifest)["state"], "active")
            recovered = self.run_cli(["--repo", tmp, "recover", "--write", "--json"])
            self.assertEqual(recovered.returncode, 0, recovered.stdout + recovered.stderr)
            self.assertEqual(self.read_text(target), "old\n")
            self.assertFalse(os.path.exists(manifest))

    def test_check_reports_pending_journal_and_clean_rollback_removes_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            notes = os.path.join(tmp, "notes.txt")
            with open(notes, "w", encoding="utf-8") as handle:
                handle.write("old\n")
            code = (
                "import os, sys\n"
                "sys.path.insert(0, %r)\n"
                "from agents_kit.transaction import ApplyTransaction\n"
                "txn = ApplyTransaction(sys.argv[1])\n"
                "txn.prepare(['notes.txt'])\n"
                "txn.write_bytes('notes.txt', b'changed\\n')\n"
                "os._exit(9)\n"
            ) % ROOT
            crash = self.crash_process(tmp, code)
            self.assertEqual(crash.returncode, 9, crash.stdout + crash.stderr)
            checked = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(checked.returncode, 1, checked.stdout + checked.stderr)
            findings = json.loads(checked.stdout)["findings"]
            matches = [f for f in findings if f["code"] == "TRANSACTION_JOURNAL_PENDING"]
            self.assertEqual(len(matches), 1, findings)
            self.assertEqual(matches[0]["path"], ".cache/agents-kit/transaction/journal.json")
            self.assertIn("recover --write", matches[0]["message"])
            recovered = self.run_cli(["--repo", tmp, "recover", "--write", "--json"])
            self.assertEqual(recovered.returncode, 0, recovered.stdout + recovered.stderr)
            self.assertEqual(self.read_text(notes), "old\n")
            self.assertFalse(os.path.exists(self.journal_manifest(tmp)))
            # Help and docs link are wired for both locales.
            help_en = self.run_cli(["recover", "--help"])
            self.assertEqual(help_en.returncode, 0, help_en.stderr)
            self.assertIn("--write", help_en.stdout)
            self.assertIn("Docs: docs/12-cli-reference.md#recover", help_en.stdout)
            help_zh = self.run_cli(["--lang", "zh-CN", "recover", "--help"])
            self.assertEqual(help_zh.returncode, 0, help_zh.stderr)
            self.assertIn("文档：docs/zh-CN/12-cli-reference.md#recover", help_zh.stdout)


if __name__ == "__main__":
    unittest.main()
