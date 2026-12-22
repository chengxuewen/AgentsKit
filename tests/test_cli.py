import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = ROOT


class CliTest(unittest.TestCase):
    def run_cli(self, args, env_extra=None, cwd=None):
        env = dict(os.environ)
        env["PYTHONPATH"] = SRC + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env.pop("AGENTS_KIT_DEV", None)
        env.pop("AGENTS_KIT_BIN", None)
        env.pop("AGENTS_KIT_FORBID_DEV", None)
        if env_extra:
            env.update(env_extra)
        return subprocess.run(
            [sys.executable, "-m", "agents_kit"] + list(args),
            cwd=cwd or ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

    def test_version(self):
        proc = self.run_cli(["--version"])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("agents-kit 0.1.0", proc.stdout)

    def test_status_json_uninitialized(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["status", "--json", "--repo", tmp])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["tool"]["name"], "agents-kit")
            self.assertEqual(data["tool"]["version"], "0.1.0")
            self.assertFalse(data["initialized"])
            self.assertEqual(data["errors"], [])

    def test_doctor_json_runs(self):
        proc = self.run_cli(["doctor", "--json", "--repo", ROOT])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        names = [c["name"] for c in data["checks"]]
        self.assertIn("python>=3.8", names)
        self.assertIn("git_repo", names)

    def test_unimplemented_command_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["sync", "--repo", tmp])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("not implemented", proc.stderr)

    def test_forbid_dev_blocks_override(self):
        proc = self.run_cli(
            ["status", "--json", "--repo", ROOT],
            env_extra={"AGENTS_KIT_DEV": ROOT, "AGENTS_KIT_FORBID_DEV": "1"},
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("AGENTS_KIT_FORBID_DEV", proc.stderr)

    def test_dev_mode_banner(self):
        proc = self.run_cli(
            ["status", "--json", "--repo", ROOT],
            env_extra={"AGENTS_KIT_DEV": ROOT},
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("[agents-kit DEV]", proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["tool"]["source"], "dev")

    def test_default_locale_is_english(self):
        proc = self.run_cli(["status", "--repo", ROOT])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("repo:", proc.stdout)
        self.assertIn("initialized:", proc.stdout)

    def test_lang_flag_switches_to_chinese(self):
        proc = self.run_cli(["--lang", "zh-CN", "status", "--repo", ROOT])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("仓库：", proc.stdout)
        self.assertIn("已初始化：", proc.stdout)

    def test_env_lang_switches_to_chinese(self):
        proc = self.run_cli(["doctor", "--repo", ROOT], env_extra={"AGENTS_KIT_LANG": "zh-CN"})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("通过", proc.stdout)

    def test_chinese_help(self):
        proc = self.run_cli(["--lang", "zh-CN", "--help"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("仓库内 Agent 治理单源工具包", proc.stdout)
        self.assertIn("分层工作流模型", proc.stdout)
        self.assertIn("deliver-feature", proc.stdout)

    def test_help_describes_layered_workflow_model(self):
        proc = self.run_cli(["--help"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Layered workflow model", proc.stdout)
        normalized = " ".join(re.sub(r"-\s*\n\s*", "-", proc.stdout).split())
        for workflow in (
            "deliver-feature", "review-change", "debug-fix", "refactor-architecture",
            "ui-delivery", "security-release", "research-decide", "docs-governance",
        ):
            self.assertIn(workflow, normalized)
        self.assertIn("automatically installs its required specialist skill packs", normalized)
        proc = self.run_cli(["packs", "install", "--help"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("workflow skill packs also install required specialist skill packs", proc.stdout)

    def test_chinese_error_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--lang", "zh-CN", "sync", "--repo", tmp])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("尚未实现", proc.stderr)

    def test_unimplemented_flags_exit_2_without_side_effects(self):
        with tempfile.TemporaryDirectory() as tmp:
            cases = [
                (["--repo", tmp, "init", "--with-hooks"], "--with-hooks"),
                (["--repo", tmp, "sync", "--worktrees"], "--worktrees"),
                (["--repo", tmp, "check", "--staged"], "--staged"),
                (["--repo", tmp, "check", "--worktrees"], "--worktrees"),
                (["--repo", tmp, "status", "-v"], "--verbose"),
                (["-v", "--repo", tmp, "status"], "--verbose"),
            ]
            for args, flag in cases:
                proc = self.run_cli(args)
                self.assertEqual(proc.returncode, 2, (args, proc.stdout, proc.stderr))
                self.assertIn("not implemented", proc.stderr.lower(), args)
                self.assertIn(flag, proc.stderr, args)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents")))
            proc = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "check", "--staged"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("尚未实现", proc.stderr)

    def test_adopt_conflict_and_placeholder_commands_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "adopt", "--check", "--write"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("mutually exclusive", proc.stderr)
            for args in (["--repo", tmp, "upgrade"], ["--repo", tmp, "dev"]):
                proc = self.run_cli(args)
                self.assertEqual(proc.returncode, 2, args)
                self.assertIn("not implemented", proc.stderr.lower())
            proc = self.run_cli(["--repo", tmp, "dev", "install-cache"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("artifact path is required", proc.stderr.lower())
            proc = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "upgrade"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("尚未实现", proc.stderr)

    def test_i18n_catalog_keys_and_placeholders_are_aligned(self):
        if SRC not in sys.path:
            sys.path.insert(0, SRC)
        from agents_kit.i18n import CATALOG
        en = CATALOG["en"]
        zh = CATALOG["zh-CN"]
        self.assertEqual(set(en.keys()), set(zh.keys()), "i18n catalog keys differ")
        placeholder = re.compile(r"\{([a-zA-Z0-9_]+)\}")
        for key in sorted(en):
            self.assertEqual(set(placeholder.findall(en[key])), set(placeholder.findall(zh[key])), key)

    def test_unknown_locale_falls_back_to_english(self):
        proc = self.run_cli(["--lang", "fr", "status", "--repo", ROOT])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("unknown locale", proc.stderr)
        self.assertIn("repo:", proc.stdout)


if __name__ == "__main__":
    unittest.main()
