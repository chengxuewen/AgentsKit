# -*- coding: utf-8 -*-
"""Validation tests for built-in preset packs (rules/skills/agents/teams/memorys)."""

from __future__ import annotations

import itertools
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKS = os.path.join(ROOT, "packs")
AGENTS_ROOT = os.path.join(ROOT, ".agents")
SKILLS_DIR = os.path.join(AGENTS_ROOT, "skills")
AGENTS_DIR = os.path.join(AGENTS_ROOT, "agents")
TEAMS_DIR = os.path.join(AGENTS_ROOT, "teams")
RULES_DIR = os.path.join(AGENTS_ROOT, "rules")
MEMORYS_DIR = os.path.join(PACKS, "memorys")
PACK_ROLE_FILES = {"%s.md" % name for name in (
    "tech-lead", "planner", "architect", "tdd-guide", "code-reviewer",
    "security-reviewer", "build-error-resolver", "e2e-runner",
    "refactor-cleaner", "doc-updater", "doc-reviewer", "performance-reviewer",
    "api-designer", "frontend-engineer", "accessibility-reviewer", "researcher",
    "release-reviewer", "review-lead", "design-lead", "python-reviewer",
    "rust-reviewer", "typescript-reviewer", "cpp-reviewer", "go-reviewer",
    "test-engineer", "sre-reviewer", "design-reviewer",
)}


def _pack_content_path(rel):
    if rel.startswith(("rules/", "skills/", "agents/", "teams/")):
        return os.path.join(AGENTS_ROOT, *rel.split("/"))
    return os.path.join(PACKS, *rel.split("/"))

SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SECRET_FILE_RE = re.compile(r"(^\.env$|private[-_]?key|id_rsa)", re.I)
LANG_PACKS = [
    "c", "cpp", "csharp", "dart", "golang", "java", "kotlin", "perl", "php",
    "python", "rust", "shell", "sql", "swift", "typescript", "web",
]
COMMON_RULES = [
    "agents.md", "code-review.md", "coding-style.md", "constraints.md",
    "decision-gates.md", "development-workflow.md", "edit-safety.md",
    "git-workflow.md", "hooks.md", "lesson-memory.md", "patterns.md",
    "performance.md", "security.md", "skill-guide.md", "testing.md",
    "communication.md", "tool-routing.md", "platform-compatibility.md",
    "containers.md", "observability.md", "accessibility.md",
    "database-migrations.md",
]
LANG_RULE_FILES = [
    "coding-style.md", "hooks.md", "patterns.md", "security.md", "testing.md",
]
EXPECTED_SKILLS = [
    "adjudication-walkthrough",
    "memory-curation",
    "using-skills", "brainstorming", "writing-plans", "executing-plans",
    "subagent-driven-development", "dispatching-parallel-agents",
    "test-driven-development", "systematic-debugging",
    "verification-before-completion", "requesting-code-review",
    "receiving-code-review", "using-git-worktrees",
    "finishing-a-development-branch", "writing-skills", "think-before-act",
    "skill-router", "lesson-review", "doc-audit", "repo-audit",
    "self-governance", "ecosystem-scan", "code-simplification",
    "incremental-implementation", "api-interface-design", "browser-testing",
    "frontend-design", "ci-cd-automation", "context-engineering",
    "performance-optimization", "security-hardening",
    "source-driven-development", "test-harness",
    "spec-driven-development", "domain-modeling", "doubt-driven-development",
    "accessibility-engineering", "observability-and-instrumentation",
    "documentation-and-adrs", "deprecation-and-migration",
    "shipping-and-launch", "mcp-server-builder", "handoff",
    "session-diagnosis", "research", "codebase-design", "prototype",
    "deliver-feature", "review-change", "debug-fix", "refactor-architecture",
    "ui-delivery", "security-release", "research-decide", "docs-governance",
    "expert-panel-review", "decision-lenses",
]
WORKFLOW_REQUIRES = {
    "deliver-feature": [
        "brainstorming", "spec-driven-development", "writing-plans",
        "incremental-implementation", "test-driven-development",
        "verification-before-completion", "shipping-and-launch",
    ],
    "review-change": [
        "requesting-code-review", "receiving-code-review",
        "code-simplification", "verification-before-completion",
    ],
    "debug-fix": [
        "systematic-debugging", "test-driven-development",
        "verification-before-completion",
    ],
    "refactor-architecture": [
        "codebase-design", "code-simplification",
        "incremental-implementation", "verification-before-completion",
    ],
    "ui-delivery": [
        "frontend-design", "accessibility-engineering", "browser-testing",
        "verification-before-completion", "shipping-and-launch",
    ],
    "security-release": [
        "security-hardening", "verification-before-completion",
        "shipping-and-launch",
    ],
    "research-decide": [
        "research", "brainstorming", "domain-modeling",
        "documentation-and-adrs",
    ],
    "docs-governance": [
        "documentation-and-adrs", "doc-audit", "repo-audit", "self-governance",
    ],
}
EXPECTED_ROLES = [
    "tech-lead", "planner", "architect", "tdd-guide", "code-reviewer",
    "security-reviewer", "build-error-resolver", "e2e-runner",
    "refactor-cleaner", "doc-updater", "doc-reviewer", "performance-reviewer",
    "api-designer", "frontend-engineer", "accessibility-reviewer", "researcher",
    "release-reviewer", "review-lead", "design-lead", "python-reviewer",
    "rust-reviewer", "typescript-reviewer", "cpp-reviewer", "go-reviewer",
    "test-engineer", "sre-reviewer", "design-reviewer",
]
EXPECTED_TEAMS = [
    "feature-delivery-team", "debugging-response-team", "code-review-board",
    "security-audit-team", "release-readiness-team", "docs-governance-team",
    "ui-design-team", "architecture-review-team", "migration-team",
    "incident-postmortem-team",
]
MEMORY_FILES = ["status.md", "conventions.md", "decisions.md", "pitfalls.md", "backlog.md", "history-archive.md"]
EXPECTED_PROFILES = ["minimal", "standard", "product-delivery", "frontend", "backend-security", "full"]
PIPELINE_SKILLS = [
    "spec-driven-development",
    "api-interface-design",
    "frontend-design",
    "incremental-implementation",
    "browser-testing",
    "shipping-and-launch",
]
READ_ONLY_TOOLS = {"read", "grep", "glob"}
FORBIDDEN_DEFAULT_EXTENSIONS = {".py", ".sh", ".bash", ".cmd", ".bat", ".js", ".ts", ".ps1", ".rb", ".pl"}

