# -*- coding: utf-8 -*-
"""Tests for packs install (source materialization) and multi-host adapters."""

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


class PacksAndAdaptersTest(unittest.TestCase):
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

    def init(self, tmp, hosts=None):
        args = ["--repo", tmp, "init"]
        if hosts:
            args.extend(["--hosts", hosts])
        proc = self.run_cli(args)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc

    def read_json(self, path):
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)

    def write_json(self, path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")

    def read_text(self, path):
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def check_json(self, args):
        proc = self.run_cli(args)
        try:
            data = json.loads(proc.stdout)
        except ValueError:
            self.fail("invalid json: %r\nstderr=%s" % (proc.stdout, proc.stderr))
        return proc, data

    def test_packs_install_profile_updates_targets_and_lock_idempotently(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "minimal"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("wrote .agents/targets.json", proc.stdout)
            self.assertIn("wrote .agents/kit.lock", proc.stdout)
            for rel in (
                ".agents/rules/common/security.md",
                ".agents/skills/repo-audit/SKILL.md",
                ".agents/agents/code-reviewer.md",
                ".agents/teams/feature-delivery-team.md",
                ".agents/memorys/status.md",
            ):
                self.assertTrue(os.path.isfile(os.path.join(tmp, *rel.split("/"))), rel)
            targets = self.read_json(os.path.join(tmp, ".agents", "targets.json"))
            self.assertIn("rules/common", targets["packs"])
            self.assertIn("skills/repo-audit", targets["packs"])
            self.assertEqual(len(targets["packs"]), len(set(targets["packs"])))
            lock = self.read_json(os.path.join(tmp, ".agents", "kit.lock"))
            self.assertEqual(lock["schema"], 1)
            self.assertIn("skills/repo-audit", lock["packs"]["selected"])
            record = lock["packs"]["files"][".agents/skills/repo-audit/SKILL.md"]
            self.assertEqual(record["pack"], "skills/repo-audit")
            self.assertEqual(
                record["sha256"],
                hashlib.sha256(self.read_text(os.path.join(tmp, ".agents", "skills", "repo-audit", "SKILL.md")).encode("utf-8")).hexdigest(),
            )
            before_targets = self.read_text(os.path.join(tmp, ".agents", "targets.json"))
            before_lock = self.read_text(os.path.join(tmp, ".agents", "kit.lock"))
            proc = self.run_cli(["--repo", tmp, "packs", "install", "minimal"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(before_targets, self.read_text(os.path.join(tmp, ".agents", "targets.json")))
            self.assertEqual(before_lock, self.read_text(os.path.join(tmp, ".agents", "kit.lock")))
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(data["ok"])
            self.assertEqual(data["findings"], [])

    def test_packs_install_only_filter_and_unknown_selector(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "rules/rust", "skills/self-governance", "--only", "skills"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(os.path.isfile(os.path.join(tmp, ".agents", "skills", "self-governance", "SKILL.md")))
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "rules", "rust")))
            targets = self.read_json(os.path.join(tmp, ".agents", "targets.json"))
            self.assertIn("skills/self-governance", targets["packs"])
            self.assertNotIn("rules/rust", targets["packs"])
            proc = self.run_cli(["--repo", tmp, "packs", "install", "does-not-exist"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("unknown profile or pack id", proc.stderr)
            proc = self.run_cli(["--repo", tmp, "packs", "install"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("at least one profile or pack id", proc.stderr)

    def test_packs_install_conflict_force_and_managed_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/repo-audit"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            skill_path = os.path.join(tmp, ".agents", "skills", "repo-audit", "SKILL.md")
            original = self.read_text(skill_path)
            with open(skill_path, "a", encoding="utf-8") as handle:
                handle.write("\n# local customization\n")
            customized = self.read_text(skill_path)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/repo-audit"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("conflict:", proc.stdout)
            self.assertIn(".agents/skills/repo-audit/SKILL.md", proc.stdout)
            self.assertEqual(customized, self.read_text(skill_path))
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/repo-audit", "--force"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(original, self.read_text(skill_path))
            # Simulate a previously installed, unmodified older version: lock hash matches disk.
            old = "old kit version\n"
            with open(skill_path, "w", encoding="utf-8") as handle:
                handle.write(old)
            lock_path = os.path.join(tmp, ".agents", "kit.lock")
            lock = self.read_json(lock_path)
            lock["packs"]["files"][".agents/skills/repo-audit/SKILL.md"]["sha256"] = hashlib.sha256(old.encode("utf-8")).hexdigest()
            self.write_json(lock_path, lock)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/repo-audit"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(original, self.read_text(skill_path))
            self.assertEqual(
                hashlib.sha256(original.encode("utf-8")).hexdigest(),
                self.read_json(lock_path)["packs"]["files"][".agents/skills/repo-audit/SKILL.md"]["sha256"],
            )

    def test_packs_install_dry_run_diff_and_dev_mode_skips_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/repo-audit", "--dry-run", "--diff"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("--- a/.agents/skills/repo-audit/SKILL.md", proc.stdout)
            self.assertIn("would write .agents/skills/repo-audit/SKILL.md", proc.stdout)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "skills")))
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "kit.lock")))
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(
                ["--repo", tmp, "packs", "install", "skills/repo-audit"],
                env_extra={"AGENTS_KIT_DEV": ROOT},
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(os.path.isfile(os.path.join(tmp, ".agents", "skills", "repo-audit", "SKILL.md")))
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "kit.lock")))
            self.assertIn("dev mode", proc.stderr.lower())

    def test_multihost_adapters_sync_check_drift_and_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp, hosts="opencode,project,codebuddy,qoder")
            proc = self.run_cli(["--repo", tmp, "packs", "install", "minimal"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            # Custom read-only role with writable tools must be downgraded for every host.
            role_path = os.path.join(tmp, ".agents", "agents", "custom-readonly.md")
            with open(role_path, "w", encoding="utf-8") as handle:
                handle.write(
                    "---\n"
                    "name: custom-readonly\n"
                    "description: Read-only test role\n"
                    "mode: subagent\n"
                    "read_only: true\n"
                    "tools: [read, edit, write, grep, glob, shell]\n"
                    "skills: [repo-audit]\n"
                    "model: inherit\n"
                    "---\n\n# Custom Readonly\n\nRead only.\n"
                )
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            for host_dir in (".opencode", ".codebuddy", ".qoder"):
                path = os.path.join(tmp, host_dir, "agents", "custom-readonly.md")
                self.assertTrue(os.path.isfile(path), path)
                text = self.read_text(path)
                self.assertNotIn("edit,", text.split("tools:", 1)[1].split("\n", 1)[0])
                self.assertNotIn("write", text.split("tools:", 1)[1].split("\n", 1)[0])
                self.assertNotIn("shell", text.split("tools:", 1)[1].split("\n", 1)[0])
                self.assertIn("permission:", text)
                self.assertIn("deny", text)
                self.assertIn("Generated by agents-kit; do not hand-edit.", text)
            # OpenCode reads .agents/skills natively; CodeBuddy/Qoder get copied skills.
            self.assertFalse(os.path.exists(os.path.join(tmp, ".opencode", "skills")))
            self.assertTrue(os.path.isfile(os.path.join(tmp, ".codebuddy", "skills", "repo-audit", "SKILL.md")))
            self.assertTrue(os.path.isfile(os.path.join(tmp, ".qoder", "skills", "repo-audit", "SKILL.md")))
            mdc = self.read_text(os.path.join(tmp, ".codebuddy", "rules", "common", "security.mdc"))
            self.assertTrue(mdc.startswith("---\n"))
            self.assertIn("alwaysApply: true", mdc)
            qoder_rule = self.read_text(os.path.join(tmp, ".qoder", "rules", "common", "security.md"))
            self.assertIn("Generated by agents-kit; do not hand-edit.", qoder_rule)
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(data["ok"])
            # Drift is detected and sync repairs it.
            target_agent = os.path.join(tmp, ".codebuddy", "agents", "code-reviewer.md")
            with open(target_agent, "a", encoding="utf-8") as handle:
                handle.write("\ntampered\n")
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            self.assertIn("ADAPTER_DRIFT", [f["code"] for f in data["findings"]])
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_host_delivery_symlink_and_pmode_adapters(self):
        if os.name == "nt":
            self.skipTest("symlink delivery assertion is POSIX-oriented")
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp, hosts="codebuddy")
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/repo-audit"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            data = self.read_json(targets_path)
            for host in data["hosts"]:
                if host["label"] == "codebuddy":
                    host["enabled"] = True
                    host["delivery"] = {"skills": "symlink"}
            self.write_json(targets_path, data)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            link = os.path.join(tmp, ".codebuddy", "skills", "repo-audit")
            self.assertTrue(os.path.islink(link))
            self.assertEqual(os.readlink(link).replace(os.sep, "/"), "../../.agents/skills/repo-audit")
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            # Agents symlink delivery is rejected because permission downgrade needs rendered files.
            data = self.read_json(targets_path)
            for host in data["hosts"]:
                if host["label"] == "codebuddy":
                    host["delivery"] = {"agents": "symlink"}
            self.write_json(targets_path, data)
            os.makedirs(os.path.join(tmp, ".agents", "agents"), exist_ok=True)
            with open(os.path.join(tmp, ".agents", "agents", "role.md"), "w", encoding="utf-8") as handle:
                handle.write("---\nname: role\ndescription: role\nmode: subagent\nread_only: true\ntools: [read]\nskills: []\nmodel: inherit\n---\n\n# Role\n")
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("symlink is unsupported", proc.stderr)
        # P-mode: source submodule adapters render into the parent target shell.
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "sub", ".agents")
            shell = os.path.join(tmp, "shell")
            os.makedirs(os.path.join(src, "agents"))
            os.makedirs(os.path.join(shell, ".agents"))
            with open(os.path.join(src, "agents", "reviewer.md"), "w", encoding="utf-8") as handle:
                handle.write("---\nname: reviewer\ndescription: Reviewer\nmode: subagent\nread_only: true\ntools: [read, write, shell]\nskills: []\nmodel: inherit\n---\n\n# Reviewer\n")
            self.write_json(
                os.path.join(shell, ".agents", "targets.json"),
                {
                    "schema": 3,
                    "kit_version": "0.1.0",
                    "hosts": [
                        {"label": "opencode", "kind": "opencode", "enabled": True, "surfaces": ["mcp", "agents"],
                         "agents_source": ".agents/agents", "agents_target": ".opencode/agents"},
                        {"label": "project", "kind": "mcp", "enabled": True, "surfaces": ["mcp"]},
                    ],
                },
            )
            self.write_json(
                os.path.join(src, "mcp.json"),
                {"schema": 2, "servers": {
                    "local-codegraph": {"enabled": False},
                    "local-playwright": {"enabled": False},
                    "local-serena": {"enabled": False},
                    "local-mcap": {"enabled": False},
                }},
            )
            args = [
                "--repo", tmp, "sync", "--source", "sub/.agents",
                "--target-root", "shell", "--targets", "shell/.agents/targets.json",
            ]
            proc = self.run_cli(args)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            rendered = os.path.join(shell, ".opencode", "agents", "reviewer.md")
            self.assertTrue(os.path.isfile(rendered))
            text = self.read_text(rendered)
            self.assertNotIn("write", text.split("tools:", 1)[1].split("\n", 1)[0])
            self.assertFalse(os.path.exists(os.path.join(src, "targets.json")))
            check_args = [
                "--repo", tmp, "check", "--json", "--source", "sub/.agents",
                "--target-root", "shell", "--targets", "shell/.agents/targets.json",
            ]
            proc, data = self.check_json(check_args)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(data["ok"])


if __name__ == "__main__":
    unittest.main()
