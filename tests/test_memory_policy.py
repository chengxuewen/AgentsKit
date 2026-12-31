# -*- coding: utf-8 -*-
"""Memory env-policy schema and descriptor resolution tests."""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agents_kit import memory_policy as mp  # noqa: E402


def base_policy():
    return {
        "schema": 1,
        "backend": "basic-memory",
        "version": "1.1.0",
        "registry_alias": "local-memory-basic-memory",
        "server": "local-memory-basic-memory",
        "forced_env": {"BASIC_MEMORY_READ_ONLY": "true"},
        "allow_env": ["PATH", "HOME"],
        "path_defaults": {
            "workspace": ".cache/agents-kit/memory/basic-memory",
            "BASIC_MEMORY_CONFIG_DIR": ".cache/agents-kit/memory/basic-memory/state",
        },
        "fastembed": {"allow_operator_path": True, "allowed_roots": []},
        "probe": {"required_owner": "current", "max_mode": "0700", "temp_base": "system-temp"},
    }


class MemoryPolicyTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.policy_path = os.path.join(self.root, "policy.json")
        self.write_policy(base_policy())
        os.makedirs(os.path.join(self.root, ".agents"))
        self.targets = os.path.join(self.root, ".agents", "targets.json")

    def tearDown(self):
        self._tmp.cleanup()

    def write_policy(self, data):
        with open(self.policy_path, "w", encoding="utf-8") as handle:
            json.dump(data, handle)

    def write_targets(self, value):
        with open(self.targets, "w", encoding="utf-8") as handle:
            json.dump({"schema": 3, "memory": value}, handle)

    def run_main(self, args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = mp.main(["memory_policy"] + args)
        return rc, out.getvalue(), err.getvalue()

    def test_policy_schema_validation_rejects_invalid_files(self):
        data = base_policy()
        self.assertEqual(mp.validate_memory_env_policy(data), data)
        self.assertTrue(mp.load_memory_env_policy(self.policy_path)["forced_env"])
        cases = []
        for mutate in (
            lambda d: d.update(schema=2),
            lambda d: d.update(schema=True),
            lambda d: d.update(backend="reme"),
            lambda d: d.pop("forced_env"),
            lambda d: d.update(forced_env=[]),
            lambda d: d.update(forced_env={"K": 1}),
            lambda d: d.update(allow_env=[]),
            lambda d: d.update(allow_env=["PATH", "PATH"]),
            lambda d: d.update(path_defaults={}),
            lambda d: d.update(path_defaults={"workspace": 1}),
            lambda d: d.update(fastembed=[]),
            lambda d: d.update(probe={"max_mode": 700}),
            lambda d: d.update(agent_root_env=""),
            lambda d: d.update(binary_candidates="bin/basic-memory"),
            lambda d: d.update(binary_candidates=[1]),
            lambda d: d.update(extra=1),
        ):
            bad = base_policy()
            mutate(bad)
            cases.append(bad)
        for bad in cases:
            with self.assertRaises(mp.MemoryPolicyError):
                mp.validate_memory_env_policy(bad)
        with self.assertRaises(mp.MemoryPolicyError):
            mp.load_memory_env_policy(os.path.join(self.root, "missing.json"))
        self.write_policy("not json")
        with self.assertRaises(mp.MemoryPolicyError):
            mp.load_memory_env_policy(self.policy_path)

    def test_resolve_descriptor_default_custom_unsupported_and_drift(self):
        self.write_targets("basic-memory")
        desc = mp.resolve_memory_descriptor(self.root, policy_path=self.policy_path)
        self.assertFalse(desc["fail_closed"])
        self.assertEqual(desc["backend"], "basic-memory")
        self.assertEqual(desc["server_name"], "local-memory-basic-memory")
        self.assertEqual(desc["registry_alias"], "local-memory-basic-memory")
        self.assertEqual(len(desc["read_only_tools"]), 11)
        self.assertEqual(desc["policy_path"], os.path.abspath(self.policy_path))
        self.assertEqual(desc["repo"], os.path.abspath(self.root))

        self.write_targets({"backend": "basic-memory", "mcp_server": "custom-memory"})
        custom = mp.resolve_memory_descriptor(self.root, policy_path=self.policy_path)
        self.assertEqual(custom["server_name"], "custom-memory")
        self.assertEqual(custom["registry_alias"], "local-memory-basic-memory")
        self.assertFalse(custom["fail_closed"])

        for backend in ("markdown", "none"):
            self.write_targets(backend)
            d = mp.resolve_memory_descriptor(self.root, policy_path=self.policy_path)
            self.assertFalse(d["mcp_enabled"])
            self.assertEqual(d["server_name"], "")
            self.assertFalse(d["fail_closed"])

        for backend in ("reme", "sqlite-fts5"):
            self.write_targets(backend)
            d = mp.resolve_memory_descriptor(self.root, policy_path=self.policy_path)
            self.assertTrue(d["fail_closed"])
            self.assertFalse(d["supported"])
            self.assertTrue(d["problems"])

        self.write_targets("basic-memory")
        bad_policy = base_policy()
        bad_policy["version"] = "9.9.9"
        drifted = mp.resolve_memory_descriptor(self.root, policy=bad_policy)
        self.assertTrue(drifted["fail_closed"])
        self.assertTrue(any("version" in item for item in drifted["problems"]))
        self.assertIn("read-only tool allowlist drift", drifted["problems"])
        bad_policy = base_policy()
        bad_policy["registry_alias"] = "local-memory-other"
        alias = mp.resolve_memory_descriptor(self.root, policy=bad_policy)
        self.assertTrue(alias["fail_closed"])
        self.assertIn("registry alias mismatch", alias["problems"])
        with mock.patch.object(mp, "SUPPORTED_MEMORY_TOOLS", {}):
            tool_drift = mp.resolve_memory_descriptor(self.root, policy=base_policy())
        self.assertTrue(tool_drift["fail_closed"])
        self.assertIn("read-only tool allowlist drift", tool_drift["problems"])
        with self.assertRaises(mp.MemoryPolicyError):
            mp.resolve_memory_descriptor(self.root)

    def test_cli_server_json_fail_closed_and_usage_errors(self):
        self.write_targets("basic-memory")
        rc, out, err = self.run_main(
            ["--repo", self.root, "--policy", self.policy_path, "--server"]
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.strip(), "local-memory-basic-memory")
        rc, out, err = self.run_main(
            ["--repo", self.root, "--policy", self.policy_path, "--json"]
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(json.loads(out)["backend"], "basic-memory")
        self.write_targets("reme")
        rc, out, err = self.run_main(
            ["--repo", self.root, "--policy", self.policy_path, "--server"]
        )
        self.assertEqual(rc, 1)
        self.assertIn("fail-closed", err)
        rc, out, err = self.run_main(["--repo", self.root, "--policy", self.policy_path, "--bad"])
        self.assertEqual(rc, 2)
        rc, out, err = self.run_main(["--repo", self.root, "--server"])
        self.assertEqual(rc, 2)
        rc, out, err = self.run_main(["--server"])
        self.assertEqual(rc, 2)
        self.assertIn("policy path required", err)


if __name__ == "__main__":
    unittest.main()
