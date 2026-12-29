# -*- coding: utf-8 -*-
"""Self-tests for scripts/run_tests.py env scrubbing, zero-test and timeout behavior."""

from __future__ import annotations

import importlib.util
import os
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_runner():
    path = os.path.join(ROOT, "scripts", "run_tests.py")
    spec = importlib.util.spec_from_file_location("agents_kit_run_tests_test", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class RunTestsSelfTest(unittest.TestCase):
    def test_scrub_env_removes_helper_report_and_platform_vars(self):
        runner = _load_runner()
        env = {
            "KEEP": "1",
            "AGENTS_KIT_MCP_E2E": "1",
            "AGENTS_KIT_MCP_HOST_E2E": "1",
            "AGENTS_KIT_MCP_HOST_CONFIG": "/x",
            "AGENTS_KIT_MCP_OFFLINE": "1",
            "AGENTS_KIT_MCP_REPORT_MAX_DB_BYTES": "1",
            "OPENCODE_DB": "/x.db",
            "XDG_DATA_HOME": "/x",
            "SERENA_HOME": "/x",
            "CODEGRAPH_TELEMETRY": "0",
            "APPDATA": "/x",
            "LOCALAPPDATA": "/x",
            "AGENTS_KIT_DEV": "/x",
            "AGENTS_KIT_LANG": "zh-CN",
            "AGENTS_KIT_ASSETS": "/x",
            "AGENTS_KIT_CACHE": "/x",
            "AGENTS_KIT_MCP_CATALOG": "/x",
            "AGENTS_KIT_PYTHON": "/x",
            "GIT_DIR": "/x",
        }
        runner._scrub_env(env)
        self.assertEqual(env, {"KEEP": "1"})
        for key in (
            "AGENTS_KIT_LANG",
            "AGENTS_KIT_ASSETS",
            "AGENTS_KIT_CACHE",
            "AGENTS_KIT_MCP_CATALOG",
            "AGENTS_KIT_PYTHON",
        ):
            self.assertIn(key, runner.SCRUB_KEYS)

    def test_zero_test_module_fails(self):
        runner = _load_runner()
        old_root = runner.ROOT
        try:
            with tempfile.TemporaryDirectory() as tmp:
                os.makedirs(os.path.join(tmp, "tests"))
                with open(os.path.join(tmp, "tests", "test_empty.py"), "w", encoding="utf-8") as handle:
                    handle.write("import unittest\n")
                runner.ROOT = tmp
                filename, code, stdout, stderr, _elapsed = runner._run_one("test_empty.py", 10.0)
                self.assertEqual(filename, "test_empty.py")
                self.assertNotEqual(code, 0)
                self.assertIn("zero tests", stderr)
        finally:
            runner.ROOT = old_root

    def test_failing_and_hanging_module_timeout(self):
        runner = _load_runner()
        old_root = runner.ROOT
        try:
            with tempfile.TemporaryDirectory() as tmp:
                os.makedirs(os.path.join(tmp, "tests"))
                with open(os.path.join(tmp, "tests", "test_fail.py"), "w", encoding="utf-8") as handle:
                    handle.write("import unittest\nclass T(unittest.TestCase):\n    def test_bad(self):\n        self.assertTrue(False)\n")
                with open(os.path.join(tmp, "tests", "test_hang.py"), "w", encoding="utf-8") as handle:
                    handle.write("import time, unittest\nclass T(unittest.TestCase):\n    def test_hang(self):\n        time.sleep(10)\n")
                runner.ROOT = tmp
                _f, code, _out, _err, _elapsed = runner._run_one("test_fail.py", 10.0)
                self.assertEqual(code, 1)
                start = time.time()
                _f, code, _out, err, _elapsed = runner._run_one("test_hang.py", 0.5)
                self.assertEqual(code, 124)
                self.assertIn("timed out", err)
                self.assertLess(time.time() - start, 5.0)
        finally:
            runner.ROOT = old_root


if __name__ == "__main__":
    unittest.main()