# Description budgets keep the always-loaded metadata affordable for model routing.
SKILLS_DESC_BUDGET = 16000
AGENTS_DESC_BUDGET = 7000
TEAMS_DESC_BUDGET = 4000
MAX_SKILL_LINES = 300


def _split_frontmatter(text):
    if not text.startswith("---"):
        return None, text
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    try:
        end = lines.index("---", 1)
    except ValueError:
        return None, text
    return lines[1:end], "\n".join(lines[end + 1:])


def _parse_scalar(raw):
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1].replace('\\"', '"')
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part) for part in inner.split(",")]
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    return value


def parse_frontmatter(text):
    meta_lines, body = _split_frontmatter(text)
    if meta_lines is None:
        return None, text
    data = {}
    current_key = None
    for line in meta_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if line.lstrip().startswith("- ") and current_key:
            if not isinstance(data.get(current_key), list):
                data[current_key] = []
            data[current_key].append(_parse_scalar(line.lstrip()[2:].strip()))
            continue
        if ":" not in line:
            continue
        key, raw = line.split(":", 1)
        key = key.strip()
        value = raw.strip()
        if value == "":
            data[key] = []
            current_key = key
        else:
            data[key] = _parse_scalar(value)
            current_key = None
    return data, body


def _read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def _skill_meta():
    result = {}
    for dirname in sorted(os.listdir(SKILLS_DIR)):
        path = os.path.join(SKILLS_DIR, dirname, "SKILL.md")
        if os.path.isfile(path):
            meta, _ = parse_frontmatter(_read(path))
            if meta:
                result[meta.get("name")] = meta
    return result


def _role_meta():
    result = {}
    for filename in sorted(PACK_ROLE_FILES):
        path = os.path.join(AGENTS_DIR, filename)
        if not os.path.isfile(path):
            continue
        meta, _ = parse_frontmatter(_read(path))
        if meta:
            result[meta.get("name")] = meta
    return result


def _tokens(text):
    return set(re.findall(r"[a-z0-9]+", str(text).lower()))


