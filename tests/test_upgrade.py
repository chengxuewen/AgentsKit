# -*- coding: utf-8 -*-
"""Tests for read-only upgrade dry-run planning."""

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


class UpgradePlanTest(unittest.TestCase):
    def run_cli(self, args, env_extra=None):
        env = dict(os.environ)
        env["PYTHONPATH"] = SRC + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env.pop("AGENTS_KIT_DEV", None)
        env.pop("AGENTS_KIT_BIN", None)
        env.pop("AGENTS_KIT_FORBID_DEV", None)
        for key in list(env.keys()):
            if key.startswith("GIT_"):
                env.pop(key, None)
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
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")

    def sha(self, text):
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def setup_project(self, tmp):
        proc = self.run_cli(["--repo", tmp, "init"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        lock_path = os.path.join(tmp, ".agents", "kit.lock")
        targets_path = os.path.join(tmp, ".agents", "targets.json")
        return lock_path, targets_path

    def test_self_repo_dry_run_is_clean_and_read_only(self):
        lock_path = os.path.join(ROOT, ".agents", "kit.lock")
        with open(lock_path, encoding="utf-8") as handle:
            before = handle.read()
        proc = self.run_cli(["--repo", ROOT, "upgrade", "--dry-run", "--json"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["dry_run"])
        self.assertTrue(data["ok"])
        self.assertEqual(data["tool_version"], "0.1.0")
        self.assertEqual(data["current_version"], "0.1.0")
        self.assertEqual(data["target_version"], "0.1.0")
        self.assertFalse(data["version_updates"]["lock"])
        self.assertFalse(data["version_updates"]["targets"])
        self.assertFalse(data["dev_mode"])
        self.assertEqual(data["conflicts"], [])
        self.assertEqual(data["unavailable_packs"], [])
        self.assertEqual(data["counts"]["conflict"], 0)
        self.assertFalse(data["sync_after_apply"])
        self.assertEqual(len(data["actions"]), data["counts"]["unchanged"])
        with open(lock_path, encoding="utf-8") as handle:
            self.assertEqual(before, handle.read())

    def test_dry_run_plan_update_conflict_override_and_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_path, _targets_path = self.setup_project(tmp)
            rel = ".agents/rules/common/security.md"
            path = os.path.join(tmp, *rel.split("/"))
            with open(path, encoding="utf-8") as handle:
                original = handle.read()
            lock = self.read_json(lock_path)
            self.assertIn(rel, lock["packs"]["files"])
            old_text = "# older upstream rule\n"
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(old_text)
            lock["packs"]["files"][rel]["sha256"] = self.sha(old_text)
            self.write_json(lock_path, lock)
            with open(lock_path, encoding="utf-8") as handle:
                lock_before = handle.read()

            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["counts"]["update"], 1)
            action = [item for item in data["actions"] if item["path"] == rel][0]
            self.assertEqual(action["action"], "update")
            self.assertEqual(action["old_sha256"], self.sha(old_text))
            self.assertEqual(action["new_sha256"], self.sha(original))
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(old_text, handle.read())
            with open(lock_path, encoding="utf-8") as handle:
                self.assertEqual(lock_before, handle.read())

            # Local modification plus upstream change is a conservative conflict.
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("# local edit\n")
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["ok"])
            self.assertEqual(data["counts"]["conflict"], 1)
            conflict = data["conflicts"][0]
            self.assertEqual(conflict["path"], rel)
            self.assertIn("local modification and upstream change", conflict["reason"])
            with open(path, encoding="utf-8") as handle:
                self.assertEqual("# local edit\n", handle.read())

            # Recorded overrides are preserved and never block the plan.
            lock["packs"]["files"][rel]["overridden"] = True
            self.write_json(lock_path, lock)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["counts"]["preserve_override"], 1)
            action = [item for item in data["actions"] if item["path"] == rel][0]
            self.assertEqual(action["action"], "preserve_override")
            self.assertTrue(action["overridden"])
            self.assertTrue(action["upstream_changed"])

    def test_dry_run_create_delete_missing_unavailable_and_lock_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_path, _targets_path = self.setup_project(tmp)
            lock = self.read_json(lock_path)

            # Upstream-removed file that still matches its baseline -> delete.
            old_rel = ".agents/rules/common/OLD.md"
            old_text = "# removed upstream file\n"
            old_path = os.path.join(tmp, *old_rel.split("/"))
            with open(old_path, "w", encoding="utf-8") as handle:
                handle.write(old_text)
            lock["packs"]["files"][old_rel] = {
                "sha256": self.sha(old_text),
                "pack": "rules/common",
            }

            # New upstream file not in the ledger and missing locally -> create.
            create_rel = ".agents/rules/common/security.md"
            create_path = os.path.join(tmp, *create_rel.split("/"))
            os.unlink(create_path)
            lock["packs"]["files"].pop(create_rel, None)

            # Locally deleted file still in the ledger -> conflict.
            missing_rel = ".agents/rules/common/testing.md"
            os.unlink(os.path.join(tmp, *missing_rel.split("/")))

            # Selected pack absent from the running kit -> unavailable.
            lock["packs"]["selected"].append("skills/does-not-exist")
            self.write_json(lock_path, lock)

            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["ok"])
            self.assertIn("skills/does-not-exist", data["unavailable_packs"])
            by_path = {item["path"]: item for item in data["actions"]}
            self.assertEqual(by_path[old_rel]["action"], "delete")
            self.assertEqual(by_path[create_rel]["action"], "create")
            self.assertEqual(by_path[missing_rel]["action"], "conflict")
            self.assertIn("missing locally", by_path[missing_rel]["reason"])
            self.assertTrue(os.path.isfile(old_path))

            # Generic lock.files entries fail closed until template upgrade exists.
            lock["packs"]["selected"].remove("skills/does-not-exist")
            lock["files"] = {".agents/mcp.local.json.example": "0" * 64}
            self.write_json(lock_path, lock)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(
                any(
                    item["path"] == ".agents/mcp.local.json.example"
                    and item["action"] == "conflict"
                    and "lock.files" in item["reason"]
                    for item in data["conflicts"]
                ),
                data["conflicts"],
            )

    def test_dry_run_version_updates_dev_mode_and_human_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_path, targets_path = self.setup_project(tmp)
            lock = self.read_json(lock_path)
            lock["kit_version"] = "0.0.9"
            self.write_json(lock_path, lock)
            targets = self.read_json(targets_path)
            targets["kit_version"] = "0.0.9"
            self.write_json(targets_path, targets)

            proc = self.run_cli(
                ["--repo", tmp, "upgrade", "--dry-run", "--json"],
                env_extra={"AGENTS_KIT_DEV": ROOT},
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["dev_mode"])
            self.assertEqual(data["current_version"], "0.0.9")
            self.assertEqual(data["targets_version"], "0.0.9")
            self.assertTrue(data["version_updates"]["lock"])
            self.assertTrue(data["version_updates"]["targets"])
            self.assertTrue(data["sync_after_apply"])

            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("upgrade dry-run plan", proc.stdout)
            self.assertIn("versions: lock=0.0.9 targets=0.0.9", proc.stdout)
            self.assertIn("version updates: lock=yes targets=yes", proc.stdout)
            self.assertIn("next after apply: agents-kit sync && agents-kit check", proc.stdout)
            zh = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "upgrade", "--dry-run"])
            self.assertEqual(zh.returncode, 0, zh.stdout + zh.stderr)
            self.assertIn("upgrade dry-run 计划", zh.stdout)
            self.assertIn("版本更新：lock=是 targets=是", zh.stdout)

    def test_upgrade_errors_placeholder_and_help(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "upgrade"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("not implemented", proc.stderr.lower())
            proc = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "upgrade"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("尚未实现", proc.stderr)

            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("no .agents/targets.json", proc.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("requires .agents/kit.lock", proc.stderr)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--to", "9.9.9", "--json"])
            self.assertEqual(proc.returncode, 2)
            data = json.loads(proc.stdout)
            self.assertFalse(data["ok"])
            self.assertIn("requires running the 9.9.9 kit artifact", data["error"])
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--to", "../bad"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("invalid target version", proc.stderr)

        proc = self.run_cli(["upgrade", "--help"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--dry-run", proc.stdout)
        self.assertIn("--json", proc.stdout)
        self.assertIn("Docs: docs/12-cli-reference.md#upgrade", proc.stdout)
        self.assertIn("apply is not implemented yet", proc.stdout)
        zh = self.run_cli(["--lang", "zh-CN", "upgrade", "--help"])
        self.assertEqual(zh.returncode, 0, zh.stderr)
        self.assertIn("文档：docs/zh-CN/12-cli-reference.md#upgrade", zh.stdout)
        self.assertIn("写入升级尚未实现", zh.stdout)


if __name__ == "__main__":
    unittest.main()
