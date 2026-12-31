# -*- coding: utf-8 -*-
"""Policy-enforcing memory task wrapper tests."""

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

from agents_kit import memory_task  # noqa: E402
from agents_kit.memory_policy import load_memory_env_policy  # noqa: E402


def task_policy(version="1.1.0"):
    return {
        "schema": 1,
        "backend": "basic-memory",
        "version": version,
        "registry_alias": "local-memory-basic-memory",
        "server": "local-memory-basic-memory",
        "forced_env": {
            "BASIC_MEMORY_READ_ONLY": "true",
            "BASIC_MEMORY_FORCE_LOCAL": "true",
            "BASIC_MEMORY_EXPLICIT_ROUTING": "true",
            "BASIC_MEMORY_INDEX_CHANGES": "false",
            "HF_HUB_DISABLE_TELEMETRY": "1",
        },
        "allow_env": [
            "PATH",
            "HOME",
            "TMPDIR",
            "BASIC_MEMORY_READ_ONLY",
            "BASIC_MEMORY_CONFIG_DIR",
            "FASTEMBED_CACHE_PATH",
        ],
        "path_defaults": {
            "workspace": ".cache/agents-kit/memory/basic-memory",
            "BASIC_MEMORY_CONFIG_DIR": ".cache/agents-kit/memory/basic-memory/state",
            "BASIC_MEMORY_HOME": ".cache/agents-kit/memory/basic-memory/notes",
            "BASIC_MEMORY_DEFAULT_PROJECT": "main",
            "BASIC_MEMORY_MCP_PROJECT": "main",
        },
        "fastembed": {"allow_operator_path": True, "allowed_roots": []},
        "probe": {"required_owner": "current", "max_mode": "0700", "temp_base": "system-temp"},
        "agent_root_env": "AGENTS_KIT_AGENT_ROOT",
        "binary_candidates": ["bin/basic-memory"],
    }


class MemoryTaskTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.policy_path = os.path.join(self.root, "policy.json")
        self.write_policy(task_policy())
        os.makedirs(os.path.join(self.root, "bin"))
        self.binary = os.path.join(self.root, "bin", "basic-memory")
        self.log = os.path.join(self.root, "calls.log")
        self.write_binary(self.binary)

    def tearDown(self):
        self._tmp.cleanup()

    def write_policy(self, data):
        with open(self.policy_path, "w", encoding="utf-8") as handle:
            json.dump(data, handle)

    def write_binary(self, path, version="1.1.0"):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(
                "#!%s\n"
                "import json, os, sys\n"
                "log = %r\n"
                "with open(log, 'a', encoding='utf-8') as h:\n"
                "    h.write(json.dumps({'argv': sys.argv[1:], 'env': dict(os.environ)}) + '\\n')\n"
                "if sys.argv[1:] == ['--version']:\n"
                "    print(%r)\n"
                % (sys.executable, self.log, version)
            )
        os.chmod(path, 0o755)

    def run_module(self, *args, env_extra=None):
        env = dict(os.environ)
        env["PYTHONPATH"] = ROOT
        if env_extra:
            env.update(env_extra)
        return subprocess.run(
            [
                sys.executable, "-m", "agents_kit.memory_task",
                "--repo", self.root, "--policy", self.policy_path, *args,
            ],
            cwd=self.root, env=env, capture_output=True, text=True,
        )

    def test_probe_root_and_fastembed_validation(self):
        tmp = tempfile.mkdtemp(prefix="memory-test-", dir="/tmp")
        os.chmod(tmp, 0o700)
        try:
            policy = load_memory_env_policy(self.policy_path)
            self.assertEqual(
                memory_task.validate_probe_root(tmp, policy), os.path.realpath(tmp)
            )
            for bad in ("relative/root", ROOT):
                with self.assertRaises(memory_task.TaskError):
                    memory_task.validate_probe_root(bad, policy)
            loose = tempfile.mkdtemp(prefix="memory-loose-", dir="/tmp")
            try:
                os.chmod(loose, 0o755)
                with self.assertRaises(memory_task.TaskError):
                    memory_task.validate_probe_root(loose, policy)
            finally:
                shutil.rmtree(loose, ignore_errors=True)
            if os.name != "nt":
                link = tmp + "-link"
                os.symlink(tmp, link)
                try:
                    with self.assertRaises(memory_task.TaskError):
                        memory_task.validate_probe_root(link, policy)
                finally:
                    os.unlink(link)
            self.assertEqual(
                memory_task.validate_fastembed_path(tmp, policy), os.path.realpath(tmp)
            )
            with self.assertRaises(memory_task.TaskError):
                memory_task.validate_fastembed_path("relative/cache", policy)
            with self.assertRaises(memory_task.TaskError):
                memory_task.validate_fastembed_path(os.path.join(tmp, "missing"), policy)
            if os.name != "nt":
                link = tmp + "-link"
                os.symlink(tmp, link)
                try:
                    with self.assertRaises(memory_task.TaskError):
                        memory_task.validate_fastembed_path(link, policy)
                finally:
                    os.unlink(link)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_build_env_allowlist_forced_values_agent_root_and_probe_isolation(self):
        policy = load_memory_env_policy(self.policy_path)
        tmp = tempfile.mkdtemp(prefix="memory-test-", dir="/tmp")
        os.chmod(tmp, 0o700)
        try:
            hostile = {
                "BASIC_MEMORY_READ_ONLY": "false",
                "BASIC_MEMORY_FORCE_LOCAL": "false",
                "BASIC_MEMORY_EXPLICIT_ROUTING": "false",
                "BASIC_MEMORY_INDEX_CHANGES": "true",
                "BASIC_MEMORY_CONFIG_DIR": "/home/evil",
                "BASIC_MEMORY_CLOUD_API_KEY": "secret-canary",
                "HF_HUB_DISABLE_TELEMETRY": "0",
                "FASTEMBED_CACHE_PATH": "relative/bad",
                "PATH": "/usr/bin:/bin",
                "HOME": "/home/evil",
            }
            env = memory_task.build_env(
                probe_root=tmp, base_env=hostile, repo_root=self.root, policy=policy
            )
            self.assertEqual(env["BASIC_MEMORY_READ_ONLY"], "true")
            self.assertEqual(env["BASIC_MEMORY_FORCE_LOCAL"], "true")
            self.assertEqual(env["BASIC_MEMORY_EXPLICIT_ROUTING"], "true")
            self.assertEqual(env["BASIC_MEMORY_INDEX_CHANGES"], "false")
            self.assertEqual(env["HF_HUB_DISABLE_TELEMETRY"], "1")
            self.assertNotIn("BASIC_MEMORY_CLOUD_API_KEY", env)
            self.assertEqual(env["AGENTS_KIT_AGENT_ROOT"], os.path.abspath(self.root))
            self.assertTrue(env["BASIC_MEMORY_CONFIG_DIR"].startswith(os.path.realpath(tmp)))
            self.assertTrue(env["BASIC_MEMORY_HOME"].startswith(os.path.realpath(tmp)))
            self.assertTrue(env["FASTEMBED_CACHE_PATH"].startswith(os.path.realpath(tmp)))
            self.assertEqual(env["HOME"], os.path.join(os.path.realpath(tmp), "home"))
            self.assertEqual(env["TMPDIR"], os.path.join(os.path.realpath(tmp), "tmp"))
            normal = memory_task.build_env(
                base_env=hostile, repo_root=self.root, policy=policy
            )
            self.assertTrue(normal["BASIC_MEMORY_CONFIG_DIR"].startswith(self.root))
            self.assertNotIn("BASIC_MEMORY_CLOUD_API_KEY", normal)
            self.assertNotIn("FASTEMBED_CACHE_PATH", normal)
            with self.assertRaises(memory_task.TaskError):
                memory_task.build_env(base_env=hostile)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_parse_args_negative_cases(self):
        self.assertEqual(memory_task.parse_args(["mcp"]), ("mcp", False, None))
        self.assertEqual(
            memory_task.parse_args(["reindex-search", "--probe-mode", "--probe-root", "/tmp/x"]),
            ("reindex-search", True, "/tmp/x"),
        )
        for bad in (
            [],
            ["other"],
            ["version", "--probe-mode"],
            ["mcp", "--probe-root", "/tmp/x"],
            ["mcp", "--probe-mode"],
            ["mcp", "--probe-root"],
            ["mcp", "--unknown"],
        ):
            with self.assertRaises(memory_task.TaskError):
                memory_task.parse_args(bad)

    def test_module_cli_subcommands_version_probe_and_errors(self):
        proc = self.run_module("version")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("1.1.0", proc.stdout)
        proc = self.run_module("mcp")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc = self.run_module("index")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc = self.run_module("reindex-search")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with open(self.log, encoding="utf-8") as handle:
            calls = [json.loads(line) for line in handle.read().splitlines()]
        self.assertEqual(calls[0]["argv"], ["--version"])
        self.assertEqual(calls[1]["argv"], ["mcp"])
        self.assertEqual(calls[2]["argv"], ["project", "index", "main"])
        self.assertEqual(calls[3]["argv"], ["reindex", "--search", "--project", "main"])
        self.assertEqual(calls[1]["env"]["BASIC_MEMORY_READ_ONLY"], "true")
        self.assertEqual(calls[1]["env"]["AGENTS_KIT_AGENT_ROOT"], os.path.abspath(self.root))

        tmp = tempfile.mkdtemp(prefix="memory-cli-", dir="/tmp")
        os.chmod(tmp, 0o700)
        try:
            proc = self.run_module("mcp", "--probe-mode", "--probe-root", tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(self.log, encoding="utf-8") as handle:
                last = json.loads(handle.read().splitlines()[-1])
            self.assertTrue(last["env"]["BASIC_MEMORY_CONFIG_DIR"].startswith(os.path.realpath(tmp)))
            self.assertEqual(last["env"]["HOME"], os.path.join(os.path.realpath(tmp), "home"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

        self.write_policy(task_policy(version="9.9.9"))
        proc = self.run_module("version")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("version mismatch", proc.stderr)
        proc = self.run_module("badcmd")
        self.assertEqual(proc.returncode, 2)
        self.write_binary(self.binary, version="1.1.0")
        os.unlink(self.binary)
        proc = self.run_module("version")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("not found", proc.stderr)
        env = dict(os.environ)
        env["PYTHONPATH"] = ROOT
        proc = subprocess.run(
            [sys.executable, "-m", "agents_kit.memory_task", "--repo", self.root, "version"],
            cwd=self.root, env=env, capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--policy is required", proc.stderr)


if __name__ == "__main__":
    unittest.main()
