# -*- coding: utf-8 -*-
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = ROOT


class GovernanceGateTest(unittest.TestCase):
    def run_cli(self, args, cwd=None):
        env = dict(os.environ)
        env["PYTHONPATH"] = SRC + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env.pop("AGENTS_KIT_DEV", None)
        env.pop("AGENTS_KIT_BIN", None)
        env.pop("AGENTS_KIT_FORBID_DEV", None)
        return subprocess.run(
            [sys.executable, "-m", "agents_kit"] + list(args),
            cwd=cwd or ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

    def init_project(self, tmp):
        proc = self.run_cli(["--repo", tmp, "init"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc = self.run_cli(["--repo", tmp, "sync"])
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def write(self, tmp, rel, content):
        path = os.path.join(tmp, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        return path

    def read_json(self, proc):
        try:
            return json.loads(proc.stdout)
        except ValueError:
            self.fail("invalid json stdout: %r\nstderr=%s" % (proc.stdout, proc.stderr))

    def test_self_repo_check_runs_all_core_gates(self):
        proc = self.run_cli(["check", "--json", "--repo", ROOT])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = self.read_json(proc)
        self.assertTrue(data["ok"])
        self.assertEqual(data["findings"], [])
        for gate in ("mcp", "skills", "rules", "memory", "drift"):
            self.assertIn(gate, data["gates"])
            self.assertEqual(data["gates"][gate], [])
        self.assertNotIn("nested", data["gates"])
        proc = self.run_cli(["check", "--json", "--nested", "--repo", ROOT])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = self.read_json(proc)
        self.assertIn("nested", data["gates"])

    def test_skill_gate_detects_frontmatter_and_role_reference_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_project(tmp)
            self.write(tmp, ".agents/skills/bad-skill/SKILL.md", "# no frontmatter\n")
            self.write(
                tmp,
                ".agents/agents/bad-role.md",
                "---\nname: bad-role\ndescription: bad role\nmode: subagent\nread_only: true\ntools: [read]\nskills: [missing-skill]\nmodel: inherit\n---\n\n# Bad\n",
            )
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = self.read_json(proc)
            codes = [f["code"] for f in data["findings"]]
            self.assertIn("SKILL_FRONTMATTER_MISSING", codes)
            self.assertIn("AGENT_SKILL_REF_MISSING", codes)
            self.assertEqual(data["gates"]["mcp"], [])

    def test_rules_gate_detects_broken_relative_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_project(tmp)
            self.write(tmp, ".agents/rules/common/broken.md", "# Broken\n\nSee [missing](missing-file.md).\n")
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            data = self.read_json(proc)
            self.assertIn("RULE_LINK_BROKEN", [f["code"] for f in data["findings"]])

    def test_memory_gate_detects_missing_and_empty_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_project(tmp)
            self.write(tmp, ".agents/memorys/status.md", "")
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in self.read_json(proc)["findings"]]
            self.assertIn("MEMORY_FILE_EMPTY", codes)
            self.assertIn("MEMORY_FILE_MISSING", codes)

    def test_drift_gate_detects_markers_and_lock_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_project(tmp)
            self.write(tmp, "AGENTS.md", "# Hub\n<!-- BEGIN:agents-skills -->\nno end\n")
            self.write(
                tmp,
                ".agents/kit.lock",
                json.dumps({"schema": 1, "kit_version": "0.1.0", "files": {".agents/targets.json": "badhash"}}),
            )
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            codes = [f["code"] for f in self.read_json(proc)["findings"]]
            self.assertIn("DRIFT_MARKER_UNCLOSED", codes)
            self.assertIn("DRIFT_LOCK_MISMATCH", codes)

    def test_nested_gate_is_read_only_and_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_project(tmp)
            nested = os.path.join(tmp, "nested")
            os.makedirs(os.path.join(nested, ".agents"))
            path = self.write(nested, ".agents/targets.json", json.dumps({"schema": 3, "hosts": []}))
            with open(path, encoding="utf-8") as handle:
                before = handle.read()
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertNotIn("NESTED_PROJECT_FOUND", [f["code"] for f in self.read_json(proc)["findings"]])
            proc = self.run_cli(["--repo", tmp, "check", "--nested", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = self.read_json(proc)
            nested_findings = data["gates"]["nested"]
            self.assertEqual(len(nested_findings), 1)
            self.assertEqual(nested_findings[0]["code"], "NESTED_PROJECT_FOUND")
            self.assertEqual(nested_findings[0]["severity"], "warning")
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), before)


if __name__ == "__main__":
    unittest.main()
