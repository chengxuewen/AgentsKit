import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = ROOT
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tests._support import run_cli as _shared_run_cli  # noqa: E402


class CliTest(unittest.TestCase):
    def run_cli(self, args, env_extra=None, cwd=None):
        return _shared_run_cli(args, env_extra=env_extra, cwd=cwd)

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
            self.assertEqual(data["errors"], 0)
            self.assertEqual(data["error_messages"], [])
            self.assertFalse(data["mcp"]["config_present"])
            self.assertEqual(data["mcp"]["total"], 0)
            self.assertEqual(data["mcp"]["enabled"], [])
            proc = self.run_cli(["status", "--repo", tmp])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("mcp: not configured", proc.stdout)

    def test_doctor_json_runs(self):
        proc = self.run_cli(["doctor", "--json", "--repo", ROOT])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        names = [c["name"] for c in data["checks"]]
        self.assertIn("python>=3.8", names)
        self.assertIn("git_repo", names)

    def test_sync_uninitialized_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["sync", "--repo", tmp])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("no .agents/targets.json", proc.stderr)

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

    def test_dev_mode_banner_from_agents_kit_bin(self):
        proc = self.run_cli(
            ["status", "--json", "--repo", ROOT],
            env_extra={"AGENTS_KIT_BIN": "/tmp/agents-kit-test.pyz"},
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("[agents-kit DEV]", proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["tool"]["source"], "dev")
        self.assertEqual(data["tool"]["path"], "/tmp/agents-kit-test.pyz")

    def test_adopt_invalid_targets_fails_closed_on_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".agents"))
            with open(os.path.join(tmp, ".agents", "targets.json"), "w", encoding="utf-8") as handle:
                json.dump({"schema": 3, "hosts": [], "packs": 123}, handle)
            proc = self.run_cli(["--repo", tmp, "adopt", "--write"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("invalid targets config", proc.stderr)
            proc = self.run_cli(["--repo", tmp, "adopt", "--check"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("error:", proc.stdout)

    def test_init_with_root_docs_creates_agents_md_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init", "--with-root-docs"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            agents_md = os.path.join(tmp, "AGENTS.md")
            self.assertTrue(os.path.isfile(agents_md))
            with open(agents_md, encoding="utf-8") as handle:
                content = handle.read()
            self.assertIn("<!-- BEGIN:agents-skills -->", content)
            self.assertIn("<!-- BEGIN:agents-memory -->", content)
            self.assertNotIn("{{", content)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(json.loads(proc.stdout)["ok"])

        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "AGENTS.md"), "w", encoding="utf-8") as handle:
                handle.write("# Existing\n")
            proc = self.run_cli(["--repo", tmp, "init", "--with-root-docs"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("AGENTS.md already exists", proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "targets.json")))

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

    def test_help_sections_examples_compact_options_and_v_alias(self):
        proc = self.run_cli(["--help"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Commands:", proc.stdout)
        self.assertIn("Examples:", proc.stdout)
        self.assertIn("Documentation:", proc.stdout)
        self.assertIn("Exit codes:", proc.stdout)
        flat = " ".join(proc.stdout.split())
        self.assertIn("P-mode source/target/config path overrides used by sync/check", flat)
        self.assertIn("Layered workflow model:", proc.stdout)
        self.assertIn("apply requires a released non-dev kit", flat)
        sync_help = self.run_cli(["sync", "--help"])
        self.assertEqual(sync_help.returncode, 0, sync_help.stderr)
        sync_flat = " ".join(sync_help.stdout.split())
        self.assertIn("Examples:", sync_help.stdout)
        self.assertIn("Docs: docs/12-cli-reference.md#sync", sync_help.stdout)
        self.assertIn("see `agents-kit -h`", sync_flat)
        self.assertNotIn("P-mode source/target/config path overrides used by sync/check", sync_flat)
        packs_help = self.run_cli(["packs", "install", "--help"])
        self.assertEqual(packs_help.returncode, 0, packs_help.stderr)
        self.assertIn("Examples:", packs_help.stdout)
        self.assertIn("Docs: docs/12-cli-reference.md#packs-install", packs_help.stdout)
        upgrade_help = self.run_cli(["upgrade", "--help"])
        self.assertEqual(upgrade_help.returncode, 0, upgrade_help.stderr)
        self.assertIn("dry-run", upgrade_help.stdout)
        self.assertIn("Docs: docs/12-cli-reference.md#upgrade", upgrade_help.stdout)
        zh = self.run_cli(["--lang", "zh-CN", "--help"])
        self.assertEqual(zh.returncode, 0, zh.stderr)
        for token in ("命令:", "示例：", "文档：", "退出码：", "分层工作流模型"):
            self.assertIn(token, zh.stdout)
        zh_sync = self.run_cli(["--lang", "zh-CN", "sync", "--help"])
        self.assertEqual(zh_sync.returncode, 0, zh_sync.stderr)
        self.assertIn("示例：", zh_sync.stdout)
        self.assertIn("文档：docs/zh-CN/12-cli-reference.md#sync", zh_sync.stdout)
        self.assertIn("显示帮助信息并退出", zh_sync.stdout)
        zh_upgrade = self.run_cli(["--lang", "zh-CN", "upgrade", "--help"])
        self.assertEqual(zh_upgrade.returncode, 0, zh_upgrade.stderr)
        self.assertIn("写入/rejects 需正式非 dev kit", " ".join(zh_upgrade.stdout.split()))
        self.assertIn("文档：docs/zh-CN/12-cli-reference.md#upgrade", zh_upgrade.stdout)
        short_version = self.run_cli(["-V"])
        self.assertEqual(short_version.returncode, 0, short_version.stderr)
        self.assertIn("agents-kit 0.1.0", short_version.stdout)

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
            self.assertIn("请先运行 agents-kit init", proc.stderr)

    def test_verbose_and_init_with_hooks(self):
        proc = self.run_cli(["--repo", ROOT, "-v", "status", "--json"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("verbose: tool=", proc.stderr)
        self.assertIn("verbose: repo=", proc.stderr)
        self.assertIn("command=status", proc.stderr)
        json.loads(proc.stdout)
        proc = self.run_cli(["--lang", "zh-CN", "--repo", ROOT, "status", "-v"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("详细：工具=", proc.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init", "--with-hooks"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("hook: .githooks/pre-commit", proc.stdout)
            hook_path = os.path.join(tmp, ".githooks", "pre-commit")
            self.assertTrue(os.path.isfile(hook_path))
            with open(hook_path, encoding="utf-8") as handle:
                hook = handle.read()
            self.assertIn("check --staged", hook)
            self.assertIn("AGENTS_KIT_DEV", hook)
            if os.name != "nt":
                self.assertTrue(os.stat(hook_path).st_mode & 0o100)
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".githooks"))
            with open(os.path.join(tmp, ".githooks", "pre-commit"), "w", encoding="utf-8") as handle:
                handle.write("existing hook\n")
            proc = self.run_cli(["--repo", tmp, "init", "--with-hooks"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("refusing to overwrite", proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents")))

    def test_cli_output_survives_non_ascii_stdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "仓库-é")
            os.makedirs(repo)
            proc = self.run_cli(
                ["--repo", repo, "--lang", "zh-CN", "init"],
                env_extra={"PYTHONIOENCODING": "ascii"},
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)

    def test_worktrees_non_ascii_paths_and_nul_parsing(self):
        from agents_kit.gitutil import _parse_worktree_paths, worktree_project_roots

        parsed = _parse_worktree_paths(
            "worktree /tmp/a\x00HEAD abc\x00\x00worktree /tmp/line\nbreak\x00HEAD def\x00\x00"
        )
        self.assertEqual(parsed, ["/tmp/a", "/tmp/line\nbreak"])

        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "仓库-é")
            os.makedirs(repo)
            init = subprocess.run(["git", "init", "-q", repo], capture_output=True, text=True)
            if init.returncode != 0:
                self.skipTest("git not available")
            with open(os.path.join(repo, "seed.txt"), "w", encoding="utf-8") as handle:
                handle.write("seed\n")
            hooks = os.path.join(repo, "no-hooks")
            os.makedirs(hooks, exist_ok=True)
            git_base = [
                "git",
                "-C",
                repo,
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.com",
                "-c",
                "core.hooksPath=" + hooks,
            ]
            self.assertEqual(subprocess.run(git_base + ["add", "seed.txt"], capture_output=True).returncode, 0)
            commit = subprocess.run(git_base + ["commit", "-q", "-m", "chore(test): seed"], capture_output=True, text=True)
            if commit.returncode != 0:
                self.skipTest("git commit unavailable: %s" % commit.stderr)
            linked = os.path.join(tmp, "linked-工作树")
            add = subprocess.run(
                git_base + ["worktree", "add", "-q", "-b", "linked-分支", linked, "HEAD"],
                capture_output=True,
                text=True,
            )
            if add.returncode != 0:
                self.skipTest("git worktree unavailable: %s" % add.stderr)
            roots = worktree_project_roots(repo)
            expected = {os.path.realpath(repo), os.path.realpath(linked)}
            self.assertEqual({os.path.realpath(root) for root in roots}, expected)

    def test_gitattributes_enforces_lf(self):
        path = os.path.join(ROOT, ".gitattributes")
        self.assertTrue(os.path.isfile(path))
        with open(path, encoding="utf-8") as handle:
            lines = [line.strip() for line in handle if line.strip()]
        self.assertIn("* text=auto eol=lf", lines)
        self.assertIn("*.sh text eol=lf", lines)
        self.assertIn("*.cmd text eol=lf", lines)

    def test_check_and_sync_worktrees(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "check", "--worktrees"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("worktree list", proc.stderr)
            proc = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "sync", "--worktrees"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("worktree 列表", proc.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            init = subprocess.run(["git", "init", "-q", tmp], capture_output=True, text=True)
            if init.returncode != 0:
                self.skipTest("git not available")
            proc = self.run_cli(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            hooks = os.path.join(tmp, "no-hooks")
            os.makedirs(hooks, exist_ok=True)

            clean_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

            def git(*args, cwd=None):
                return subprocess.run(
                    [
                        "git", "-C", cwd or tmp,
                        "-c", "user.name=Test", "-c", "user.email=test@example.com",
                        "-c", "core.hooksPath=" + hooks,
                    ] + list(args),
                    capture_output=True,
                    text=True,
                    env=clean_env,
                )

            self.assertEqual(git("add", "-A").returncode, 0)
            commit = git("commit", "-q", "-m", "chore(test): seed worktree fixture")
            self.assertEqual(commit.returncode, 0, commit.stderr)
            linked = os.path.join(tmp, "linked")
            add = git("worktree", "add", "-q", "-b", "linked-branch", linked, "HEAD")
            if add.returncode != 0:
                self.skipTest("git worktree unavailable: %s" % add.stderr)

            proc = self.run_cli(["--repo", tmp, "check", "--worktrees", "--staged"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("cannot be combined", proc.stderr)

            proc = self.run_cli(["--repo", tmp, "check", "--worktrees", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(len(data["worktrees"]), 2)
            paths = {os.path.realpath(item["worktree"]) for item in data["worktrees"]}
            self.assertIn(os.path.realpath(tmp), paths)
            self.assertIn(os.path.realpath(linked), paths)

            linked_mcp = os.path.join(linked, ".mcp.json")
            with open(linked_mcp, encoding="utf-8") as handle:
                mcp = json.load(handle)
            mcp["mcpServers"]["local-codegraph"]["args"] = ["linked-tampered"]
            with open(linked_mcp, "w", encoding="utf-8") as handle:
                json.dump(mcp, handle, indent=2)
                handle.write("\n")

            proc = self.run_cli(["--repo", tmp, "check", "--worktrees", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertFalse(data["ok"])
            by_wt = {os.path.realpath(item["worktree"]): item for item in data["worktrees"]}
            self.assertTrue(by_wt[os.path.realpath(tmp)]["ok"])
            self.assertFalse(by_wt[os.path.realpath(linked)]["ok"])
            self.assertIn("MCP_DRIFT", [f["code"] for f in by_wt[os.path.realpath(linked)]["findings"]])
            self.assertTrue(all("worktree" in f for f in data["findings"]))

            proc = self.run_cli(["--repo", tmp, "sync", "--worktrees", "--dry-run"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(proc.stdout.count("worktree:"), 2)
            self.assertIn("would write .mcp.json", proc.stdout)
            with open(linked_mcp, encoding="utf-8") as handle:
                self.assertIn("linked-tampered", handle.read())

            proc = self.run_cli(["--repo", tmp, "sync", "--worktrees"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(proc.stdout.count("worktree:"), 2)
            self.assertIn("wrote .mcp.json", proc.stdout)
            proc = self.run_cli(["--repo", tmp, "check", "--worktrees", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            human = self.run_cli(["--repo", tmp, "check", "--worktrees"])
            self.assertEqual(human.returncode, 0, human.stdout + human.stderr)
            self.assertEqual(human.stdout.count("worktree:"), 2)
            self.assertIn("MCP_PIXI_MANIFEST_MISSING", human.stdout)

    def test_adopt_conflict_and_dev_usage_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "adopt", "--check", "--write"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("mutually exclusive", proc.stderr)
            for args in (["--repo", tmp, "dev"], ["--lang", "zh-CN", "--repo", tmp, "dev"]):
                proc = self.run_cli(args)
                self.assertEqual(proc.returncode, 2, args)
                self.assertIn("install-cache", proc.stderr)
            proc = self.run_cli(["--repo", tmp, "upgrade"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("targets.json", proc.stderr)
            proc = self.run_cli(["--repo", tmp, "dev", "install-cache"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("artifact path is required", proc.stderr.lower())
            proc = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "upgrade"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("targets.json", proc.stderr)

    def test_doctor_validates_configs_and_fresh_init_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            git = subprocess.run(["git", "init", "-q", tmp], capture_output=True, text=True)
            if git.returncode != 0:
                self.skipTest("git not available")
            proc = self.run_cli(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            proc = self.run_cli(["--repo", tmp, "doctor", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            checks = {c["name"]: c for c in data["checks"]}
            self.assertTrue(data["ok"], data)
            self.assertTrue(checks["targets_valid"]["ok"])
            self.assertTrue(checks["lock_valid"]["ok"])
            self.assertTrue(checks["mcp_config_valid"]["ok"])
            self.assertTrue(checks["kit_lock_present"].get("optional"))
            self.assertFalse(checks["kit_lock_present"]["ok"])
            self.assertTrue(checks["lock_valid"].get("optional"))

            targets_path = os.path.join(tmp, ".agents", "targets.json")
            with open(targets_path, encoding="utf-8") as handle:
                targets = json.load(handle)
            bad_targets = dict(targets)
            bad_targets["packs"] = 123
            with open(targets_path, "w", encoding="utf-8") as handle:
                json.dump(bad_targets, handle)
            proc = self.run_cli(["--repo", tmp, "doctor", "--json"])
            data = json.loads(proc.stdout)
            checks = {c["name"]: c for c in data["checks"]}
            self.assertFalse(data["ok"])
            self.assertFalse(checks["targets_valid"]["ok"])
            self.assertIn("invalid targets config", checks["targets_valid"]["detail"])
            self.assertTrue(checks["memory"]["ok"])
            self.assertTrue(checks["memory"].get("optional"))
            proc = self.run_cli(["--repo", tmp, "status"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("errors:", proc.stdout)
            self.assertIn("packs must be a list of strings", proc.stdout)

            with open(targets_path, "w", encoding="utf-8") as handle:
                json.dump(targets, handle)
            mcp_path = os.path.join(tmp, ".agents", "mcp.json")
            with open(mcp_path, "w", encoding="utf-8") as handle:
                handle.write("{bad")
            proc = self.run_cli(["--repo", tmp, "doctor", "--json"])
            checks = {c["name"]: c for c in json.loads(proc.stdout)["checks"]}
            self.assertFalse(checks["mcp_config_valid"]["ok"])
            self.assertIn("invalid MCP config", checks["mcp_config_valid"]["detail"])
            self.assertFalse(checks["mcp_fetch"]["ok"])

            with open(mcp_path, "w", encoding="utf-8") as handle:
                json.dump({"schema": 2, "servers": {}}, handle)
            lock_path = os.path.join(tmp, ".agents", "kit.lock")
            with open(lock_path, "w", encoding="utf-8") as handle:
                handle.write("{bad")
            proc = self.run_cli(["--repo", tmp, "doctor", "--json"])
            checks = {c["name"]: c for c in json.loads(proc.stdout)["checks"]}
            self.assertFalse(checks["lock_valid"]["ok"])
            self.assertIn("invalid kit.lock", checks["lock_valid"]["detail"])

    def test_check_staged_uses_index_snapshot_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "check", "--staged"])
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertIn("readable Git index", proc.stderr)
            proc = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "check", "--staged"])
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertIn("Git 索引", proc.stderr)
            proc = self.run_cli(["--repo", tmp, "check", "--staged", "--json"])
            self.assertEqual(proc.returncode, 2)
            self.assertFalse(json.loads(proc.stdout)["ok"])
            proc = self.run_cli(["--repo", tmp, "check", "--staged", "--source", os.path.abspath(tmp)])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("repo-relative", proc.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            init = subprocess.run(["git", "init", "-q", tmp], capture_output=True, text=True)
            if init.returncode != 0:
                self.skipTest("git not available")
            proc = self.run_cli(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            hooks = os.path.join(tmp, "no-hooks")
            os.makedirs(hooks, exist_ok=True)

            def git(*args):
                return subprocess.run(
                    [
                        "git", "-C", tmp,
                        "-c", "user.name=Test", "-c", "user.email=test@example.com",
                        "-c", "core.hooksPath=" + hooks,
                    ] + list(args),
                    capture_output=True,
                    text=True,
                )

            self.assertEqual(git("add", "-A").returncode, 0)
            commit = git("commit", "-q", "-m", "chore(test): seed staged fixture")
            self.assertEqual(commit.returncode, 0, commit.stderr)

            mcp_path = os.path.join(tmp, ".mcp.json")
            with open(mcp_path, encoding="utf-8") as handle:
                mcp = json.load(handle)
            mcp["mcpServers"]["local-codegraph"]["args"] = ["worktree-tampered"]
            with open(mcp_path, "w", encoding="utf-8") as handle:
                json.dump(mcp, handle, indent=2)
                handle.write("\n")

            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("MCP_DRIFT", [f["code"] for f in json.loads(proc.stdout)["findings"]])

            proc = self.run_cli(["--repo", tmp, "check", "--staged", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertTrue(data["staged"])
            self.assertEqual(data["repo"], os.path.abspath(tmp))
            self.assertEqual(data["target_root"], os.path.abspath(tmp))

            self.assertEqual(git("add", ".mcp.json").returncode, 0)
            proc = self.run_cli(["--repo", tmp, "check", "--staged", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["staged"])
            self.assertIn("MCP_DRIFT", [f["code"] for f in data["findings"]])

            # Staged path overrides must stay inside the snapshot.
            proc = self.run_cli(["--repo", tmp, "check", "--staged", "--source", "../outside"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("escapes the staged repository", proc.stderr)

        with open(os.path.join(SRC, ".githooks", "pre-commit"), encoding="utf-8") as handle:
            hook = handle.read()
        self.assertIn("check --staged", hook)

    def test_doc_link_and_mirror_parity_script_passes(self):
        proc = subprocess.run(
            [sys.executable, os.path.join(SRC, "scripts", "check-doc-links.py")],
            cwd=SRC,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("RELATIVE_LINKS_OK", proc.stdout)
        self.assertIn("DOC_PARITY_OK", proc.stdout)
        self.assertIn("DOC_STYLE_OK", proc.stdout)
        self.assertIn("checked_mirrors=", proc.stdout)

    def test_active_docs_and_memory_truth_alignment(self):
        def read(rel):
            with open(os.path.join(ROOT, *rel.split("/")), encoding="utf-8") as handle:
                return handle.read()

        active = [
            ".agents/rules/agentskit/security.md",
            ".agents/memorys/conventions.md",
            ".agents/memorys/decisions.md",
            ".agents/memorys/status.md",
            ".agents/memorys/pitfalls.md",
            "README.md",
            "README.zh-CN.md",
            "docs/03-features.md",
            "docs/zh-CN/03-features.md",
            "docs/08-risks-decisions.md",
            "docs/zh-CN/08-risks-decisions.md",
            "docs/12-cli-reference.md",
            "docs/zh-CN/12-cli-reference.md",
            "docs/14-recipes-and-troubleshooting.md",
            "docs/zh-CN/14-recipes-and-troubleshooting.md",
            "PROTOCOL.md",
            "PROTOCOL.zh-CN.md",
            "docs/adr/0031-mcp-launcher-default-fetch-with-offline-opt-out.md",
            "docs/zh-CN/adr/0031-mcp-launcher-default-fetch-with-offline-opt-out.md",
            "agents_kit/i18n.py",
        ]
        false_read_only = re.compile(
            r"`?init`?/`?sync`?[^\n]{0,120}(?:offline[/ ](?:and )?read-only|离线只读)"
        )
        for rel in active:
            self.assertNotRegex(read(rel), false_read_only, rel)

        readme = read("README.md")
        readme_zh = read("README.zh-CN.md")
        self.assertIn("--with-root-docs", readme)
        self.assertIn("--with-root-docs", readme_zh)
        self.assertIn(".gitignore", readme)
        self.assertIn(".gitignore", readme_zh)
        self.assertIn(".gitignore", read("docs/12-cli-reference.md"))
        self.assertIn(".gitignore", read("docs/zh-CN/12-cli-reference.md"))
        self.assertIn(".gitignore", read("PROTOCOL.md"))
        self.assertIn(".gitignore", read("PROTOCOL.zh-CN.md"))

        for rel in ("docs/12-cli-reference.md", "docs/zh-CN/12-cli-reference.md"):
            self.assertNotIn("placeholder", read(rel).lower(), rel)
        self.assertNotIn("remain placeholders", readme)
        self.assertNotIn("仍为占位", readme_zh)
        self.assertNotIn("not implemented", read("agents_kit/i18n.py").lower())
        self.assertNotIn("未实现", read("agents_kit/i18n.py"))

        packs_row = [line for line in read("docs/03-features.md").splitlines() if line.startswith("| Packs |")][0]
        packs_row_zh = [line for line in read("docs/zh-CN/03-features.md").splitlines() if line.startswith("| 模板包")][0]
        self.assertNotIn("pack upgrade", packs_row.lower())
        self.assertNotIn("pack 升级", packs_row_zh)
        for rel in ("docs/08-risks-decisions.md", "docs/zh-CN/08-risks-decisions.md"):
            text = read(rel)
            self.assertNotIn("First pilot repo", text)
            self.assertNotIn("首个试点仓库", text)
            self.assertNotIn("OpenDIADS or PolyOrch", text)

        decisions = read(".agents/memorys/decisions.md")
        self.assertNotIn("Unimplemented CLI flags", decisions)
        self.assertIn("docs/adr/README.md", decisions)

        status = read(".agents/memorys/status.md")
        self.assertNotRegex(status, r"\b\d+\s+(?:tests?|total)\b")
        self.assertIn("scripts/run_tests.py", status)

    def test_mcp_missing_action_is_localized(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "mcp"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("mcp requires one of", proc.stderr)
            proc = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "mcp"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("mcp 需要以下动作之一", proc.stderr)

    def test_cli_boundary_reports_oserror_as_exit_2_and_json(self):
        if SRC not in sys.path:
            sys.path.insert(0, SRC)
        from agents_kit import cli as cli_mod
        with tempfile.TemporaryDirectory() as tmp:
            stdout = io.StringIO()
            stderr = io.StringIO()
            with mock.patch("agents_kit.cli.dispatch.run_check", side_effect=OSError("disk full")):
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    rc = cli_mod.main(["--repo", tmp, "check", "--json"])
            self.assertEqual(rc, 2)
            self.assertIn("disk full", stderr.getvalue())
            data = json.loads(stdout.getvalue())
            self.assertFalse(data["ok"])
            self.assertIn("disk full", data["error"])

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
        self.assertEqual(proc.stderr.count("unknown locale"), 1, proc.stderr)
        self.assertIn("repo:", proc.stdout)


if __name__ == "__main__":
    unittest.main()
