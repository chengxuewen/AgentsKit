import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agents_kit.config import ConfigError, load_lock, load_targets, load_targets_from_path  # noqa: E402
from agents_kit.guard import GuardError, check_write_target, is_forbidden  # noqa: E402
from agents_kit.model import Finding, LockFile, PlannedFile, ProjectConfig, RenderPlan, TargetSpec  # noqa: E402
from agents_kit.plan import apply_plan  # noqa: E402
from agents_kit.services.adopt import run_adopt  # noqa: E402


class ModelGuardTest(unittest.TestCase):
    def test_forbidden_path_matching(self):
        self.assertTrue(is_forbidden(".claude/skills/foo", [".claude/skills"]))
        self.assertTrue(is_forbidden("CODEBUDDY.md", ["CODEBUDDY.md"]))
        self.assertFalse(is_forbidden("CLAUDE.md", [".claude/skills"]))

    def test_guard_rejects_traversal_and_absolute(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(GuardError):
                check_write_target(tmp, "../escape", [])
            with self.assertRaises(GuardError):
                check_write_target(tmp, "/abs/path", [])
            with self.assertRaises(GuardError):
                check_write_target(tmp, ".cursor/skills/x", [".cursor/skills"])

    def test_guard_rejects_symlink_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = os.path.join(tmp, "real")
            os.makedirs(real)
            try:
                os.symlink(real, os.path.join(tmp, "linkdir"))
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is not available on this platform")
            with self.assertRaises(GuardError):
                check_write_target(tmp, "linkdir/file.txt", [])

    def test_load_targets_and_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            with open(os.path.join(tmp, ".agents", "targets.json"), "w", encoding="utf-8") as handle:
                json.dump({"schema": 3, "kit_version": "0.1.0", "hosts": [{"label": "opencode", "kind": "opencode"}]}, handle)
            with open(os.path.join(tmp, ".agents", "kit.lock"), "w", encoding="utf-8") as handle:
                json.dump({"schema": 1, "kit_version": "0.1.0", "files": {}}, handle)
            cfg, path, legacy = load_targets(tmp)
            self.assertEqual(cfg.schema, 3)
            self.assertEqual(cfg.locale, "en")
            self.assertFalse(legacy)
            self.assertEqual(len(cfg.hosts), 1)
            lock = load_lock(tmp)
            self.assertEqual(lock.kit_version, "0.1.0")

    def test_lock_schema_rejects_boolean_and_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            lock_path = os.path.join(tmp, ".agents", "kit.lock")
            with open(lock_path, "w", encoding="utf-8") as handle:
                json.dump({"schema": True, "kit_version": "0.1.0", "files": {}}, handle)
            with self.assertRaises(ConfigError):
                load_lock(tmp)
            with open(lock_path, "w", encoding="utf-8") as handle:
                json.dump({"schema": 2, "kit_version": "0.1.0", "files": {}}, handle)
            with self.assertRaises(ConfigError):
                load_lock(tmp)

    def test_legacy_targets_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "scripts", "agents"))
            with open(os.path.join(tmp, "scripts", "agents", "agent-targets.json"), "w", encoding="utf-8") as handle:
                json.dump({"targets": [{"label": "opencode"}]}, handle)
            cfg, path, legacy = load_targets(tmp)
            self.assertTrue(legacy)
            self.assertEqual(cfg.hosts[0].label, "opencode")

    def test_invalid_config_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            with open(os.path.join(tmp, ".agents", "targets.json"), "w", encoding="utf-8") as handle:
                json.dump({"schema": 3, "hosts": "bad"}, handle)
            with self.assertRaises(ConfigError):
                load_targets(tmp)

    def test_targets_schema_newer_than_supported_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            path = os.path.join(tmp, ".agents", "targets.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"schema": 4, "hosts": []}, handle)
            with self.assertRaises(ConfigError):
                load_targets_from_path(path)

    def test_adopt_preserves_unknown_fields_and_reports_post_migration(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "scripts", "agents"))
            legacy_path = os.path.join(tmp, "scripts", "agents", "agent-targets.json")
            with open(legacy_path, "w", encoding="utf-8") as handle:
                json.dump(
                    {
                        "targets": [{"label": "opencode", "kind": "opencode", "custom_host": 1}],
                        "custom_top_level": {"keep": True},
                    },
                    handle,
                )
            result = run_adopt(tmp, check=False, write=True)
            self.assertIn(".agents/targets.json", result["written"])
            with open(os.path.join(tmp, ".agents", "targets.json"), encoding="utf-8") as handle:
                migrated = json.loads(handle.read())
            self.assertEqual(migrated["schema"], 3)
            self.assertEqual(migrated["custom_top_level"], {"keep": True})
            self.assertNotIn("targets", migrated)
            self.assertEqual(migrated["hosts"][0]["custom_host"], 1)
            self.assertFalse(result["targets"]["legacy"])
            self.assertFalse(result["migratable"])

    def test_apply_plan_writes_and_leaves_no_temp_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = RenderPlan(files=[PlannedFile(".mcp.json", "{}\n"), PlannedFile("nested/file.txt", "ok\n")])
            written = apply_plan(tmp, plan)
            self.assertEqual(written, [".mcp.json", "nested/file.txt"])
            with open(os.path.join(tmp, ".mcp.json"), encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "{}\n")
            with open(os.path.join(tmp, "nested", "file.txt"), encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "ok\n")
            for _, _, names in os.walk(tmp):
                for name in names:
                    self.assertNotIn(".agents-kit-", name)
                    self.assertFalse(name.endswith(".tmp"))

    def test_apply_plan_preflight_rejects_directory_targets_without_partial_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "somedir"))
            plan = RenderPlan(files=[PlannedFile("first.txt", "one\n"), PlannedFile("somedir", "two\n")])
            with self.assertRaises(GuardError):
                apply_plan(tmp, plan)
            self.assertFalse(os.path.exists(os.path.join(tmp, "first.txt")))
            link_plan = RenderPlan(
                files=[
                    PlannedFile("first-link.txt", "one\n"),
                    PlannedFile("somedir", "/tmp", policy="symlink"),
                ]
            )
            with self.assertRaises(GuardError):
                apply_plan(tmp, link_plan)
            self.assertFalse(os.path.exists(os.path.join(tmp, "first-link.txt")))

    def test_apply_plan_skips_unchanged_and_reports_only_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = RenderPlan(files=[PlannedFile("same.txt", "one\n")])
            self.assertEqual(apply_plan(tmp, plan), ["same.txt"])
            target = os.path.join(tmp, "same.txt")
            mtime = os.stat(target).st_mtime_ns
            self.assertEqual(apply_plan(tmp, plan), [])
            self.assertEqual(os.stat(target).st_mtime_ns, mtime)
            changed = RenderPlan(files=[PlannedFile("same.txt", "two\n")])
            self.assertEqual(apply_plan(tmp, changed, dry_run=True), ["same.txt"])
            with open(target, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "one\n")
            self.assertEqual(apply_plan(tmp, changed), ["same.txt"])
            with open(target, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "two\n")

    def test_apply_plan_rolls_back_on_mid_plan_write_failure(self):
        from unittest import mock

        with tempfile.TemporaryDirectory() as tmp:
            existing = os.path.join(tmp, "first.txt")
            with open(existing, "w", encoding="utf-8") as handle:
                handle.write("old\n")
            if os.name != "nt":
                os.chmod(existing, 0o600)
            plan = RenderPlan(
                files=[
                    PlannedFile("first.txt", "new\n"),
                    PlannedFile("nested/second.txt", "two\n"),
                    PlannedFile("fail.txt", "boom\n"),
                ]
            )
            real_replace = os.replace

            def flaky_replace(src, dst):
                if dst.endswith("fail.txt"):
                    raise OSError("simulated write failure")
                return real_replace(src, dst)

            with mock.patch("agents_kit.transaction.os.replace", side_effect=flaky_replace):
                with self.assertRaises(OSError):
                    apply_plan(tmp, plan)
            with open(existing, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "old\n")
            if os.name != "nt":
                self.assertEqual(os.stat(existing).st_mode & 0o777, 0o600)
            self.assertFalse(os.path.exists(os.path.join(tmp, "nested", "second.txt")))
            self.assertFalse(os.path.exists(os.path.join(tmp, "nested")))
            self.assertFalse(os.path.exists(os.path.join(tmp, "fail.txt")))
            for _, _, names in os.walk(tmp):
                for name in names:
                    self.assertNotIn(".agents-kit-", name)
                    self.assertFalse(name.endswith(".tmp"))

    def test_apply_plan_rolls_back_replaced_symlink_on_failure(self):
        from unittest import mock

        with tempfile.TemporaryDirectory() as tmp:
            link = os.path.join(tmp, "link.txt")
            try:
                os.symlink("old-target", link)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is not available on this platform")
            plan = RenderPlan(
                files=[
                    PlannedFile("link.txt", "new-target", policy="symlink"),
                    PlannedFile("fail.txt", "boom\n"),
                ]
            )
            real_replace = os.replace

            def flaky_replace(src, dst):
                if dst.endswith("fail.txt"):
                    raise OSError("simulated write failure")
                return real_replace(src, dst)

            with mock.patch("agents_kit.transaction.os.replace", side_effect=flaky_replace):
                with self.assertRaises(OSError):
                    apply_plan(tmp, plan)
            self.assertTrue(os.path.islink(link))
            self.assertEqual(os.readlink(link), "old-target")
            self.assertFalse(os.path.exists(os.path.join(tmp, "fail.txt")))

    def test_model_serialization(self):
        f = Finding("DRIFT", "error", ".mcp.json", "drift")
        self.assertEqual(f.to_dict()["code"], "DRIFT")
        pf = PlannedFile(".mcp.json", "{}\n")
        self.assertEqual(pf.path, ".mcp.json")
        lock = LockFile(kit_version="1.0.0")
        self.assertEqual(lock.to_dict()["schema"], 1)
        cfg = ProjectConfig(hosts=[TargetSpec("opencode", "opencode", True)])
        self.assertEqual(len(cfg.enabled_hosts()), 1)


if __name__ == "__main__":
    unittest.main()
