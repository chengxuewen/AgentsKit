# -*- coding: utf-8 -*-
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = ROOT
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tests._support import run_cli as _shared_run_cli  # noqa: E402


class GovernanceGateTest(unittest.TestCase):
    def run_cli(self, args, cwd=None):
        return _shared_run_cli(args, cwd=cwd)

    def init_project(self, tmp):
        proc = self.run_cli(["--repo", tmp, "init"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with open(os.path.join(tmp, "pixi.toml"), "w", encoding="utf-8") as handle:
            handle.write("[environments]\nserena = { features = [\"serena\"] }\n[tasks]\nmcp-serena = \"serena start-mcp-server --context=ide --project-from-cwd\"\n")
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
        proc = self.run_cli(["--repo", ROOT, "packs", "install", "--declared", "--dry-run"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("would write", proc.stdout)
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
        health = lock_summary.get("packs_health") or {}
        self.assertEqual(health.get("total"), len(lock["packs"]["files"]))
        self.assertEqual(health.get("clean"), health.get("total"))
        for key in ("stale", "modified", "missing", "overridden", "override_source_updated", "source_unavailable"):
            self.assertEqual(health.get(key), [], key)
        self.assertTrue(os.path.isfile(os.path.join(ROOT, ".agents", "rules", "agentskit", "constraints.md")))

    def test_repo_self_hosts_full_pack_capabilities(self):
        with open(os.path.join(ROOT, ".agents", "targets.json"), encoding="utf-8") as handle:
            targets = json.load(handle)
        with open(os.path.join(ROOT, "packs", "profiles", "full.json"), encoding="utf-8") as handle:
            full_profile = json.load(handle)
        with open(os.path.join(ROOT, "packs", "index.json"), encoding="utf-8") as handle:
            index = json.load(handle)
        capability_ids = [p for p in full_profile["packs"] if not p.startswith("memorys/")]
        declared = set(targets.get("packs") or [])
        self.assertTrue(set(capability_ids) <= declared, sorted(set(capability_ids) - declared))

        entries = index["entries"]
        skill_ids = [e["id"] for e in entries if e["kind"] == "skill"]
        agent_ids = [e["id"] for e in entries if e["kind"] == "agent"]
        team_ids = [e["id"] for e in entries if e["kind"] == "team"]
        rule_ids = [e["id"] for e in entries if e["kind"] == "rules"]
        self.assertEqual(len(skill_ids), 58)
        self.assertEqual(len(agent_ids), 27)
        self.assertEqual(len(team_ids), 10)
        self.assertEqual(len(rule_ids), 17)

        # Single authoring source: all pack capability entries live under .agents, not duplicated in packs/.
        for entry in entries:
            if entry["kind"] not in ("rules", "skill", "agent", "team"):
                continue
            rel = entry["path"]
            self.assertTrue(os.path.exists(os.path.join(ROOT, ".agents", *rel.split("/"))), rel)
            self.assertFalse(os.path.exists(os.path.join(ROOT, "packs", *rel.split("/"))), rel)

        agent_skills = sorted(
            name for name in os.listdir(os.path.join(ROOT, ".agents", "skills"))
            if os.path.isfile(os.path.join(ROOT, ".agents", "skills", name, "SKILL.md"))
        )
        self.assertEqual(len(agent_skills), 58)
        local_agents = set(os.listdir(os.path.join(ROOT, ".agents", "agents")))
        for entry in entries:
            if entry["kind"] == "agent":
                self.assertIn(entry["path"].split("/")[-1], local_agents)
        self.assertIn("maintainer.md", local_agents)
        local_teams = sorted(
            name for name in os.listdir(os.path.join(ROOT, ".agents", "teams"))
            if name.endswith(".md")
        )
        self.assertEqual(len(local_teams), 10)
        rule_packs = sorted(
            name for name in os.listdir(os.path.join(ROOT, ".agents", "rules"))
            if os.path.isdir(os.path.join(ROOT, ".agents", "rules", name))
        )
        self.assertEqual(len(rule_packs), 18)  # 17 pack rule dirs + local agentskit
        self.assertIn("agentskit", rule_packs)

        rendered_agents = sorted(
            name for name in os.listdir(os.path.join(ROOT, ".opencode", "agents"))
            if name.endswith(".md")
        )
        self.assertEqual(len(rendered_agents), len(agent_ids) + 1)
        with open(os.path.join(ROOT, "AGENTS.md"), encoding="utf-8") as handle:
            hub = handle.read()
        for skill_name in ("test-driven-development", "skill-router", "systematic-debugging"):
            self.assertIn("`%s`" % skill_name, hub)

    def test_lock_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_project(tmp)
            self.write(
                tmp,
                ".agents/kit.lock",
                json.dumps({"schema": 1, "kit_version": "0.1.0", "files": {"../../outside": "abc"}}),
            )
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            codes = [f["code"] for f in self.read_json(proc)["findings"]]
            self.assertIn("DRIFT_LOCK_INVALID", codes)
            proc = self.run_cli(["--repo", tmp, "status", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(any("invalid path" in err for err in self.read_json(proc)["error_messages"]))
            self.write(
                tmp,
                ".agents/kit.lock",
                json.dumps({
                    "schema": 1,
                    "kit_version": "0.1.0",
                    "packs": {"selected": ["rules/common"], "files": {"packs/rules/common.md": {"sha256": "abc", "pack": "rules/common"}}},
                }),
            )
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            codes = [f["code"] for f in self.read_json(proc)["findings"]]
            self.assertIn("DRIFT_LOCK_INVALID", codes)

    def test_rule_links_cannot_escape_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_project(tmp)
            self.write(tmp, ".agents/rules/common/escape.md", "# Escape\n\nSee [secret](../../../../etc/passwd).\n")
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            findings = self.read_json(proc)["findings"]
            self.assertTrue(any(f["code"] == "RULE_LINK_BROKEN" and "escapes" in f["message"] for f in findings))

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

    def test_skill_gate_validates_workflow_tier_and_requires(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_project(tmp)
            def skill(name, frontmatter):
                return "---\nname: %s\ndescription: %s skill\n%s---\n\n# %s\n" % (name, name, frontmatter, name)
            self.write(tmp, ".agents/skills/base/SKILL.md", skill("base", ""))
            self.write(
                tmp,
                ".agents/skills/wf-unknown/SKILL.md",
                skill("wf-unknown", "tier: workflow\nrequires: [base, missing]\n"),
            )
            self.write(
                tmp,
                ".agents/skills/wf-depth/SKILL.md",
                skill("wf-depth", "tier: workflow\nrequires: [wf-unknown]\n"),
            )
            self.write(tmp, ".agents/skills/wf-empty/SKILL.md", skill("wf-empty", "tier: workflow\n"))
            self.write(tmp, ".agents/skills/bad-tier/SKILL.md", skill("bad-tier", "tier: team\n"))
            self.write(
                tmp,
                ".agents/skills/bad-requires/SKILL.md",
                skill("bad-requires", "requires: [base]\n"),
            )
            self.write(
                tmp,
                ".agents/skills/wf-self/SKILL.md",
                skill("wf-self", "tier: workflow\nrequires: [wf-self]\n"),
            )
            self.write(
                tmp,
                ".agents/skills/wf-dup/SKILL.md",
                skill("wf-dup", "tier: workflow\nrequires: [base, base]\n"),
            )
            self.write(
                tmp,
                ".agents/skills/wf-empty-list/SKILL.md",
                skill("wf-empty-list", "tier: workflow\nrequires: []\n"),
            )
            self.write(
                tmp,
                ".agents/skills/bad-type/SKILL.md",
                skill("bad-type", "tier: workflow\nrequires: base\n"),
            )
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            codes = [f["code"] for f in self.read_json(proc)["findings"]]
            for code in (
                "SKILL_REQUIRES_UNKNOWN",
                "SKILL_WORKFLOW_DEPTH",
                "SKILL_REQUIRES_MISSING",
                "SKILL_TIER_INVALID",
                "SKILL_REQUIRES_ON_NON_WORKFLOW",
                "SKILL_REQUIRES_SELF",
                "SKILL_REQUIRES_INVALID",
                "SKILL_REQUIRES_EMPTY",
            ):
                self.assertIn(code, codes)

    def test_rules_gate_detects_broken_relative_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_project(tmp)
            self.write(tmp, ".agents/rules/common/broken.md", "# Broken\n\nSee [missing](missing-file.md).\n")
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            data = self.read_json(proc)
            self.assertIn("RULE_LINK_BROKEN", [f["code"] for f in data["findings"]])

    def test_rules_gate_ignores_code_links_and_accepts_titles(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_project(tmp)
            self.write(tmp, ".agents/rules/common/target.md", "# Target\n")
            self.write(
                tmp,
                ".agents/rules/common/doc.md",
                "# Doc\n\nSee [target](target.md \"title\") and [space](target.md).\n\n```markdown\n[missing](not-real.md)\n```\n\nInline `[missing](not-real.md)` too.\n",
            )
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_rules_gate_skips_hidden_vendor_and_nested_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_project(tmp)
            self.write(tmp, ".agents/.pixi/dep/README.md", "# Hidden\n\nSee [missing](gone.md).\n")
            self.write(tmp, ".agents/node_modules/pkg/README.md", "# Vendor\n\nSee [missing](gone.md).\n")
            self.write(tmp, ".agents/vendor/.git/HEAD", "ref: refs/heads/main\n")
            self.write(tmp, ".agents/vendor/README.md", "# Nested\n\nSee [missing](gone.md).\n")
            self.write(tmp, ".agents/tmp/sdd/plan.md", "# Scratch\n\nSee [missing](gone.md).\n")
            self.write(tmp, ".agents/rules/common/broken.md", "# Broken\n\nSee [missing](missing-file.md).\n")
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1)
            data = self.read_json(proc)
            findings = [f for f in data["findings"] if f["code"] == "RULE_LINK_BROKEN"]
            self.assertEqual([f["path"] for f in findings], [".agents/rules/common/broken.md"])

    def test_memory_gate_reports_dangling_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.init_project(tmp)
            memory_dir = os.path.join(tmp, ".agents", "memorys")
            if os.path.islink(memory_dir) or os.path.isfile(memory_dir):
                os.unlink(memory_dir)
            elif os.path.isdir(memory_dir):
                shutil.rmtree(memory_dir)
            try:
                os.symlink("missing-memory-dir", memory_dir)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            proc = self.run_cli(["--repo", tmp, "check", "--json"])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            codes = [f["code"] for f in self.read_json(proc)["findings"]]
            self.assertIn("MEMORY_DIR_SYMLINK", codes)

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
            repo_file = os.path.join(ROOT, ".agents", "skills", name, "SKILL.md")
            self.assertTrue(os.path.isfile(repo_file), name)
            self.assertFalse(os.path.exists(os.path.join(ROOT, "packs", "skills", name)), name)
        with open(os.path.join(ROOT, ".agents", "targets.json"), encoding="utf-8") as handle:
            targets = json.load(handle)
        for pack_id in ("skills/doc-audit", "skills/repo-audit", "skills/adjudication-walkthrough", "skills/memory-curation"):
            self.assertIn(pack_id, targets["packs"])
        with open(os.path.join(ROOT, ".agents", "agents", "code-reviewer.md"), encoding="utf-8") as handle:
            self.assertIn("requesting-code-review", handle.read())
        self.assertTrue(
            os.path.isfile(os.path.join(ROOT, ".agents", "rules", "agentskit", "code-review.md"))
        )
        with open(os.path.join(ROOT, ".agents", "agents", "maintainer.md"), encoding="utf-8") as handle:
            maintainer = handle.read()
        self.assertIn("doc-audit", maintainer)
        self.assertIn("adjudication-walkthrough", maintainer)
        self.assertIn("memory-curation", maintainer)


if __name__ == "__main__":
    unittest.main()
