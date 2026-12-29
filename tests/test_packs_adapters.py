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
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tests._support import run_cli as _shared_run_cli  # noqa: E402


class PacksAndAdaptersTest(unittest.TestCase):
    def run_cli(self, args, env_extra=None, cwd=None):
        return _shared_run_cli(args, env_extra=env_extra, cwd=cwd)

    def init(self, tmp, hosts=None):
        args = ["--repo", tmp, "init"]
        if hosts:
            args.extend(["--hosts", hosts])
        proc = self.run_cli(args)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with open(os.path.join(tmp, "pixi.toml"), "w", encoding="utf-8") as handle:
            handle.write("[environments]\nserena = { features = [\"serena\"] }\n[tasks]\nmcp-serena = \"serena start-mcp-server --context=ide --project-from-cwd\"\n")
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
            self.assertEqual(data["errors"], 0)
            self.assertTrue(
                all(
                    f["code"] == "ROLE_FIELD_DROPPED" and f["severity"] == "warning"
                    for f in data["findings"]
                ),
                data["findings"],
            )

    def test_packs_install_records_matching_template_lock_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "init", "--with-hooks"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/repo-audit"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            lock_path = os.path.join(tmp, ".agents", "kit.lock")
            lock = self.read_json(lock_path)
            expected_templates = [
                ".agents/mcp.local.json.example",
                ".githooks/pre-commit",
                "scripts/agents/mcp-launch.py",
                "scripts/agents/mcp-launch.sh",
                "scripts/agents/mcp-launch.cmd",
            ]
            self.assertEqual(sorted(lock["files"]), sorted(expected_templates))
            for rel in expected_templates:
                with open(os.path.join(tmp, *rel.split("/")), "rb") as handle:
                    digest = hashlib.sha256(handle.read()).hexdigest()
                self.assertEqual(lock["files"][rel], digest, rel)
            proc = self.run_cli(["--repo", tmp, "upgrade", "--dry-run", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            template_actions = {
                item["path"]: item for item in data["actions"] if item.get("source") == "template"
            }
            self.assertEqual(sorted(template_actions), sorted(expected_templates))
            self.assertTrue(all(item["action"] == "unchanged" for item in template_actions.values()))
            before_lock = self.read_text(lock_path)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/repo-audit"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(before_lock, self.read_text(lock_path))

        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            example_rel = ".agents/mcp.local.json.example"
            example_path = os.path.join(tmp, *example_rel.split("/"))
            with open(example_path, "w", encoding="utf-8") as handle:
                handle.write("{}\n")
            hook_rel = ".githooks/pre-commit"
            hook_path = os.path.join(tmp, *hook_rel.split("/"))
            os.makedirs(os.path.dirname(hook_path), exist_ok=True)
            with open(hook_path, "w", encoding="utf-8") as handle:
                handle.write("#!/bin/sh\nexit 0\n")
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/repo-audit"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            lock_path = os.path.join(tmp, ".agents", "kit.lock")
            lock = self.read_json(lock_path)
            self.assertNotIn(example_rel, lock["files"])
            self.assertNotIn(hook_rel, lock["files"])
            self.assertIn("scripts/agents/mcp-launch.sh", lock["files"])
            self.assertEqual(self.read_text(example_path), "{}\n")
            self.assertEqual(self.read_text(hook_path), "#!/bin/sh\nexit 0\n")
            # Unknown entries are preserved; matching stale baselines are refreshed.
            lock["files"]["docs/legacy.md"] = "0" * 64
            lock["files"]["scripts/agents/mcp-launch.sh"] = "0" * 64
            self.write_json(lock_path, lock)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/repo-audit"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            updated = self.read_json(lock_path)
            self.assertEqual(updated["files"]["docs/legacy.md"], "0" * 64)
            with open(os.path.join(tmp, "scripts", "agents", "mcp-launch.sh"), "rb") as handle:
                sh_sha = hashlib.sha256(handle.read()).hexdigest()
            self.assertEqual(updated["files"]["scripts/agents/mcp-launch.sh"], sh_sha)
            self.assertNotIn(example_rel, updated["files"])
            self.assertNotIn(hook_rel, updated["files"])

    def test_packs_install_workflow_closure(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/review-change"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            expected = {
                "skills/review-change",
                "skills/requesting-code-review",
                "skills/receiving-code-review",
                "skills/code-simplification",
                "skills/verification-before-completion",
            }
            targets = self.read_json(os.path.join(tmp, ".agents", "targets.json"))
            lock = self.read_json(os.path.join(tmp, ".agents", "kit.lock"))
            self.assertTrue(expected <= set(targets["packs"]))
            self.assertTrue(expected <= set(lock["packs"]["selected"]))
            for skill in expected:
                self.assertTrue(
                    os.path.isfile(os.path.join(tmp, ".agents", "skills", skill.split("/", 1)[1], "SKILL.md")),
                    skill,
                )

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

    def test_packs_list_and_info_catalog_commands(self):
        with open(os.path.join(ROOT, "packs", "index.json"), encoding="utf-8") as handle:
            index = json.load(handle)
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(["--repo", tmp, "packs", "list", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["schema"], 1)
            self.assertEqual(len(data["profiles"]), 6)
            self.assertEqual(
                sorted(profile["name"] for profile in data["profiles"]),
                ["backend-security", "frontend", "full", "minimal", "product-delivery", "standard"],
            )
            self.assertEqual(data["total"], len(index["entries"]))
            self.assertEqual(data["counts"], index["counts"])
            by_id = {entry["id"]: entry for entry in data["entries"]}
            self.assertIn("skills/review-change", by_id)
            self.assertEqual(by_id["skills/review-change"]["tier"], "workflow")
            self.assertIn("skills/requesting-code-review", by_id["skills/review-change"]["requires"])

            proc = self.run_cli(["--repo", tmp, "packs", "list", "--kind", "skill", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            skills = json.loads(proc.stdout)
            self.assertEqual(skills["kind"], "skill")
            self.assertEqual(skills["total"], index["counts"]["skill"])
            self.assertTrue(all(entry["kind"] == "skill" for entry in skills["entries"]))
            proc = self.run_cli(["--repo", tmp, "packs", "list", "--kind", "configs", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["total"], index["counts"]["config"])
            proc = self.run_cli(["--repo", tmp, "packs", "list", "--kind", "unknown"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("unknown kind", proc.stderr)

            proc = self.run_cli(["--repo", tmp, "packs", "info", "standard", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            profile = json.loads(proc.stdout)
            self.assertEqual(profile["type"], "profile")
            self.assertEqual(profile["name"], "standard")
            self.assertIn("skills/review-change", profile["packs"])
            self.assertEqual(len(profile["packs"]), len(profile["resolved"]))
            self.assertEqual(sum(profile["counts"].values()), len(profile["resolved"]))

            proc = self.run_cli(["--repo", tmp, "packs", "info", "skills/review-change", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            info = json.loads(proc.stdout)
            self.assertEqual(info["type"], "pack")
            self.assertEqual(info["id"], "skills/review-change")
            self.assertEqual(info["kind"], "skill")
            self.assertEqual(info["tier"], "workflow")
            self.assertTrue(info["installable"])
            self.assertEqual(
                info["files"],
                [
                    {
                        "source": "packs/skills/review-change/SKILL.md",
                        "destination": ".agents/skills/review-change/SKILL.md",
                    }
                ],
            )
            self.assertIn("standard", info["profiles"])
            self.assertIn("skills/requesting-code-review", info["requires"])

            proc = self.run_cli(["--repo", tmp, "packs", "info", "mcp/servers", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            config_info = json.loads(proc.stdout)
            self.assertEqual(config_info["kind"], "config")
            self.assertFalse(config_info["installable"])
            self.assertEqual(config_info["files"], [])

            proc = self.run_cli(["--repo", tmp, "packs", "info", "skills/does-not-exist"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("unknown profile or pack id", proc.stderr)
            proc = self.run_cli(["--repo", tmp, "packs", "info"])
            self.assertEqual(proc.returncode, 2)

            proc = self.run_cli(["--repo", tmp, "packs", "list"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("Profiles (6):", proc.stdout)
            self.assertIn("skills/review-change", proc.stdout)
            proc = self.run_cli(["--repo", tmp, "packs", "info", "skills/review-change"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("requires: skills/requesting-code-review", proc.stdout)
            self.assertIn(".agents/skills/review-change/SKILL.md <- packs/skills/review-change/SKILL.md", proc.stdout)
            proc = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "packs", "list", "--kind", "skill"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("AgentsKit 预设目录", proc.stdout)
            self.assertIn("Profiles（6）：", proc.stdout)
            proc = self.run_cli(["--lang", "zh-CN", "--repo", tmp, "packs", "info", "skills/review-change"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("requires：skills/requesting-code-review", proc.stdout)
            proc = self.run_cli(["packs", "-h"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("list", proc.stdout)
            self.assertIn("info", proc.stdout)

    def test_packs_install_rejects_malformed_targets_before_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            data = self.read_json(targets_path)
            data["packs"] = 123
            self.write_json(targets_path, data)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared", "--dry-run"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)
            self.assertIn("packs must be a list of strings", proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "kit.lock")))

            data["packs"] = ["rules/common"]
            data["forbidden_paths"] = 123
            self.write_json(targets_path, data)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "rules/common"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("forbidden_paths must be a list of strings", proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "kit.lock")))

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
                self.assertIn("Generated by agents-kit; do not hand-edit.", text)
                if host_dir == ".opencode":
                    # OpenCode 2.x native permissions array (no v1 tools/permission map).
                    self.assertIn("permissions:", text)
                    self.assertIn("action: edit", text)
                    self.assertIn("action: shell", text)
                    self.assertNotIn("tools:", text)
                    self.assertNotIn("read_only:", text)
                    self.assertNotIn("permission:", text)
                else:
                    self.assertNotIn("edit,", text.split("tools:", 1)[1].split("\n", 1)[0])
                    self.assertNotIn("write", text.split("tools:", 1)[1].split("\n", 1)[0])
                    self.assertNotIn("shell", text.split("tools:", 1)[1].split("\n", 1)[0])
                    self.assertIn("permission:", text)
                self.assertIn("deny", text)
            # OpenCode reads .agents/skills natively; CodeBuddy/Qoder get copied skills.
            self.assertFalse(os.path.exists(os.path.join(tmp, ".opencode", "skills")))
            self.assertTrue(os.path.isfile(os.path.join(tmp, ".codebuddy", "skills", "repo-audit", "SKILL.md")))
            self.assertTrue(os.path.isfile(os.path.join(tmp, ".qoder", "skills", "repo-audit", "SKILL.md")))
            codebuddy_rule = self.read_text(os.path.join(tmp, ".codebuddy", "rules", "common", "security.md"))
            self.assertTrue(codebuddy_rule.startswith("---\n"))
            self.assertIn("alwaysApply: true", codebuddy_rule)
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
            self.assertIn("permissions:", text)
            self.assertIn("action: edit", text)
            self.assertNotIn("tools:", text)
            self.assertFalse(os.path.exists(os.path.join(src, "targets.json")))
            check_args = [
                "--repo", tmp, "check", "--json", "--source", "sub/.agents",
                "--target-root", "shell", "--targets", "shell/.agents/targets.json",
            ]
            proc, data = self.check_json(check_args)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(data["ok"])
            # P-mode drift uses target_root for root markers/kit.lock and repo root for source links.
            with open(os.path.join(tmp, "sub", "PROTOCOL.md"), "w", encoding="utf-8") as handle:
                handle.write("# Protocol\n")
            linked_dir = os.path.join(tmp, "sub", ".agents", "rules", "common")
            os.makedirs(linked_dir, exist_ok=True)
            with open(os.path.join(linked_dir, "linked.md"), "w", encoding="utf-8", newline="\n") as handle:
                handle.write("# Linked\n\nSee [protocol](../../../PROTOCOL.md).\n")
            text = self.read_text(os.path.join(shell, ".opencode", "agents", "reviewer.md"))
            self.assertIn("Generated by agents-kit", text)
            with open(os.path.join(shell, "AGENTS.md"), "w", encoding="utf-8") as handle:
                handle.write(
                    "# Shell Hub\n\n<!-- BEGIN:agents-skills -->\nstale\n<!-- END:agents-skills -->\n"
                )
            with open(os.path.join(shell, ".agents", "kit.lock"), "w", encoding="utf-8") as handle:
                json.dump({"schema": 1, "kit_version": "0.1.0", "files": {".mcp.json": "deadbeef"}}, handle)
            proc, data = self.check_json(check_args)
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            codes = [f["code"] for f in data["findings"]]
            self.assertIn("DRIFT_MARKER_CONTENT", codes)
            self.assertIn("DRIFT_LOCK_MISMATCH", codes)
            self.assertNotIn("RULE_LINK_BROKEN", codes)

    def test_opencode_explicit_skills_copy_and_symlink_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/repo-audit"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            data = self.read_json(targets_path)
            for host in data["hosts"]:
                if host["label"] == "opencode":
                    host["surfaces"] = list(host.get("surfaces") or []) + ["skills"]
                    host["delivery"] = {"skills": "copy"}
            self.write_json(targets_path, data)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            copied = os.path.join(tmp, ".opencode", "skills", "repo-audit", "SKILL.md")
            self.assertTrue(os.path.isfile(copied))
            proc, result = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(result["ok"])
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/repo-audit"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            data = self.read_json(targets_path)
            for host in data["hosts"]:
                if host["label"] == "opencode":
                    host["surfaces"] = list(host.get("surfaces") or []) + ["skills"]
                    host["delivery"] = {"skills": "symlink"}
            self.write_json(targets_path, data)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            link = os.path.join(tmp, ".opencode", "skills", "repo-audit")
            self.assertTrue(os.path.islink(link))
            self.assertEqual(os.readlink(link).replace(os.sep, "/"), "../../.agents/skills/repo-audit")
            proc, result = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(result["ok"])

    def test_stale_generated_outputs_check_and_prune(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            os.makedirs(os.path.join(tmp, ".agents", "agents"))
            role = os.path.join(tmp, ".agents", "agents", "old-role.md")
            with open(role, "w", encoding="utf-8") as handle:
                handle.write("---\nname: old-role\ndescription: Old role\nmode: subagent\n---\n\n# Old\n")
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            generated = os.path.join(tmp, ".opencode", "agents", "old-role.md")
            self.assertTrue(os.path.isfile(generated))
            os.unlink(role)
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            self.assertIn("ADAPTER_STALE", [f["code"] for f in data["findings"]])
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(os.path.isfile(generated))
            proc = self.run_cli(["--repo", tmp, "sync", "--prune"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("pruned .opencode/agents/old-role.md", proc.stdout)
            self.assertFalse(os.path.exists(generated))
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(data["ok"])

    def test_binary_executable_assets_codebuddy_paths_and_symlink_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp, hosts="opencode,project,codebuddy,qoder")
            skill = os.path.join(tmp, ".agents", "skills", "demo-skill")
            os.makedirs(os.path.join(skill, "assets"))
            with open(os.path.join(skill, "SKILL.md"), "w", encoding="utf-8") as handle:
                handle.write("---\nname: demo-skill\ndescription: Demo skill\n---\n\n# Demo\n")
            blob = b"\x00\xff\xfe\x01binary"
            with open(os.path.join(skill, "assets", "blob.bin"), "wb") as handle:
                handle.write(blob)
            script = os.path.join(skill, "run.sh")
            with open(script, "w", encoding="utf-8") as handle:
                handle.write("#!/bin/sh\necho hi\n")
            os.chmod(script, 0o755)
            rule = os.path.join(tmp, ".agents", "rules", "lang", "rust.md")
            os.makedirs(os.path.dirname(rule))
            with open(rule, "w", encoding="utf-8") as handle:
                handle.write("---\npaths:\n  - \"**/*.rs\"\n---\n\n# Rust Rules\n")
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            copied = os.path.join(tmp, ".codebuddy", "skills", "demo-skill", "assets", "blob.bin")
            with open(copied, "rb") as handle:
                self.assertEqual(handle.read(), blob)
            if os.name != "nt":
                mode = os.stat(os.path.join(tmp, ".qoder", "skills", "demo-skill", "run.sh")).st_mode
                self.assertTrue(mode & 0o100)
            self.assertTrue(os.path.isfile(os.path.join(tmp, ".codebuddy", "skills", "demo-skill", ".agents-kit-generated")))
            cb_rule = os.path.join(tmp, ".codebuddy", "rules", "lang", "rust.md")
            self.assertTrue(os.path.isfile(cb_rule))
            text = self.read_text(cb_rule)
            self.assertIn("alwaysApply: false", text)
            self.assertIn("paths:", text)
            self.assertIn('- "**/*.rs"', text)
            self.assertNotIn("globs:", text)
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            # Source symlinks are refused and never read/copied.
            outside = os.path.join(tmp, "outside-secret.txt")
            with open(outside, "w", encoding="utf-8") as handle:
                handle.write("SECRET_OUTSIDE")
            os.symlink(outside, os.path.join(skill, "reference.md"))
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("symlink", proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".codebuddy", "skills", "demo-skill", "reference.md")))

    def test_packs_install_repairs_mode_only_drift(self):
        if os.name == "nt":
            self.skipTest("POSIX mode semantics")
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "rules/common"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            rel = ".agents/rules/common/security.md"
            path = os.path.join(tmp, *rel.split("/"))
            os.chmod(path, 0o600)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "rules/common"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o644)
            self.assertIn("wrote %s" % rel, proc.stdout)

    def test_packs_force_nonforceable_conflict_and_pack_ledger_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            dest_dir = os.path.join(tmp, ".agents", "rules", "common")
            os.makedirs(dest_dir, exist_ok=True)
            outside = os.path.join(tmp, "outside.md")
            with open(outside, "w", encoding="utf-8") as handle:
                handle.write("outside\n")
            first = "accessibility.md"
            first_path = os.path.join(dest_dir, first)
            if os.path.lexists(first_path):
                os.unlink(first_path)
            os.symlink(outside, first_path)
            other = os.path.join(dest_dir, "agents.md")
            with open(other, "rb") as handle:
                other_before = handle.read()
            proc = self.run_cli(["--repo", tmp, "packs", "install", "rules/common", "--force"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("symlink", proc.stdout)
            with open(other, "rb") as handle:
                self.assertEqual(handle.read(), other_before)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "kit.lock")))
            with open(outside, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "outside\n")
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "rules/common"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            rule = os.path.join(tmp, ".agents", "rules", "common", "constraints.md")
            with open(rule, "a", encoding="utf-8") as handle:
                handle.write("\nlocal tamper\n")
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            self.assertIn("DRIFT_PACK_MISMATCH", [f["code"] for f in data["findings"]])

    def test_packs_install_adopt_records_overrides_and_installs_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            custom = os.path.join(tmp, ".agents", "rules", "common", "coding-style.md")
            os.makedirs(os.path.dirname(custom), exist_ok=True)
            with open(custom, "w", encoding="utf-8") as handle:
                handle.write("# Local Coding Style\n\nProject-specific rule.\n")
            proc = self.run_cli(["--repo", tmp, "packs", "install", "rules/common", "--adopt", "--dry-run"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("would keep local override", proc.stdout)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "kit.lock")))
            proc = self.run_cli(["--repo", tmp, "packs", "install", "rules/common", "--adopt"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("kept local override", proc.stdout)
            self.assertEqual(
                "# Local Coding Style\n\nProject-specific rule.\n",
                self.read_text(custom),
            )
            self.assertTrue(os.path.isfile(os.path.join(tmp, ".agents", "rules", "common", "security.md")))
            lock = self.read_json(os.path.join(tmp, ".agents", "kit.lock"))
            record = lock["packs"]["files"][".agents/rules/common/coding-style.md"]
            self.assertTrue(record.get("overridden"))
            self.assertEqual(record["pack"], "rules/common")
            pack_sha = hashlib.sha256(
                self.read_text(os.path.join(SRC, ".agents", "rules", "common", "coding-style.md")).encode("utf-8")
            ).hexdigest()
            self.assertEqual(record["sha256"], pack_sha)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(data["ok"])
            # Reinstalling keeps recorded local overrides without conflict.
            proc = self.run_cli(["--repo", tmp, "packs", "install", "rules/common"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("# Local Coding Style", self.read_text(custom))
            # --force intentionally replaces the override and clears the flag.
            proc = self.run_cli(["--repo", tmp, "packs", "install", "rules/common", "--force"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(
                self.read_text(os.path.join(SRC, ".agents", "rules", "common", "coding-style.md")),
                self.read_text(custom),
            )
            lock = self.read_json(os.path.join(tmp, ".agents", "kit.lock"))
            self.assertNotIn("overridden", lock["packs"]["files"][".agents/rules/common/coding-style.md"])

    def test_packs_install_declared_refreshes_stale_copy_and_override_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            lock_path = os.path.join(tmp, ".agents", "kit.lock")
            lock = self.read_json(lock_path)
            self.assertIn("rules/common", lock["packs"]["selected"])
            self.assertIn(".agents/rules/common/testing.md", lock["packs"]["files"])
            # Simulate an older installed managed copy: disk hash == old lock baseline != current pack source.
            managed = os.path.join(tmp, ".agents", "rules", "common", "testing.md")
            old = "# old testing rule\n"
            with open(managed, "w", encoding="utf-8") as handle:
                handle.write(old)
            lock["packs"]["files"][".agents/rules/common/testing.md"]["sha256"] = hashlib.sha256(old.encode("utf-8")).hexdigest()
            self.write_json(lock_path, lock)
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            updated = [f for f in data["findings"] if f["code"] == "PACK_SOURCE_UPDATED"]
            self.assertEqual([f["path"] for f in updated], [".agents/rules/common/testing.md"])
            self.assertEqual(updated[0]["severity"], "warning")
            proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            current = self.read_text(os.path.join(SRC, ".agents", "rules", "common", "testing.md"))
            self.assertEqual(current, self.read_text(managed))
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertNotIn("PACK_SOURCE_UPDATED", [f["code"] for f in data["findings"]])

        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            custom = os.path.join(tmp, ".agents", "rules", "common", "coding-style.md")
            os.makedirs(os.path.dirname(custom), exist_ok=True)
            with open(custom, "w", encoding="utf-8") as handle:
                handle.write("# Local Coding Style\n")
            proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared", "--adopt"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            lock_path = os.path.join(tmp, ".agents", "kit.lock")
            lock = self.read_json(lock_path)
            record = lock["packs"]["files"][".agents/rules/common/coding-style.md"]
            self.assertTrue(record.get("overridden"))
            record["sha256"] = hashlib.sha256(b"older pack baseline\n").hexdigest()
            self.write_json(lock_path, lock)
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            paths = [f["path"] for f in data["findings"] if f["code"] == "PACK_SOURCE_UPDATED"]
            self.assertEqual(paths, [".agents/rules/common/coding-style.md"])
            proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared", "--dry-run", "--diff"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("--- a/.agents/rules/common/coding-style.md (local override)", proc.stdout)
            self.assertIn("+++ b/.agents/rules/common/coding-style.md (upstream rules/common)", proc.stdout)
            self.assertIn("# Local Coding Style", self.read_text(custom))
            proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual("# Local Coding Style\n", self.read_text(custom))
            lock = self.read_json(lock_path)
            expected = hashlib.sha256(
                self.read_text(os.path.join(SRC, ".agents", "rules", "common", "coding-style.md")).encode("utf-8")
            ).hexdigest()
            self.assertEqual(lock["packs"]["files"][".agents/rules/common/coding-style.md"]["sha256"], expected)
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(data["findings"], [])

        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared", "rules/common"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("--declared", proc.stderr)
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            targets = self.read_json(targets_path)
            targets["packs"] = []
            self.write_json(targets_path, targets)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("declares no packs", proc.stderr)

    def test_status_reports_packs_health_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "status", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            health = json.loads(proc.stdout)["lock"]["packs_health"]
            total = health["total"]
            self.assertGreater(total, 0)
            self.assertEqual(health["clean"], total)
            for key in ("stale", "modified", "missing", "overridden", "override_source_updated"):
                self.assertEqual(health[key], [], key)

            # Missing and modified managed files are classified read-only by status.
            missing_path = os.path.join(tmp, ".agents", "rules", "common", "accessibility.md")
            os.unlink(missing_path)
            modified_path = os.path.join(tmp, ".agents", "rules", "common", "testing.md")
            with open(modified_path, "a", encoding="utf-8") as handle:
                handle.write("\nlocal edit\n")
            proc = self.run_cli(["--repo", tmp, "status", "--json"])
            health = json.loads(proc.stdout)["lock"]["packs_health"]
            self.assertEqual(health["missing"], [".agents/rules/common/accessibility.md"])
            self.assertEqual(health["modified"], [".agents/rules/common/testing.md"])
            self.assertEqual(health["clean"], total - 2)

            # Restore and simulate an older installed copy (disk == lock baseline != current pack).
            proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared", "--force"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            managed = os.path.join(tmp, ".agents", "rules", "common", "testing.md")
            old = "# old testing rule\n"
            with open(managed, "w", encoding="utf-8") as handle:
                handle.write(old)
            lock_path = os.path.join(tmp, ".agents", "kit.lock")
            lock = self.read_json(lock_path)
            lock["packs"]["files"][".agents/rules/common/testing.md"]["sha256"] = hashlib.sha256(old.encode("utf-8")).hexdigest()
            self.write_json(lock_path, lock)
            proc = self.run_cli(["--repo", tmp, "status", "--json"])
            health = json.loads(proc.stdout)["lock"]["packs_health"]
            self.assertEqual(health["stale"], [".agents/rules/common/testing.md"])
            self.assertEqual(health["clean"], total - 1)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            custom = os.path.join(tmp, ".agents", "rules", "common", "coding-style.md")
            os.makedirs(os.path.dirname(custom), exist_ok=True)
            with open(custom, "w", encoding="utf-8") as handle:
                handle.write("# Local Coding Style\n")
            proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared", "--adopt"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            lock_path = os.path.join(tmp, ".agents", "kit.lock")
            lock = self.read_json(lock_path)
            record = lock["packs"]["files"][".agents/rules/common/coding-style.md"]
            self.assertTrue(record.get("overridden"))
            record["sha256"] = hashlib.sha256(b"older pack baseline\n").hexdigest()
            self.write_json(lock_path, lock)
            proc = self.run_cli(["--repo", tmp, "status", "--json"])
            health = json.loads(proc.stdout)["lock"]["packs_health"]
            self.assertEqual(health["overridden"], [".agents/rules/common/coding-style.md"])
            self.assertEqual(health["override_source_updated"], [".agents/rules/common/coding-style.md"])
            self.assertEqual(health["clean"], health["total"] - 1)

    def test_prune_preserves_unmarked_host_skills_and_foreign_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp, hosts="codebuddy")
            self.write_json(os.path.join(tmp, ".agents", "mcp.json"), {
                "schema": 2, "servers": {
                    "local-codegraph": {"enabled": False},
                    "local-playwright": {"enabled": False},
                    "local-serena": {"enabled": False},
                    "local-mcap": {"enabled": False},
                },
            })
            demo_skill = os.path.join(tmp, ".agents", "skills", "demo")
            os.makedirs(demo_skill)
            with open(os.path.join(demo_skill, "SKILL.md"), "w", encoding="utf-8") as handle:
                handle.write("---\nname: demo\ndescription: Demo skill\n---\n\n# Demo\n")
            rule = os.path.join(tmp, ".agents", "rules", "demo", "rule.md")
            os.makedirs(os.path.dirname(rule))
            with open(rule, "w", encoding="utf-8") as handle:
                handle.write("# Demo Rule\n\nRule body.\n")
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            host_only = os.path.join(tmp, ".codebuddy", "skills", "host-only", "SKILL.md")
            os.makedirs(os.path.dirname(host_only))
            with open(host_only, "w", encoding="utf-8") as handle:
                handle.write("---\nname: host-only\ndescription: Host-owned skill\n---\n\n# Host Only\n")
            user_link = None
            if os.name != "nt":
                host_note = os.path.join(tmp, "host-note.txt")
                with open(host_note, "w", encoding="utf-8") as handle:
                    handle.write("host note\n")
                user_link = os.path.join(tmp, ".codebuddy", "rules", "demo", "user-link.md")
                os.symlink("../../../host-note.txt", user_link)
            os.unlink(rule)
            import shutil as _shutil
            _shutil.rmtree(demo_skill)
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            stale_paths = sorted(f["path"] for f in data["findings"] if f["code"] == "ADAPTER_STALE")
            self.assertEqual(
                stale_paths,
                [".codebuddy/rules/demo/rule.md", ".codebuddy/skills/demo"],
            )
            proc = self.run_cli(["--repo", tmp, "sync", "--prune"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(os.path.isfile(host_only))
            self.assertFalse(os.path.exists(os.path.join(tmp, ".codebuddy", "skills", "demo")))
            self.assertFalse(os.path.exists(os.path.join(tmp, ".codebuddy", "rules", "demo", "rule.md")))
            if user_link is not None:
                self.assertTrue(os.path.islink(user_link))

    def test_packs_install_preserves_binary_and_executable_assets(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as assets:
            self.init(tmp)
            skill_dir = os.path.join(assets, "packs", "skills", "binary-demo")
            os.makedirs(os.path.join(skill_dir, "assets"))
            with open(os.path.join(assets, "packs", "index.json"), "w", encoding="utf-8") as handle:
                json.dump({
                    "schema": 1,
                    "entries": [{
                        "id": "skills/binary-demo",
                        "kind": "skill",
                        "path": "skills/binary-demo/SKILL.md",
                        "category": "engineering",
                        "tags": ["test"],
                        "summary": "Binary demo skill",
                    }],
                }, handle)
            with open(os.path.join(skill_dir, "SKILL.md"), "w", encoding="utf-8") as handle:
                handle.write("---\nname: binary-demo\ndescription: Binary demo\n---\n\n# Demo\n")
            blob = b"\x00\xff\xfe\x01binary"
            with open(os.path.join(skill_dir, "assets", "blob.bin"), "wb") as handle:
                handle.write(blob)
            script = os.path.join(skill_dir, "run.sh")
            with open(script, "w", encoding="utf-8") as handle:
                handle.write("#!/bin/sh\necho pack\n")
            os.chmod(script, 0o755)
            proc = self.run_cli(
                ["--repo", tmp, "packs", "install", "skills/binary-demo"],
                env_extra={"AGENTS_KIT_ASSETS": assets},
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            dest_dir = os.path.join(tmp, ".agents", "skills", "binary-demo")
            with open(os.path.join(dest_dir, "assets", "blob.bin"), "rb") as handle:
                self.assertEqual(handle.read(), blob)
            if os.name != "nt":
                self.assertTrue(os.stat(os.path.join(dest_dir, "run.sh")).st_mode & 0o100)
            self.assertTrue(os.path.isfile(os.path.join(dest_dir, "SKILL.md")))

    def test_adapter_source_escape_and_forbidden_paths_pack_install(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            self.init(tmp)
            secret = os.path.join(outside, "outside.md")
            with open(secret, "w", encoding="utf-8") as handle:
                handle.write("# Outside\n\nOUTSIDE_RULE_MARKER\n")
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            targets = self.read_json(targets_path)
            host = targets["hosts"][0]
            host["surfaces"] = ["instructions", "mcp", "agents", "rules"]
            for value in (outside, "../outside"):
                host["rules_source"] = value
                self.write_json(targets_path, targets)
                proc = self.run_cli(["--repo", tmp, "sync"])
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertIn("source path", proc.stderr)
                self.assertNotIn("OUTSIDE_RULE_MARKER", proc.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            targets = self.read_json(targets_path)
            targets["forbidden_paths"] = [".agents/skills/repo-audit"]
            self.write_json(targets_path, targets)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "skills/repo-audit"])
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".agents", "skills", "repo-audit", "SKILL.md")))

    def test_status_health_reports_unavailable_pack_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            proc = self.run_cli(["--repo", tmp, "packs", "install", "--declared"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            lock_path = os.path.join(tmp, ".agents", "kit.lock")
            lock = self.read_json(lock_path)
            rel = ".agents/rules/common/accessibility.md"
            lock["packs"]["files"][rel]["pack"] = "rules/missing"
            self.write_json(lock_path, lock)
            proc = self.run_cli(["--repo", tmp, "status", "--json"])
            health = json.loads(proc.stdout)["lock"]["packs_health"]
            self.assertEqual(health["source_unavailable"], [rel])
            self.assertEqual(health["clean"], health["total"] - 1)
            proc, data = self.check_json(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("PACK_SOURCE_UNAVAILABLE", [f["code"] for f in data["findings"]])

    def test_config_strict_validation_and_instructions_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init(tmp)
            targets_path = os.path.join(tmp, ".agents", "targets.json")
            original = self.read_json(targets_path)
            bad = json.loads(json.dumps(original))
            bad["hosts"][0]["enabled"] = "false"
            self.write_json(targets_path, bad)
            proc = self.run_cli(["--repo", tmp, "check"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("enabled must be a boolean", proc.stderr)
            bad = json.loads(json.dumps(original))
            bad["hosts"][0]["surfaces"] = "agents"
            self.write_json(targets_path, bad)
            proc = self.run_cli(["--repo", tmp, "check"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("surfaces must be a list", proc.stderr)
            bad = json.loads(json.dumps(original))
            bad["hosts"][0]["delivery"] = {"skill": "copy"}
            self.write_json(targets_path, bad)
            proc = self.run_cli(["--repo", tmp, "check"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("unknown surface", proc.stderr)
            self.write_json(targets_path, original)
            os.makedirs(os.path.join(tmp, ".opencode"), exist_ok=True)
            self.write_json(
                os.path.join(tmp, ".opencode", "opencode.json"),
                {"instructions": ["docs/missing-guidance.md"]},
            )
            proc = self.run_cli(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("ADAPTER_INSTRUCTIONS_MISSING", proc.stderr)


if __name__ == "__main__":
    unittest.main()
