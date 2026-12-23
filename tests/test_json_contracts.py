"""Canonical JSON/exit-code contract tests backed by per-command golden fixtures."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES_DIR = os.path.join(ROOT, "tests", "fixtures", "json_contracts")


def _type_name(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


class JsonContractTest(unittest.TestCase):
    def _run(self, args, cwd=None):
        env = dict(os.environ)
        env["PYTHONPATH"] = ROOT + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        for key in ("AGENTS_KIT_DEV", "AGENTS_KIT_BIN", "AGENTS_KIT_FORBID_DEV"):
            env.pop(key, None)
        for key in list(env.keys()):
            if key.startswith("GIT_"):
                env.pop(key, None)
        return subprocess.run(
            [sys.executable, "-m", "agents_kit"] + list(args),
            cwd=cwd or ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

    def _setup_repo(self, setup):
        if setup == "root":
            return None, "."
        tmp = tempfile.mkdtemp(prefix="agents-kit-json-contract-")
        self.addCleanup(self._cleanup, tmp)
        if setup in ("synced", "workspace_synced"):
            proc = self._run(["--repo", tmp, "init"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        if setup == "synced":
            proc = self._run(["--repo", tmp, "sync"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        if setup == "workspace_synced":
            proc = self._run(["--repo", tmp, "workspace", "init", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            proc = self._run(["--repo", tmp, "workspace", "sync", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return tmp, tmp

    @staticmethod
    def _cleanup(path):
        import shutil

        shutil.rmtree(path, ignore_errors=True)

    def test_command_json_contract_fixtures(self):
        fixtures = sorted(name for name in os.listdir(FIXTURES_DIR) if name.endswith(".json"))
        self.assertTrue(fixtures)
        for filename in fixtures:
            with self.subTest(fixture=filename):
                with open(os.path.join(FIXTURES_DIR, filename), encoding="utf-8") as handle:
                    fixture = json.load(handle)
                _repo_path, repo_arg = self._setup_repo(fixture["setup"])
                command = [repo_arg if item == "REPO" else item for item in fixture["command"]]
                proc = self._run(command)
                self.assertEqual(
                    proc.returncode,
                    fixture["exit_code"],
                    "%s\nstdout=%s\nstderr=%s" % (filename, proc.stdout, proc.stderr),
                )
                data = json.loads(proc.stdout)
                actual_types = {key: _type_name(value) for key, value in data.items()}
                self.assertEqual(actual_types, fixture["types"], filename)
                if "errors" in data:
                    self.assertIsInstance(data["errors"], int, filename)
                    self.assertNotIsInstance(data["errors"], bool, filename)
                if "warnings" in data:
                    self.assertIsInstance(data["warnings"], int, filename)
                    self.assertNotIsInstance(data["warnings"], bool, filename)

    def test_fatal_envelope_and_status_error_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self._run(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 2)
            data = json.loads(proc.stdout)
            self.assertFalse(data["ok"])
            self.assertEqual(data["errors"], 1)
            self.assertEqual(data["warnings"], 0)
            self.assertEqual(data["error_messages"], [data["error"]])

            proc = self._run(["--repo", tmp, "status", "--json"])
            self.assertEqual(proc.returncode, 0)
            data = json.loads(proc.stdout)
            self.assertEqual(data["errors"], 0)
            self.assertEqual(data["warnings"], 0)
            self.assertEqual(data["error_messages"], [])


if __name__ == "__main__":
    unittest.main()
