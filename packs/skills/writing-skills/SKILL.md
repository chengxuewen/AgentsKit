---
name: writing-skills
description: "Use when creating, editing or reviewing an agent skill. Guides concise skill structure, trigger-rich descriptions, progressive disclosure, validation and testing with realistic scenarios before deployment."
---

# Writing Skills

A skill is a reusable workflow/reference that helps an agent do a specific task consistently. Skills are not session narratives.

## Structure

```text
skill-name/
  SKILL.md          # required: YAML frontmatter + concise instructions
  references/       # optional: detailed docs loaded on demand
  scripts/          # optional: deterministic helpers
  assets/           # optional: templates/data
```

Frontmatter requires:
- `name`: lowercase letters, digits, hyphens; max 64 chars; match directory name.
- `description`: non-empty, max 1024 chars; third person; state **what** the skill does and **when** to use it, including trigger words. This is the only text agents see before deciding to load the skill.

## Authoring Rules

- Keep `SKILL.md` focused and under ~500 lines; move deep detail to one-level references and link them with relative paths.
- Add only what the agent does not already know: project conventions, non-obvious edge cases, exact commands, output formats.
- Use imperative, testable steps and checklists; include concrete examples and failure/stop conditions.
- Avoid duplicating rules that belong in `.agents/rules/`; link conceptually and keep the skill about *how*.
- Never include secrets, machine-specific absolute paths or unreviewed external scripts.
- Keep default language English; provide translations as explicit locale files if needed.

## Test Before Shipping

1. Define 2-3 realistic prompts that should trigger the skill (and some that should not).
2. Run a baseline without the skill to see where agents fail or improvise.
3. Add the minimum instructions that fix those failures; re-test.
4. Check description triggers, links, frontmatter and that referenced files exist.
5. Iterate on real usage; remove instructions that add noise or cause false triggers.

## Review Checklist

- [ ] Name/description valid and specific
- [ ] Body concise, imperative and self-contained
- [ ] References/scripts exist and are safe
- [ ] No project-specific secrets or hardcoded local paths
- [ ] Skill registered/listed where the project expects (AGENTS index/registry)
