# -*- coding: utf-8 -*-
"""Validation tests for built-in preset packs (rules/skills/agents/teams/memorys)."""

from __future__ import annotations

import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKS = os.path.join(ROOT, "packs")
SKILLS_DIR = os.path.join(PACKS, "skills")
AGENTS_DIR = os.path.join(PACKS, "agents")
TEAMS_DIR = os.path.join(PACKS, "teams")
RULES_DIR = os.path.join(PACKS, "rules")
MEMORYS_DIR = os.path.join(PACKS, "memorys")

SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LANG_PACKS = [
    "cpp", "csharp", "dart", "golang", "java", "kotlin", "perl", "php",
    "python", "rust", "swift", "typescript", "web",
]
COMMON_RULES = [
    "agents.md", "code-review.md", "coding-style.md", "constraints.md",
    "decision-gates.md", "development-workflow.md", "edit-safety.md",
    "git-workflow.md", "hooks.md", "lesson-memory.md", "patterns.md",
    "performance.md", "security.md", "skill-guide.md", "testing.md",
]
LANG_RULE_FILES = [
    "coding-style.md", "hooks.md", "patterns.md", "security.md", "testing.md",
]
EXPECTED_SKILLS = [
    "using-skills", "brainstorming", "writing-plans", "executing-plans",
    "subagent-driven-development", "dispatching-parallel-agents",
    "test-driven-development", "systematic-debugging",
    "verification-before-completion", "requesting-code-review",
    "receiving-code-review", "using-git-worktrees",
    "finishing-a-development-branch", "writing-skills",
    "think-before-act", "skill-router", "lesson-review", "doc-audit",
    "repo-audit", "self-governance", "ecosystem-scan",
    "code-simplification", "incremental-implementation",
    "api-interface-design", "browser-testing", "frontend-design",
    "ci-cd-automation", "context-engineering", "performance-optimization",
    "security-hardening", "source-driven-development", "test-harness",
]
EXPECTED_ROLES = [
    "tech-lead", "planner", "architect", "tdd-guide", "code-reviewer",
    "security-reviewer", "build-error-resolver", "e2e-runner",
    "refactor-cleaner", "doc-updater", "doc-reviewer", "performance-reviewer",
    "api-designer", "frontend-engineer", "accessibility-reviewer", "researcher",
    "release-reviewer", "review-lead", "design-lead", "python-reviewer",
    "rust-reviewer", "typescript-reviewer", "cpp-reviewer", "go-reviewer",
]
EXPECTED_TEAMS = [
    "feature-delivery-team", "debugging-response-team", "code-review-board",
    "security-audit-team", "release-readiness-team", "docs-governance-team",
    "ui-design-team",
]
MEMORY_FILES = ["status.md", "conventions.md", "decisions.md", "pitfalls.md", "backlog.md"]
READ_ONLY_TOOLS = {"read", "grep", "glob"}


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
    meta_lines = lines[1:end]
    body = "\n".join(lines[end + 1:])
    return meta_lines, body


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
                expected += ["design-quality.md", "performance.md"]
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
        self.assertTrue(os.path.isfile(os.path.join(RULES_DIR, "README.md")))

    def test_skills_frontmatter_uniqueness_and_catalog(self):
        dirs = sorted(d for d in os.listdir(SKILLS_DIR) if os.path.isdir(os.path.join(SKILLS_DIR, d)))
        self.assertGreaterEqual(len(dirs), 30)
        names = []
        for dirname in dirs:
            path = os.path.join(SKILLS_DIR, dirname, "SKILL.md")
            self.assertTrue(os.path.isfile(path), dirname)
            meta, body = parse_frontmatter(_read(path))
            self.assertIsNotNone(meta, "%s missing frontmatter" % dirname)
            name = meta.get("name")
            self.assertEqual(name, dirname, "%s name mismatch" % dirname)
            self.assertTrue(SKILL_NAME_RE.match(str(name)), name)
            self.assertLessEqual(len(str(name)), 64, name)
            description = str(meta.get("description", "")).strip()
            self.assertTrue(description, "%s missing description" % dirname)
            self.assertLessEqual(len(description), 1024, "%s description too long" % dirname)
            self.assertTrue(body.strip(), "%s empty body" % dirname)
            names.append(name)
        self.assertEqual(len(names), len(set(names)), "duplicate skill names")
        for expected in EXPECTED_SKILLS:
            self.assertIn(expected, names)
        catalog = _read(os.path.join(SKILLS_DIR, "README.md"))
        for name in names:
            self.assertIn("`%s`" % name, catalog, name)

    def test_agents_frontmatter_references_and_read_only_boundary(self):
        skill_names = set()
        for dirname in os.listdir(SKILLS_DIR):
            path = os.path.join(SKILLS_DIR, dirname, "SKILL.md")
            if os.path.isfile(path):
                meta, _ = parse_frontmatter(_read(path))
                if meta:
                    skill_names.add(meta.get("name"))
        files = sorted(f for f in os.listdir(AGENTS_DIR) if f.endswith(".md") and f != "README.md")
        self.assertGreaterEqual(len(files), 20)
        roles = []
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
            self.assertTrue(str(meta.get("description", "")).strip(), filename)
            self.assertTrue(body.strip(), filename)
            roles.append(name)
        self.assertEqual(len(roles), len(set(roles)), "duplicate role names")
        for expected in EXPECTED_ROLES:
            self.assertIn(expected, roles)
        catalog = _read(os.path.join(AGENTS_DIR, "README.md"))
        for name in roles:
            self.assertIn("`%s`" % name, catalog, name)

    def test_teams_frontmatter_references_and_catalog(self):
        role_names = set()
        for filename in os.listdir(AGENTS_DIR):
            if filename.endswith(".md") and filename != "README.md":
                meta, _ = parse_frontmatter(_read(os.path.join(AGENTS_DIR, filename)))
                if meta:
                    role_names.add(meta.get("name"))
        skill_names = set()
        for dirname in os.listdir(SKILLS_DIR):
            path = os.path.join(SKILLS_DIR, dirname, "SKILL.md")
            if os.path.isfile(path):
                meta, _ = parse_frontmatter(_read(path))
                if meta:
                    skill_names.add(meta.get("name"))
        files = sorted(f for f in os.listdir(TEAMS_DIR) if f.endswith(".md") and f != "README.md")
        self.assertEqual(files, ["%s.md" % name for name in sorted(EXPECTED_TEAMS)])
        teams = []
        for filename in files:
            meta, body = parse_frontmatter(_read(os.path.join(TEAMS_DIR, filename)))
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
            self.assertTrue(str(meta.get("description", "")).strip(), filename)
            self.assertTrue(body.strip(), filename)
            teams.append(name)
        catalog = _read(os.path.join(TEAMS_DIR, "README.md"))
        for name in teams:
            self.assertIn("`%s`" % name, catalog, name)

    def test_memory_templates_and_provenance_docs(self):
        for filename in MEMORY_FILES:
            path = os.path.join(MEMORYS_DIR, filename)
            self.assertTrue(os.path.isfile(path), filename)
            self.assertTrue(_read(path).strip(), filename)
        self.assertTrue(os.path.isfile(os.path.join(MEMORYS_DIR, "README.md")))
        notice = _read(os.path.join(PACKS, "NOTICE.md"))
        for needle in ("Superpowers", "Anthropic", "agency-agents", "wshobson", "VoltAgent"):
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
                os.path.join(PACKS, pack),
                os.path.join(PACKS, pack + ".md"),
                os.path.join(PACKS, pack, "SKILL.md"),
            ]
            self.assertTrue(any(os.path.exists(c) for c in candidates), "missing pack: %s" % pack)
        default = json.loads(_read(os.path.join(PACKS, "targets", "default.json")))
        for pack in default.get("packs", []):
            self.assertTrue(os.path.exists(os.path.join(PACKS, pack)), "missing default pack: %s" % pack)


if __name__ == "__main__":
    unittest.main()
