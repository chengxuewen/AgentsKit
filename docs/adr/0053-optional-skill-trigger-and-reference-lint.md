# ADR-0053: Optional Skill Trigger Matrix and Reference/Format Lint

- Status: Accepted (2026-12-29; implementation in progress for the PolyOrch upstream-feedback pilot)
- Related: [ADR-0017](0017-built-in-preset-library.md), [ADR-0037](0037-layered-workflow-entry-skills.md), [ADR-0050](0050-root-document-ownership-and-budget.md)

## Context

Skill activation depends on accurate names/descriptions and valid references. Projects can maintain a trigger ownership matrix, strict frontmatter formatting, `@file`/`/skill` references, and local relative links, while other projects keep the existing lighter SkillsGate behavior. Hosts use strict YAML parsers, so invalid escapes can make a skill silently unavailable even when a lenient parser accepts it. New checks must be optional and must not break existing projects or add a skill-evaluation service.

## Decision

1. Add optional top-level `skill_lint` configuration in `.agents/targets.json`:
   - `profile`: `off` (default) or `strict` (enable new checks).
   - `triggers_file`: optional safe relative path under `.agents/skills/` (for example `TRIGGERS.md`) enabling the trigger ownership matrix; `null`/empty disables matrix checks.
   - `triggers_severity`: `warning` (default) or `error` for trigger ownership findings.
   - `allow_commands`: list of external `/skill` command names accepted without a local skill directory.
   - `allow_paths`: list of relative path tokens accepted despite not existing under the skill directory.
2. When `profile = "strict"`, SkillsGate additionally reports:
   - `SKILL_FRONTMATTER_INVALID` for invalid quoted escapes/unterminated quoted frontmatter values (lenient parsing must not hide host-strict failures);
   - `SKILL_REFERENCE_MISSING` for dangling `@file` references;
   - `SKILL_COMMAND_REF_MISSING` for backticked `/skill` commands not present locally or in `allow_commands`;
   - `SKILL_LINK_BROKEN` / `SKILL_PATH_MISSING` for missing skill-local relative Markdown links/backticked paths (placeholder tokens, fenced code, external links, and allowlisted paths are skipped);
   - trigger matrix findings: `SKILL_TRIGGER_OWNER_UNKNOWN`, `SKILL_TRIGGER_DUPLICATE_OWNER`, `SKILL_TRIGGER_UNROUTED` at `triggers_severity`, and `SKILL_TRIGGERS_FILE_MISSING` when the configured matrix file is absent.
3. Trigger matrix rows follow a Markdown table whose third column names the owning skill in backticks; slash command references in the matrix use the same allowlist. Existing skill gate checks and default `off` behavior are unchanged.
4. Status `config.skill_lint` exposes the parsed policy; no new command tree, network, or runtime dependency is added.

## Consequences

- Projects can opt into stricter skill hygiene without affecting existing repositories or the default skill gate.
- Unrouted skills are configurable as warnings (default) or errors so large specialist libraries can adopt the matrix gradually.
- Strict checks intentionally report some example-looking text unless it is fenced or allowlisted; projects choose the profile.
