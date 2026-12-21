# -*- coding: utf-8 -*-
import hashlib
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

    def test_repo_self_hosts_packs_lock_and_declarations(self):
        targets_path = os.path.join(ROOT, ".agents", "targets.json")
        lock_path = os.path.join(ROOT, ".agents", "kit.lock")
        self.assertTrue(os.path.isfile(lock_path), "repository should track its own packs ledger")
        with open(targets_path, encoding="utf-8") as handle:
            targets = json.load(handle)
        with open(lock_path, encoding="utf-8") as handle:
            lock = json.load(handle)
        declared = set(targets.get("packs") or [])
        selected = set(lock.get("packs", {}).get("selected") or [])
        self.assertTrue(declared, "repository should declare preset packs")
        self.assertTrue(declared <= selected, sorted(declared - selected))
        for rel, record in lock.get("packs", {}).get("files", {}).items():
            path = os.path.join(ROOT, *rel.split("/"))
            self.assertTrue(os.path.isfile(path), rel)
            if record.get("overridden"):
                continue
            with open(path, "rb") as handle:
                digest = hashlib.sha256(handle.read()).hexdigest()
            self.assertEqual(digest, record["sha256"], rel)
        proc = self.run_cli(["--repo", ROOT, "status", "--json"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        status_data = self.read_json(proc)
        lock_summary = status_data.get("lock") or {}
        self.assertTrue(declared <= set(lock_summary.get("packs_selected") or []))
        self.assertEqual(lock_summary.get("packs_file_count"), len(lock["packs"]["files"]))
        self.assertEqual(
            sorted(lock_summary.get("packs_overridden") or []),
            sorted(path for path, record in lock["packs"]["files"].items() if record.get("overridden")),
        )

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

    def test_nested_gate_reports_adjacent_siblings(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_project(tmp)
            for name in ("aa", "bb", "cc"):
                nested = os.path.join(tmp, name)
                os.makedirs(os.path.join(nested, ".agents"))
                self.write(nested, ".agents/targets.json", json.dumps({"schema": 3, "hosts": []}))
            proc = self.run_cli(["--repo", tmp, "check", "--nested", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            paths = sorted(f["path"] for f in self.read_json(proc)["gates"]["nested"])
            self.assertEqual(paths, ["aa", "bb", "cc"])

    def test_repo_uses_pack_audit_and_adjudication_skills(self):
        skills = ("doc-audit", "repo-audit", "adjudication-walkthrough", "memory-curation")
        for name in skills:
            pack_file = os.path.join(ROOT, "packs", "skills", name, "SKILL.md")
            repo_file = os.path.join(ROOT, ".agents", "skills", name, "SKILL.md")
            self.assertTrue(os.path.isfile(pack_file), name)
            self.assertTrue(os.path.isfile(repo_file), name)
            with open(pack_file, "rb") as handle:
                pack_bytes = handle.read()
            with open(repo_file, "rb") as handle:
                repo_bytes = handle.read()
            self.assertEqual(pack_bytes, repo_bytes, name)
        with open(os.path.join(ROOT, ".agents", "targets.json"), encoding="utf-8") as handle:
            targets = json.load(handle)
        for pack_id in ("skills/doc-audit", "skills/repo-audit", "skills/adjudication-walkthrough", "skills/memory-curation"):
            self.assertIn(pack_id, targets["packs"])
        with open(os.path.join(ROOT, ".agents", "agents", "code-reviewer.md"), encoding="utf-8") as handle:
            self.assertIn("doc-audit", handle.read())
        with open(os.path.join(ROOT, ".agents", "agents", "maintainer.md"), encoding="utf-8") as handle:
            maintainer = handle.read()
        self.assertIn("doc-audit", maintainer)
        self.assertIn("adjudication-walkthrough", maintainer)
        self.assertIn("memory-curation", maintainer)


if __name__ == "__main__":
    unittest.main()