class PresetPacksTest(unittest.TestCase):
    def test_rule_packs_layout_and_frontmatter(self):
        common_dir = os.path.join(RULES_DIR, "common")
        self.assertTrue(os.path.isdir(common_dir))
        common_files = sorted(f for f in os.listdir(common_dir) if f.endswith(".md"))
        self.assertEqual(common_files, sorted(COMMON_RULES))
        for name in COMMON_RULES:
            text = _read(os.path.join(common_dir, name))
            self.assertTrue(text.startswith("# "), name)
            self.assertGreater(len(text.strip()), 40, name)
        for lang in LANG_PACKS:
            pack_dir = os.path.join(RULES_DIR, lang)
            self.assertTrue(os.path.isdir(pack_dir), lang)
            expected = list(LANG_RULE_FILES)
            if lang == "web":
                expected += ["design-quality.md", "performance.md", "accessibility.md"]
            actual = sorted(f for f in os.listdir(pack_dir) if f.endswith(".md"))
            self.assertEqual(actual, sorted(expected), lang)
            for name in expected:
                text = _read(os.path.join(pack_dir, name))
                meta, body = parse_frontmatter(text)
                self.assertIsNotNone(meta, "%s/%s missing frontmatter" % (lang, name))
                self.assertIn("paths", meta, "%s/%s missing paths" % (lang, name))
                self.assertIsInstance(meta["paths"], list, "%s/%s paths must be list" % (lang, name))
                self.assertTrue(meta["paths"], "%s/%s empty paths" % (lang, name))
                self.assertIn("../common/", body, "%s/%s should reference common rule" % (lang, name))
        self.assertTrue(os.path.isfile(os.path.join(PACKS, "rules", "README.md")))
        rule_files = sum(
            len([f for f in os.listdir(os.path.join(RULES_DIR, pack)) if f.endswith(".md")])
            for pack in ["common"] + LANG_PACKS
        )
        self.assertEqual(rule_files, 105)

    def test_readme_skill_counts_match_catalog(self):
        specialist_count = len(EXPECTED_SKILLS) - len(WORKFLOW_REQUIRES)
        total_count = len(EXPECTED_SKILLS)
        self.assertEqual(specialist_count, 50)
        self.assertEqual(total_count, 58)
        for name, english in (("README.md", True), ("README.zh-CN.md", False)):
            with open(os.path.join(ROOT, name), encoding="utf-8") as handle:
                text = handle.read()
            if english:
                self.assertRegex(text, r"\b%d\b[^\n]{0,40}specialist" % specialist_count)
                self.assertRegex(text, r"\b%d\b[^\n]{0,30}skills" % total_count)
                self.assertNotRegex(text, r"\b48\b[^\n]{0,40}specialist")
            else:
                self.assertIn("%d 个" % specialist_count, text)
                self.assertIn("%d 个技能" % total_count, text)
                self.assertNotIn("48 个仍可直接调用的专项技能", text)

    def test_skills_frontmatter_uniqueness_catalog_and_budget(self):
        dirs = sorted(d for d in os.listdir(SKILLS_DIR) if os.path.isdir(os.path.join(SKILLS_DIR, d)))
        self.assertEqual(len(dirs), 58)
        names = []
        total_chars = 0
        for dirname in dirs:
            path = os.path.join(SKILLS_DIR, dirname, "SKILL.md")
            self.assertTrue(os.path.isfile(path), dirname)
            text = _read(path)
            meta, body = parse_frontmatter(text)
            self.assertIsNotNone(meta, "%s missing frontmatter" % dirname)
            name = meta.get("name")
            self.assertEqual(name, dirname, "%s name mismatch" % dirname)
            self.assertTrue(SKILL_NAME_RE.match(str(name)), name)
            self.assertLessEqual(len(str(name)), 64, name)
            description = str(meta.get("description", "")).strip()
            self.assertTrue(description, "%s missing description" % dirname)
            self.assertLessEqual(len(description), 1024, "%s description too long" % dirname)
            total_chars += len(description)
            self.assertTrue(body.strip(), "%s empty body" % dirname)
            self.assertLessEqual(len(text.splitlines()), MAX_SKILL_LINES, "%s body too long" % dirname)
            tier = str(meta.get("tier") or "specialist").strip()
            if name in WORKFLOW_REQUIRES:
                self.assertEqual(tier, "workflow", name)
                self.assertEqual(meta.get("requires"), WORKFLOW_REQUIRES[name], name)
                for required in WORKFLOW_REQUIRES[name]:
                    self.assertIn(required, EXPECTED_SKILLS, name)
                    self.assertNotIn(required, WORKFLOW_REQUIRES, name)
            else:
                self.assertEqual(tier, "specialist", name)
                self.assertNotIn("requires", meta, name)
            names.append(name)
        self.assertEqual(len(names), len(set(names)), "duplicate skill names")
        self.assertEqual(set(names), set(EXPECTED_SKILLS))
        self.assertLessEqual(total_chars, SKILLS_DESC_BUDGET, "skill descriptions exceed budget")
        # no duplicate descriptions inside a kind
        descs = [str(_skill_meta()[n].get("description", "")).strip() for n in names]
        self.assertEqual(len(descs), len(set(descs)), "duplicate skill descriptions")
        catalog = _read(os.path.join(PACKS, "skills", "README.md"))
        for name in names:
            self.assertIn("`%s`" % name, catalog, name)

    def test_workflow_skills_include_conditional_mcp_triggers(self):
        for name in ("debug-fix", "deliver-feature", "review-change", "ui-delivery", "browser-testing"):
            body = _read(os.path.join(SKILLS_DIR, name, "SKILL.md"))
            self.assertIn("MCP", body, name)
            self.assertIn("fall back", body.lower(), name)
        for name in ("debug-fix", "deliver-feature", "review-change", "ui-delivery"):
            body = _read(os.path.join(SKILLS_DIR, name, "SKILL.md"))
            self.assertIn("local-codegraph", body, name)
            self.assertIn("local-serena", body, name)
        self.assertIn("local-playwright", _read(os.path.join(SKILLS_DIR, "ui-delivery", "SKILL.md")))
        self.assertIn("local-playwright", _read(os.path.join(SKILLS_DIR, "browser-testing", "SKILL.md")))

    def test_agents_frontmatter_references_contracts_and_budget(self):
        skill_names = set(_skill_meta().keys())
        files = sorted(f for f in os.listdir(AGENTS_DIR) if f in PACK_ROLE_FILES)
        self.assertEqual(len(files), 27)
        roles = []
        total_chars = 0
        for filename in files:
            path = os.path.join(AGENTS_DIR, filename)
            meta, body = parse_frontmatter(_read(path))
            self.assertIsNotNone(meta, "%s missing frontmatter" % filename)
            name = meta.get("name")
            self.assertEqual(name, filename[:-3], "%s name mismatch" % filename)
            self.assertIn(meta.get("mode"), ("primary", "subagent"), filename)
            self.assertIsInstance(meta.get("read_only"), bool, filename)
            tools = meta.get("tools")
            self.assertIsInstance(tools, list, filename)
            self.assertTrue(tools, filename)
            skills = meta.get("skills")
            self.assertIsInstance(skills, list, filename)
            self.assertTrue(skills, filename)
            for skill in skills:
                self.assertIn(skill, skill_names, "%s references unknown skill %s" % (filename, skill))
            if meta.get("read_only"):
                for tool in tools:
                    self.assertIn(tool, READ_ONLY_TOOLS, "%s read_only role has tool %s" % (filename, tool))
            else:
                self.assertTrue(set(tools) & {"edit", "write", "shell"}, "%s write role lacks write/exec tool" % filename)
            description = str(meta.get("description", "")).strip()
            self.assertTrue(description, filename)
            self.assertLessEqual(len(description), 1024, filename)
            total_chars += len(description)
            self.assertTrue(body.strip(), filename)
            for section in ("## Output format", "## Stop conditions and obstacles", "## When not to use"):
                self.assertIn(section, body, "%s missing %s" % (filename, section))
            roles.append(name)
        self.assertEqual(len(roles), len(set(roles)), "duplicate role names")
        self.assertEqual(set(roles), set(EXPECTED_ROLES))
        self.assertLessEqual(total_chars, AGENTS_DESC_BUDGET, "agent descriptions exceed budget")
        catalog = _read(os.path.join(PACKS, "agents", "README.md"))
        for name in roles:
            self.assertIn("`%s`" % name, catalog, name)

    def test_teams_frontmatter_references_metadata_and_catalog(self):
        role_names = set(_role_meta().keys())
        skill_names = set(_skill_meta().keys())
        files = sorted(f for f in os.listdir(TEAMS_DIR) if f.endswith(".md"))
        self.assertEqual(files, ["%s.md" % name for name in sorted(EXPECTED_TEAMS)])
        teams = []
        total_chars = 0
        for filename in files:
            path = os.path.join(TEAMS_DIR, filename)
            meta, body = parse_frontmatter(_read(path))
            self.assertIsNotNone(meta, "%s missing frontmatter" % filename)
            name = meta.get("name")
            self.assertEqual(name, filename[:-3], "%s name mismatch" % filename)
            self.assertEqual(meta.get("mode"), "primary", filename)
            self.assertIn(meta.get("lead"), role_names, "%s unknown lead" % filename)
            members = meta.get("members")
            self.assertIsInstance(members, list, filename)
            self.assertTrue(members, filename)
            for member in members:
                self.assertIn(member, role_names, "%s unknown member %s" % (filename, member))
                self.assertNotEqual(member, meta.get("lead"), "%s lead duplicated in members" % filename)
            skills = meta.get("skills")
            self.assertIsInstance(skills, list, filename)
            self.assertTrue(skills, filename)
            for skill in skills:
                self.assertIn(skill, skill_names, "%s unknown skill %s" % (filename, skill))
            description = str(meta.get("description", "")).strip()
            self.assertTrue(description, filename)
            self.assertLessEqual(len(description), 1024, filename)
            total_chars += len(description)
            self.assertTrue(str(meta.get("when_not_to_use", "")).strip(), filename)
            max_rounds = int(str(meta.get("max_rounds", "0")))
            self.assertGreaterEqual(max_rounds, 1, filename)
            self.assertLessEqual(max_rounds, 10, filename)
            for field in ("stop_conditions", "deliverables"):
                value = meta.get(field)
                self.assertIsInstance(value, list, "%s %s must be list" % (filename, field))
                self.assertTrue(value, "%s %s empty" % (filename, field))
            self.assertTrue(str(meta.get("handoff", "")).strip(), filename)
            self.assertTrue(body.strip(), filename)
            self.assertIn("## Deliverables and handoff", body, filename)
            self.assertTrue(("## When not to use" in body or "## When Not to Use" in body), filename)
            teams.append(name)
        self.assertEqual(len(teams), len(set(teams)), "duplicate team names")
        self.assertEqual(set(teams), set(EXPECTED_TEAMS))
        self.assertLessEqual(total_chars, TEAMS_DESC_BUDGET, "team descriptions exceed budget")
        catalog = _read(os.path.join(PACKS, "teams", "README.md"))
        for name in teams:
            self.assertIn("`%s`" % name, catalog, name)

    def test_layered_workflow_entry_skills(self):
        meta_by_name = _skill_meta()
        index = json.loads(_read(os.path.join(PACKS, "index.json")))
        entries = {e["id"]: e for e in index["entries"]}
        for name, requires in WORKFLOW_REQUIRES.items():
            meta = meta_by_name[name]
            self.assertEqual(meta.get("tier"), "workflow", name)
            self.assertEqual(meta.get("requires"), requires, name)
            body = _read(os.path.join(SKILLS_DIR, name, "SKILL.md"))
            for marker in ("## User-Visible Plan", "## Phase Flow", "## Loading Contract", "## Stop / Escalate"):
                self.assertIn(marker, body, "%s missing %s" % (name, marker))
            self.assertNotIn("``", body, "%s has malformed double-backtick code spans" % name)
            self.assertIn("fall back to `skill-router`/`using-skills`", body, name)
            for required in requires:
                self.assertIn(required, body, "%s does not mention required skill %s" % (name, required))
            entry = entries["skills/" + name]
            self.assertEqual(entry.get("tier"), "workflow", name)
            self.assertEqual(entry.get("requires"), ["skills/" + r for r in requires], name)
        for name in EXPECTED_SKILLS:
            if name in WORKFLOW_REQUIRES:
                continue
            self.assertNotIn("requires", meta_by_name[name], name)
            self.assertNotEqual(entries["skills/" + name].get("tier"), "workflow", name)
        root_agents = _read(os.path.join(ROOT, "AGENTS.md"))
        self.assertIn("### Workflow Entry Skills", root_agents)
        self.assertIn("### Specialist Skills", root_agents)
        self.assertLess(root_agents.index("### Workflow Entry Skills"), root_agents.index("### Specialist Skills"))
        for name in WORKFLOW_REQUIRES:
            self.assertLess(root_agents.index("`%s`" % name), root_agents.index("### Specialist Skills"))
        root_agents_zh = _read(os.path.join(ROOT, "AGENTS.zh-CN.md"))
        self.assertIn("### 工作流入口技能", root_agents_zh)
        self.assertIn("### 专项技能", root_agents_zh)
        self.assertLess(root_agents_zh.index("### 工作流入口技能"), root_agents_zh.index("### 专项技能"))
        for name in WORKFLOW_REQUIRES:
            self.assertLess(root_agents_zh.index("`%s`" % name), root_agents_zh.index("### 专项技能"))

    def test_description_similarity_guard(self):
        groups = [
            [str(m.get("description", "")) for m in _skill_meta().values()],
            [str(m.get("description", "")) for m in _role_meta().values()],
            [str(parse_frontmatter(_read(os.path.join(TEAMS_DIR, f)))[0].get("description", ""))
             for f in os.listdir(TEAMS_DIR) if f.endswith(".md")],
        ]
        for descriptions in groups:
            for d1, d2 in itertools.combinations(descriptions, 2):
                a, b = _tokens(d1), _tokens(d2)
                if not a or not b:
                    continue
                similarity = len(a & b) / float(len(a | b))
                self.assertLessEqual(similarity, 0.8, "descriptions too similar: %r vs %r" % (d1[:60], d2[:60]))

    def test_profiles_are_reference_closed(self):
        index = json.loads(_read(os.path.join(PACKS, "index.json")))
        entries = {e["id"]: e for e in index["entries"]}
        for name in EXPECTED_PROFILES:
            data = json.loads(_read(os.path.join(PACKS, "profiles", name + ".json")))
            selected = set(data["packs"])
            for pack_id in sorted(selected):
                entry = entries[pack_id]
                if entry["kind"] not in ("skill", "agent", "team"):
                    continue
                meta, _ = parse_frontmatter(_read(_pack_content_path(entry["path"])))
                self.assertIsNotNone(meta, pack_id)
                if entry["kind"] == "skill":
                    for required in meta.get("requires") or []:
                        self.assertIn("skills/" + required, selected, "%s: %s requires missing skill %s" % (name, pack_id, required))
                    continue
                for skill in meta.get("skills") or []:
                    self.assertIn("skills/" + skill, selected, "%s: %s references missing skill %s" % (name, pack_id, skill))
                if entry["kind"] == "team":
                    roles = [meta.get("lead")] + list(meta.get("members") or [])
                    for role in roles:
                        if role:
                            self.assertIn("agents/" + str(role), selected, "%s: %s references missing role %s" % (name, pack_id, role))

    def test_default_presets_contain_no_scripts_or_secret_files(self):
        for base in (SKILLS_DIR, AGENTS_DIR, TEAMS_DIR, RULES_DIR, MEMORYS_DIR):
            for dirpath, _, filenames in os.walk(base):
                for filename in filenames:
                    ext = os.path.splitext(filename)[1].lower()
                    self.assertNotIn(ext, FORBIDDEN_DEFAULT_EXTENSIONS, os.path.join(dirpath, filename))
                    self.assertIsNone(SECRET_FILE_RE.search(filename), os.path.join(dirpath, filename))
        # optional namespace assets are not part of default index/profiles
        optional_dir = os.path.join(PACKS, "optional")
        self.assertTrue(os.path.isfile(os.path.join(optional_dir, "README.md")))

    def test_index_json_consistency(self):
        index = json.loads(_read(os.path.join(PACKS, "index.json")))
        self.assertEqual(index["schema"], 1)
        entries = index["entries"]
        ids = [e["id"] for e in entries]
        self.assertEqual(len(ids), len(set(ids)), "duplicate index ids")
        for entry in entries:
            self.assertTrue(entry.get("summary"), entry.get("id"))
            self.assertIn(entry.get("kind"), ("rules", "skill", "agent", "team", "memory", "config"), entry.get("id"))
            self.assertTrue(os.path.exists(_pack_content_path(entry["path"])), entry.get("path"))
            self.assertFalse(str(entry.get("id", "")).startswith("optional/"), entry.get("id"))
        actual = {
            "rules": len([d for d in os.listdir(RULES_DIR) if os.path.isdir(os.path.join(RULES_DIR, d)) and d != "agentskit"]),
            "skill": len(_skill_meta()),
            "agent": len(_role_meta()),
            "team": len(EXPECTED_TEAMS),
            "memory": len(MEMORY_FILES),
            "config": 2,
        }
        self.assertEqual(index["counts"], actual)
        for name in EXPECTED_SKILLS:
            self.assertIn("skills/" + name, ids)
        for name in EXPECTED_ROLES:
            self.assertIn("agents/" + name, ids)
        for name in EXPECTED_TEAMS:
            self.assertIn("teams/" + name, ids)
        for name in MEMORY_FILES:
            self.assertIn("memorys/" + name[:-3], ids)
        self.assertIn("rules/common", ids)
        self.assertIn("targets/default", ids)
        self.assertIn("mcp/servers", ids)

    def test_profiles_consistency(self):
        index = json.loads(_read(os.path.join(PACKS, "index.json")))
        index_ids = {e["id"] for e in index["entries"]}
        profile_dir = os.path.join(PACKS, "profiles")
        self.assertEqual(sorted(f for f in os.listdir(profile_dir) if f.endswith(".json")),
                         sorted("%s.json" % p for p in EXPECTED_PROFILES))
        profiles = {}
        for name in EXPECTED_PROFILES:
            data = json.loads(_read(os.path.join(profile_dir, name + ".json")))
            self.assertEqual(data["schema"], 1)
            self.assertEqual(data["name"], name)
            self.assertTrue(data.get("description"), name)
            packs = data["packs"]
            self.assertIsInstance(packs, list, name)
            self.assertTrue(packs, name)
            self.assertEqual(len(packs), len(set(packs)), "%s duplicate ids" % name)
            for pack_id in packs:
                self.assertIn(pack_id, index_ids, "%s unknown id %s" % (name, pack_id))
                self.assertFalse(pack_id.startswith("optional/"), name)
            profiles[name] = set(packs)
        all_rules = {e["id"] for e in index["entries"] if e["kind"] == "rules"}
        all_skills = {e["id"] for e in index["entries"] if e["kind"] == "skill"}
        all_agents = {e["id"] for e in index["entries"] if e["kind"] == "agent"}
        all_teams = {e["id"] for e in index["entries"] if e["kind"] == "team"}
        all_memory = {e["id"] for e in index["entries"] if e["kind"] == "memory"}
        self.assertTrue(profiles["minimal"] <= profiles["standard"])
        self.assertTrue(all_skills <= profiles["standard"])
        self.assertTrue(all_agents <= profiles["standard"])
        self.assertTrue(all_teams <= profiles["standard"])
        self.assertTrue(all_memory <= profiles["standard"])
        self.assertIn("rules/common", profiles["standard"])
        self.assertEqual(profiles["full"], all_rules | all_skills | all_agents | all_teams | all_memory)
        self.assertIn("rules/web", profiles["frontend"])
        self.assertIn("skills/frontend-design", profiles["frontend"])
        self.assertIn("agents/design-reviewer", profiles["frontend"])
        self.assertIn("teams/ui-design-team", profiles["frontend"])
        self.assertIn("rules/sql", profiles["backend-security"])
        self.assertIn("skills/security-hardening", profiles["backend-security"])
        self.assertIn("teams/security-audit-team", profiles["backend-security"])
        self.assertIn("rules/common", profiles["product-delivery"])
        self.assertIn("rules/web", profiles["product-delivery"])
        self.assertTrue(profiles["product-delivery"] <= profiles["full"])
        for skill in PIPELINE_SKILLS:
            self.assertIn("skills/" + skill, profiles["product-delivery"])
        for name in EXPECTED_PROFILES:
            for workflow in WORKFLOW_REQUIRES:
                self.assertIn("skills/" + workflow, profiles[name], "%s missing workflow %s" % (name, workflow))
        for name in ("standard", "full", "product-delivery", "frontend", "backend-security"):
            for skill in ("codebase-design", "prototype"):
                self.assertIn("skills/" + skill, profiles[name], "%s missing %s" % (name, skill))

    def test_solo_product_delivery_pipeline_presets(self):
        team_meta, _ = parse_frontmatter(
            _read(os.path.join(TEAMS_DIR, "feature-delivery-team.md"))
        )
        for skill in PIPELINE_SKILLS:
            self.assertIn(skill, team_meta.get("skills") or [], "feature-delivery-team")
        router = _read(os.path.join(SKILLS_DIR, "skill-router", "SKILL.md"))
        for alias in (
            "api-and-interface-design",
            "frontend-ui-engineering",
            "browser-testing-with-devtools",
        ):
            self.assertIn(alias, router)
        expected_markers = {
            "spec-driven-development": ("requirements.md", "design.md", "tasks.md"),
            "api-interface-design": ("boundary", "contract", "backward compatibility"),
            "frontend-design": ("component", "token", "browser"),
            "incremental-implementation": ("slice", "verify", "stop"),
            "browser-testing": ("console", "network", "screenshot"),
            "shipping-and-launch": ("environment", "build", "rollback"),
        }
        for skill, markers in expected_markers.items():
            body = _read(os.path.join(SKILLS_DIR, skill, "SKILL.md")).lower()
            for marker in markers:
                self.assertIn(marker, body, "%s missing %s" % (skill, marker))

    def test_anti_template_visual_design_workflow(self):
        ui_team_meta, ui_team_body = parse_frontmatter(
            _read(os.path.join(TEAMS_DIR, "ui-design-team.md"))
        )
        self.assertIn("design-reviewer", ui_team_meta.get("members") or [])
        self.assertIn("design-reviewer", ui_team_body)
        role_text = _read(os.path.join(AGENTS_DIR, "design-reviewer.md"))
        role_meta, role_body = parse_frontmatter(role_text)
        self.assertTrue(role_meta.get("read_only"))
        self.assertEqual(set(role_meta.get("tools") or []), {"read", "grep", "glob"})
        lowered_role = role_text.lower()
        for marker in ("screenshot", "score", "without reading implementation code", "stagnates"):
            self.assertIn(marker, lowered_role)
        frontend = _read(os.path.join(SKILLS_DIR, "frontend-design", "SKILL.md")).lower()
        for marker in (
            "explore (diverge)",
            "define and review",
            "deliver (subtract and polish)",
            "screenshot-only",
            "score",
            "human owns",
            "ai-generated tells",
        ):
            self.assertIn(marker, frontend, marker)
        design_quality = _read(os.path.join(RULES_DIR, "web", "design-quality.md")).lower()
        for marker in ("ai-generated tells", "explore (diverge)", "define (converge)", "deliver (polish)"):
            self.assertIn(marker, design_quality, marker)

    def test_mattpocock_engineering_disciplines_presets(self):
        marker_map = {
            "brainstorming": ("design tree", "frontier", "recommended answer", "facts"),
            "domain-modeling": ("_avoid_", "glossary-map.md", "hard to reverse", "surprising without context"),
            "spec-driven-development": ("user-story", "test seams", "testing decisions", "out of scope"),
            "writing-plans": ("tracer-bullet", "blocking edges", "frontier", "expand -> migrate batches -> contract"),
            "incremental-implementation": ("tracer-bullet", "expand-contract", "fresh context window"),
            "systematic-debugging": ("red-capable", "minimis", "falsifiable", "hypothes", "debug-a4f2"),
            "test-driven-development": ("pre-agreed seams", "tautological", "mock drift", "implementation-coupled"),
            "requesting-code-review": ("two-axis", "standards", "spec", "smell baseline", "parallel"),
            "codebase-design": ("deep module", "seam", "adapter", "deletion test", "design it twice"),
            "prototype": ("throwaway code", "logic prototype", "ui prototype", "?variant=", "primary source"),
            "writing-skills": ("context pointer", "context load", "cognitive load", "leading word", "completion criteria"),
            "lesson-review": ("navigation", "automated checks", "coding standards", "tool economy", "information access"),
            "handoff": ("date/time", "suggested skills", "redact"),
            "finishing-a-development-branch": ("merge danger", "one-way", "two-way", "blast radius"),
            "context-engineering": ("continue", "handoff", "subagent", "compact", "primary source"),
            "ecosystem-scan": ("ecosystem_scan.py", "ecosystem-sources.json", "--strict", "periodic", "repo-audit"),
        }
        for skill, markers in marker_map.items():
            body = _read(os.path.join(SKILLS_DIR, skill, "SKILL.md")).lower()
            for marker in markers:
                self.assertIn(marker, body, "%s missing %s" % (skill, marker))

    def test_ecosystem_adoption_batch_presets(self):
        marker_map = {
            "verification-before-completion": ("evidence path", "frame the claim", "verification affordance", "budget"),
            "doubt-driven-development": ("step-back trigger", "starting fresh", "workarounds", "compatibility shims"),
            "writing-skills": ("anti-anchoring", "evidence of intent", "lightly reworded"),
            "frontend-design": ("evidence of intent", "reference"),
            "session-diagnosis": ("path:line", "read-only evidence", "redact", "human prompts"),
            "documentation-and-adrs": ("learning-graph", "one **home**", "quick start", "redirects"),
            "using-skills": ("process skills come before implementation skills",),
            "shipping-and-launch": ("packed/released artifact", "env -i", "clean home/xdg"),
            "writing-plans": ("fidelity passes", "human/external bottlenecks", "known-issues"),
            "brainstorming": ("discovery questionnaire", "answer stubs", "catch-all"),
            "code-simplification": ("new team member", "scope to recently changed code"),
        }
        for skill, markers in marker_map.items():
            body = _read(os.path.join(SKILLS_DIR, skill, "SKILL.md")).lower()
            for marker in markers:
                self.assertIn(marker, body, "%s missing %s" % (skill, marker))
        communication = _read(os.path.join(RULES_DIR, "common", "communication.md")).lower()
        for marker in ("re-pitch", "wait, what?", "glossary.md"):
            self.assertIn(marker, communication, marker)

    def test_optional_namespace_and_evaluation_docs(self):
        optional_readme = _read(os.path.join(PACKS, "optional", "README.md"))
        for needle in ("not part of the default core", "License", "Security", "optional/"):
            self.assertIn(needle, optional_readme)
        template_json = os.path.join(PACKS, "optional", "_template", "pack.json")
        self.assertTrue(os.path.isfile(template_json))
        data = json.loads(_read(template_json))
        for field in ("schema", "name", "description", "source", "requires", "reviewed"):
            self.assertIn(field, data)
        evaluation = _read(os.path.join(PACKS, "EVALUATION.md"))
        for needle in ("trigger", "eval", "budget", "offline"):
            self.assertIn(needle.lower(), evaluation.lower())

    def test_memory_templates_and_provenance_docs(self):
        for filename in MEMORY_FILES:
            path = os.path.join(MEMORYS_DIR, filename)
            self.assertTrue(os.path.isfile(path), filename)
            self.assertTrue(_read(path).strip(), filename)
        self.assertTrue(os.path.isfile(os.path.join(MEMORYS_DIR, "README.md")))
        notice = _read(os.path.join(PACKS, "NOTICE.md"))
        for needle in ("Superpowers", "Anthropic", "agency-agents", "wshobson", "VoltAgent",
                       "addyosmani", "mattpocock", "compound-engineering"):
            self.assertIn(needle, notice)
        docs_en = os.path.join(ROOT, "docs", "09-preset-landscape.md")
        docs_zh = os.path.join(ROOT, "docs", "zh-CN", "09-preset-landscape.md")
        adr_en = os.path.join(ROOT, "docs", "adr", "0017-built-in-preset-library.md")
        adr_zh = os.path.join(ROOT, "docs", "zh-CN", "adr", "0017-built-in-preset-library.md")
        for path in (docs_en, docs_zh, adr_en, adr_zh):
            self.assertTrue(os.path.isfile(path), path)

    def test_self_governance_pack_declarations_exist(self):
        targets = json.loads(_read(os.path.join(ROOT, ".agents", "targets.json")))
        for pack in targets.get("packs", []):
            candidates = [
                _pack_content_path(pack),
                _pack_content_path(pack + ".md"),
                _pack_content_path(pack + "/SKILL.md"),
            ]
            self.assertTrue(any(os.path.exists(c) for c in candidates), "missing pack: %s" % pack)
        default = json.loads(_read(os.path.join(PACKS, "targets", "default.json")))
        for pack in default.get("packs", []):
            self.assertTrue(os.path.exists(_pack_content_path(pack)), "missing default pack: %s" % pack)
        self.assertFalse(os.path.exists(os.path.join(PACKS, "skills", "repo-audit")))
        self.assertFalse(os.path.exists(os.path.join(PACKS, "agents", "code-reviewer.md")))
        self.assertFalse(os.path.exists(os.path.join(PACKS, "rules", "common")))


if __name__ == "__main__":
    unittest.main()
