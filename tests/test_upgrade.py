# -*- coding: utf-8 -*-
"""Tests for upgrade planning, apply, rejects and mapped lock.files templates."""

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
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tests._support import run_cli as _shared_run_cli  # noqa: E402


class UpgradePlanTest(unittest.TestCase):
    def run_cli(self, args, env_extra=None):
        return _shared_run_cli(args, env_extra=env_extra)

    def read_json(self, path):
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)

    def write_json(self, path, data):
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")

    def sha(self, text):
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def read_text(self, path):
        with open(path, encoding="utf-8") as handle:
            return handle.read()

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

            # Unknown generic lock.files entries still fail closed without a target mapping.
            lock["packs"]["selected"].remove("skills/does-not-exist")
            lock["files"] = {"docs/legacy-template.md": "0" * 64}
            self.write_json(lock_path, lock)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(
                any(
                    item["path"] == "docs/legacy-template.md"
                    and item["action"] == "conflict"
                    and "no template target mapping" in item["reason"]
                    for item in data["conflicts"]
                ),
                data["conflicts"],
            )

    def test_overlapping_lock_files_and_pack_ledger_emit_one_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_path, _targets_path = self.setup_project(tmp)
            lock = self.read_json(lock_path)
            rel = ".agents/rules/common/security.md"
            self.assertIn(rel, lock["packs"]["files"])
            lock["files"][rel] = lock["packs"]["files"][rel]["sha256"]
            self.write_json(lock_path, lock)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            actions = [item for item in data["actions"] if item["path"] == rel]
            self.assertEqual(len(actions), 1, actions)
            self.assertEqual(actions[0]["action"], "conflict")
            self.assertEqual(actions[0]["source"], "template")
            conflicts = [item for item in data["conflicts"] if item["path"] == rel]
            self.assertEqual(len(conflicts), 1, conflicts)
            self.assertEqual(data["counts"]["conflict"], len(data["conflicts"]))

    def test_template_lock_files_mapping_plan_apply_and_rejects(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_path, _targets_path = self.setup_project(tmp)
            lock = self.read_json(lock_path)
            example_rel = ".agents/mcp.local.json.example"
            example_path = os.path.join(tmp, *example_rel.split("/"))
            target_text = self.read_text(example_path)
            target_sha = self.sha(target_text)
            old_text = "{}\n"
            with open(example_path, "w", encoding="utf-8") as handle:
                handle.write(old_text)
            lock["files"] = {example_rel: self.sha(old_text)}
            self.write_json(lock_path, lock)

            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            action = [item for item in data["actions"] if item["path"] == example_rel][0]
            self.assertEqual(action["action"], "update")
            self.assertEqual(action["source"], "template")
            self.assertEqual(action["old_sha256"], self.sha(old_text))
            self.assertEqual(action["new_sha256"], target_sha)
            self.assertTrue(data["sync_after_apply"])
            self.assertEqual(self.read_text(example_path), old_text)
            human = self.run_cli(["--repo", tmp, "upgrade", "--dry-run"])
            self.assertEqual(human.returncode, 0, human.stdout + human.stderr)
            self.assertIn("[template]", human.stdout)

            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["applied"])
            self.assertIn(example_rel, data["written"])
            self.assertIn(".agents/kit.lock", data["written"])
            self.assertTrue(data["lock_updated"])
            self.assertEqual(self.read_text(example_path), target_text)
            new_lock = self.read_json(lock_path)
            self.assertEqual(new_lock["files"][example_rel], target_sha)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(json.loads(proc.stdout)["ok"])

            # Local modification with unchanged upstream stays unchanged and is kept.
            with open(example_path, "w", encoding="utf-8") as handle:
                handle.write(old_text)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            action = [item for item in data["actions"] if item["path"] == example_rel][0]
            self.assertEqual(action["action"], "unchanged")
            self.assertIn("upstream unchanged", action["reason"])
            self.assertEqual(self.read_text(example_path), old_text)

            # Local modification plus upstream change conflicts, blocks apply and writes opt-in rejects.
            lock = self.read_json(lock_path)
            lock["files"][example_rel] = self.sha("# old template\n")
            self.write_json(lock_path, lock)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["applied"])
            self.assertEqual(data["written"], [])
            conflict = [item for item in data["conflicts"] if item["path"] == example_rel][0]
            self.assertEqual(conflict["source"], "template")
            self.assertIn("local modification and upstream change", conflict["reason"])
            self.assertFalse(os.path.exists(example_path + ".rej"))
            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--write-rejects", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertIn(example_rel, [item["path"] for item in data["rejects"]])
            self.assertEqual(self.read_text(example_path + ".rej"), target_text)
            self.assertEqual(self.read_text(example_path), old_text)

            # Local missing template entry is a conflict.
            os.unlink(example_path)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            conflict = [item for item in data["conflicts"] if item["path"] == example_rel][0]
            self.assertIn("missing locally", conflict["reason"])
            with open(example_path, "w", encoding="utf-8") as handle:
                handle.write(old_text)

            # Hook target updates and becomes executable; unknown mapping still fails closed.
            hook_rel = ".githooks/pre-commit"
            hook_path = os.path.join(tmp, *hook_rel.split("/"))
            os.makedirs(os.path.dirname(hook_path), exist_ok=True)
            hook_old = "#!/bin/sh\nold\n"
            with open(hook_path, "w", encoding="utf-8") as handle:
                handle.write(hook_old)
            os.chmod(hook_path, 0o600)
            lock = self.read_json(lock_path)
            lock["files"] = {
                hook_rel: self.sha(hook_old),
                "docs/unknown-template.md": self.sha("unknown\n"),
            }
            self.write_json(lock_path, lock)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            by_path = {item["path"]: item for item in data["actions"]}
            self.assertEqual(by_path[hook_rel]["action"], "update")
            self.assertEqual(by_path["docs/unknown-template.md"]["action"], "conflict")
            self.assertIn("no template target mapping", by_path["docs/unknown-template.md"]["reason"])
            lock["files"] = {hook_rel: self.sha(hook_old)}
            self.write_json(lock_path, lock)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertIn(hook_rel, data["written"])
            with open(hook_path, encoding="utf-8") as handle:
                hook_text = handle.read()
            self.assertIn("Generated by agents-kit init --with-hooks", hook_text)
            if os.name != "nt":
                self.assertTrue(os.stat(hook_path).st_mode & 0o100)
            self.assertEqual(
                self.read_json(lock_path)["files"][hook_rel],
                self.sha(hook_text),
            )

            # Generated launcher wrapper updates to current kit content and mode.
            sh_rel = "scripts/agents/mcp-launch.sh"
            sh_path = os.path.join(tmp, *sh_rel.split("/"))
            sh_target = self.read_text(sh_path)
            sh_old = "#!/bin/sh\nold launcher\n"
            with open(sh_path, "w", encoding="utf-8") as handle:
                handle.write(sh_old)
            os.chmod(sh_path, 0o600)
            lock = self.read_json(lock_path)
            lock["files"] = {sh_rel: self.sha(sh_old)}
            self.write_json(lock_path, lock)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertIn(sh_rel, data["written"])
            self.assertEqual(self.read_text(sh_path), sh_target)
            if os.name != "nt":
                self.assertTrue(os.stat(sh_path).st_mode & 0o100)
            self.assertEqual(self.read_json(lock_path)["files"][sh_rel], self.sha(sh_target))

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

    def test_upgrade_errors_and_help(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "upgrade"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("no .agents/targets.json", proc.stderr)
            proc = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "upgrade"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("targets.json", proc.stderr)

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
        self.assertIn("--write-rejects", proc.stdout)
        self.assertIn("--json", proc.stdout)
        self.assertIn("Docs: docs/12-cli-reference.md#upgrade", proc.stdout)
        self.assertIn("apply/write-rejects require a released non-dev kit", " ".join(proc.stdout.split()))
        zh = self.run_cli(["--lang", "zh-CN", "upgrade", "--help"])
        self.assertEqual(zh.returncode, 0, zh.stderr)
        self.assertIn("文档：docs/zh-CN/12-cli-reference.md#upgrade", zh.stdout)
        self.assertIn("写入/rejects 需正式非 dev kit", " ".join(zh.stdout.split()))

    def test_apply_clean_update_create_delete_override_and_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_path, targets_path = self.setup_project(tmp)
            lock = self.read_json(lock_path)
            targets = self.read_json(targets_path)
            lock["kit_version"] = "0.0.9"
            targets["kit_version"] = "0.0.9"

            update_rel = ".agents/rules/common/security.md"
            update_path = os.path.join(tmp, *update_rel.split("/"))
            with open(update_path, "w", encoding="utf-8") as handle:
                handle.write("# old security\n")
            lock["packs"]["files"][update_rel]["sha256"] = self.sha("# old security\n")
            with open(os.path.join(ROOT, *update_rel.split("/")), encoding="utf-8") as handle:
                update_target = handle.read()
            self.assertNotEqual(update_target, "# old security\n")

            create_rel = ".agents/rules/common/testing.md"
            create_path = os.path.join(tmp, *create_rel.split("/"))
            os.unlink(create_path)
            lock["packs"]["files"].pop(create_rel, None)
            with open(os.path.join(ROOT, *create_rel.split("/")), encoding="utf-8") as handle:
                create_target = handle.read()

            delete_rel = ".agents/rules/common/OLD.md"
            delete_path = os.path.join(tmp, *delete_rel.split("/"))
            delete_text = "# old removed file\n"
            with open(delete_path, "w", encoding="utf-8") as handle:
                handle.write(delete_text)
            lock["packs"]["files"][delete_rel] = {
                "sha256": self.sha(delete_text),
                "pack": "rules/common",
            }

            override_rel = ".agents/rules/common/performance.md"
            override_path = os.path.join(tmp, *override_rel.split("/"))
            override_text = "# local override\n"
            with open(override_path, "w", encoding="utf-8") as handle:
                handle.write(override_text)
            lock["packs"]["files"][override_rel] = {
                "sha256": self.sha("# old baseline\n"),
                "pack": "rules/common",
                "overridden": True,
            }
            with open(os.path.join(ROOT, *override_rel.split("/")), encoding="utf-8") as handle:
                override_target_sha = self.sha(handle.read())

            self.write_json(lock_path, lock)
            self.write_json(targets_path, targets)

            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["mode"], "apply")
            self.assertFalse(data["dry_run"])
            self.assertTrue(data["ok"])
            self.assertTrue(data["applied"])
            self.assertIn(update_rel, data["written"])
            self.assertIn(create_rel, data["written"])
            self.assertIn(".agents/kit.lock", data["written"])
            self.assertIn(".agents/targets.json", data["written"])
            self.assertIn(delete_rel, data["deleted"])
            self.assertTrue(data["lock_updated"])
            self.assertTrue(data["targets_updated"])

            with open(update_path, encoding="utf-8") as handle:
                self.assertEqual(update_target, handle.read())
            with open(create_path, encoding="utf-8") as handle:
                self.assertEqual(create_target, handle.read())
            self.assertFalse(os.path.exists(delete_path))
            with open(override_path, encoding="utf-8") as handle:
                self.assertEqual(override_text, handle.read())
            new_lock = self.read_json(lock_path)
            self.assertEqual(new_lock["kit_version"], "0.1.0")
            self.assertEqual(new_lock["packs"]["files"][override_rel]["sha256"], override_target_sha)
            self.assertTrue(new_lock["packs"]["files"][override_rel]["overridden"])
            self.assertNotIn(delete_rel, new_lock["packs"]["files"])
            self.assertEqual(self.read_json(targets_path)["kit_version"], "0.1.0")

            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(json.loads(proc.stdout)["ok"])

            # Re-applying an up-to-date project is a clean no-op.
            before_lock = self.read_text(lock_path)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["applied"])
            self.assertEqual(data["written"], [])
            self.assertEqual(data["deleted"], [])
            self.assertEqual(before_lock, self.read_text(lock_path))

            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("upgrade applied:", proc.stdout)
            zh = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "upgrade", "--to", "0.1.0"])
            self.assertEqual(zh.returncode, 0, zh.stdout + zh.stderr)
            self.assertIn("upgrade 已应用", zh.stdout)

    def test_apply_blocked_by_conflicts_and_opt_in_write_rejects(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_path, _targets_path = self.setup_project(tmp)
            lock = self.read_json(lock_path)

            conflict_rel = ".agents/rules/common/security.md"
            conflict_path = os.path.join(tmp, *conflict_rel.split("/"))
            conflict_local = "# local edit\n"
            with open(conflict_path, "w", encoding="utf-8") as handle:
                handle.write(conflict_local)
            lock["packs"]["files"][conflict_rel]["sha256"] = self.sha("# old baseline\n")
            with open(os.path.join(ROOT, *conflict_rel.split("/")), encoding="utf-8") as handle:
                conflict_target = handle.read()

            update_rel = ".agents/rules/common/testing.md"
            update_path = os.path.join(tmp, *update_rel.split("/"))
            update_old = "# old testing\n"
            with open(update_path, "w", encoding="utf-8") as handle:
                handle.write(update_old)
            lock["packs"]["files"][update_rel]["sha256"] = self.sha(update_old)

            removed_rel = ".agents/rules/common/OLD.md"
            removed_path = os.path.join(tmp, *removed_rel.split("/"))
            with open(removed_path, "w", encoding="utf-8") as handle:
                handle.write("# modified old file\n")
            lock["packs"]["files"][removed_rel] = {
                "sha256": self.sha("# old base\n"),
                "pack": "rules/common",
            }
            self.write_json(lock_path, lock)
            before_lock = self.read_text(lock_path)

            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["applied"])
            self.assertEqual(data["written"], [])
            self.assertEqual(data["deleted"], [])
            self.assertTrue(data["conflicts"])
            self.assertFalse(os.path.exists(conflict_path + ".rej"))
            self.assertEqual(before_lock, self.read_text(lock_path))
            with open(update_path, encoding="utf-8") as handle:
                self.assertEqual(update_old, handle.read())
            with open(conflict_path, encoding="utf-8") as handle:
                self.assertEqual(conflict_local, handle.read())

            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--write-rejects", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["mode"], "write-rejects")
            self.assertFalse(data["applied"])
            self.assertEqual([item["path"] for item in data["rejects"]], [conflict_rel])
            reject_path = conflict_path + ".rej"
            self.assertTrue(os.path.isfile(reject_path))
            with open(reject_path, encoding="utf-8") as handle:
                self.assertEqual(conflict_target, handle.read())
            self.assertTrue(
                any(item["path"] == removed_rel for item in data["rejects_skipped"]),
                data["rejects_skipped"],
            )
            with open(conflict_path, encoding="utf-8") as handle:
                self.assertEqual(conflict_local, handle.read())
            with open(update_path, encoding="utf-8") as handle:
                self.assertEqual(update_old, handle.read())
            self.assertEqual(before_lock, self.read_text(lock_path))

            # Re-writing identical rejects is an idempotent operation.
            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--write-rejects", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["written"], [])
            human = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--write-rejects"])
            self.assertEqual(human.returncode, 0, human.stdout + human.stderr)
            self.assertIn("upgrade reject candidates", human.stdout)
            self.assertIn("wrote reject candidate", human.stdout)
            human_blocked = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0"])
            self.assertEqual(human_blocked.returncode, 1, human_blocked.stdout + human_blocked.stderr)
            self.assertIn("upgrade blocked:", human_blocked.stdout)

    def test_upgrade_apply_rolls_back_partial_writes_and_deletes_on_failure(self):
        from unittest import mock

        if ROOT not in sys.path:
            sys.path.insert(0, ROOT)
        from agents_kit.config import ConfigError
        from agents_kit.i18n import Translator
        from agents_kit.services.upgrade import apply_upgrade
        from agents_kit.transaction import ApplyTransaction

        with tempfile.TemporaryDirectory() as tmp:
            lock_path, targets_path = self.setup_project(tmp)
            lock = self.read_json(lock_path)
            targets = self.read_json(targets_path)
            lock["kit_version"] = "0.0.9"
            targets["kit_version"] = "0.0.9"

            update_rel = ".agents/rules/common/security.md"
            update_path = os.path.join(tmp, *update_rel.split("/"))
            update_old = "# old security v0\n"
            with open(update_path, "w", encoding="utf-8") as handle:
                handle.write(update_old)
            lock["packs"]["files"][update_rel]["sha256"] = self.sha(update_old)

            create_rel = ".agents/rules/common/testing.md"
            create_path = os.path.join(tmp, *create_rel.split("/"))
            os.unlink(create_path)
            lock["packs"]["files"].pop(create_rel, None)

            delete_rel = ".agents/rules/common/OLD.md"
            delete_path = os.path.join(tmp, *delete_rel.split("/"))
            delete_text = "# old removed file\n"
            with open(delete_path, "w", encoding="utf-8") as handle:
                handle.write(delete_text)
            lock["packs"]["files"][delete_rel] = {
                "sha256": self.sha(delete_text),
                "pack": "rules/common",
            }
            self.write_json(lock_path, lock)
            self.write_json(targets_path, targets)
            before_lock = self.read_text(lock_path)
            before_targets = self.read_text(targets_path)

            with mock.patch.object(
                ApplyTransaction, "delete", side_effect=OSError("simulated delete failure")
            ):
                with self.assertRaises(ConfigError) as caught:
                    apply_upgrade(tmp, Translator("en"), to_version="0.1.0", dev_mode=False)
            self.assertIn("simulated delete failure", str(caught.exception))
            with open(update_path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), update_old)
            self.assertFalse(os.path.exists(create_path))
            with open(delete_path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), delete_text)
            self.assertEqual(before_lock, self.read_text(lock_path))
            self.assertEqual(before_targets, self.read_text(targets_path))
            for _, _, names in os.walk(tmp):
                for name in names:
                    self.assertNotIn(".agents-kit-", name)
                    self.assertFalse(name.endswith(".tmp"))

    def test_upgrade_repairs_mode_only_drift(self):
        if os.name == "nt":
            self.skipTest("POSIX mode semantics")
        with tempfile.TemporaryDirectory() as tmp:
            lock_path, _targets_path = self.setup_project(tmp)
            pack_rel = ".agents/rules/common/security.md"
            pack_path = os.path.join(tmp, *pack_rel.split("/"))
            os.chmod(pack_path, 0o600)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            action = [item for item in data["actions"] if item["path"] == pack_rel][0]
            self.assertEqual(action["action"], "update")
            self.assertIn("mode", action["reason"])
            self.assertEqual(action["local_mode"], 0o600)
            self.assertEqual(action["new_mode"], 0o644)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertIn(pack_rel, data["written"])
            self.assertEqual(os.stat(pack_path).st_mode & 0o777, 0o644)

            lock = self.read_json(lock_path)
            template_rel = next(
                rel for rel in sorted(lock.get("files") or {}) if rel.endswith("mcp-launch.sh")
            )
            template_path = os.path.join(tmp, *template_rel.split("/"))
            self.assertEqual(os.stat(template_path).st_mode & 0o777, 0o755)
            with open(template_path, "rb") as handle:
                before = handle.read()
            os.chmod(template_path, 0o600)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            action = [item for item in data["actions"] if item["path"] == template_rel][0]
            self.assertEqual(action["action"], "update")
            self.assertEqual(action["source"], "template")
            self.assertIn("mode", action["reason"])
            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn(template_rel, json.loads(proc.stdout)["written"])
            self.assertEqual(os.stat(template_path).st_mode & 0o777, 0o755)
            with open(template_path, "rb") as handle:
                self.assertEqual(handle.read(), before)

    def test_apply_dev_mode_flags_and_forbidden_path_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_path, targets_path = self.setup_project(tmp)
            proc = self.run_cli(
                ["--repo", tmp, "upgrade", "--to", "0.1.0", "--json"],
                env_extra={"AGENTS_KIT_DEV": ROOT},
            )
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["ok"])
            self.assertIn("non-dev", data["error"])
            proc = self.run_cli(
                ["--repo", tmp, "upgrade", "--to", "0.1.0", "--write-rejects", "--json"],
                env_extra={"AGENTS_KIT_DEV": ROOT},
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("non-dev", json.loads(proc.stdout)["error"])
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--write-rejects"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("cannot be combined", proc.stderr)

            # Forbidden target: guard fails before any write, including other updates.
            targets = self.read_json(targets_path)
            security_rel = ".agents/rules/common/security.md"
            testing_rel = ".agents/rules/common/testing.md"
            targets["forbidden_paths"] = [security_rel]
            self.write_json(targets_path, targets)
            lock = self.read_json(lock_path)
            for rel, text in ((security_rel, "# old security\n"), (testing_rel, "# old testing\n")):
                with open(os.path.join(tmp, *rel.split("/")), "w", encoding="utf-8") as handle:
                    handle.write(text)
                lock["packs"]["files"][rel]["sha256"] = self.sha(text)
            self.write_json(lock_path, lock)
            before_lock = self.read_text(lock_path)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--to", "0.1.0", "--json"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["ok"])
            self.assertIn("forbidden", data["error"])
            with open(os.path.join(tmp, *testing_rel.split("/")), encoding="utf-8") as handle:
                self.assertEqual("# old testing\n", handle.read())
            self.assertEqual(before_lock, self.read_text(lock_path))


if __name__ == "__main__":
    unittest.main()
