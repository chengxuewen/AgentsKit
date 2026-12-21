import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agents_kit.config import ConfigError, load_lock, load_targets  # noqa: E402
from agents_kit.guard import GuardError, check_write_target, is_forbidden  # noqa: E402
from agents_kit.model import Finding, LockFile, PlannedFile, ProjectConfig, TargetSpec  # noqa: E402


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
