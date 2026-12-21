# ADR-0017: Built-in Preset Library (Rules, Skills, Experts and Teams)

- Status: Accepted (2026-12-21, implemented in v0.1.0 preset expansion)
- Related: [packs/README.md](../../packs/README.md), [packs/NOTICE.md](../../packs/NOTICE.md), [docs/09-preset-landscape.md](../09-preset-landscape.md), [PROTOCOL.md](../../PROTOCOL.md), [ADR-0003](0003-keep-dot-agents-source-of-truth.md), [ADR-0016](0016-self-governance-non-mcp-transition.md)

## Context

The initial `packs/` tree only shipped three seed common rules, one skill (`repo-audit`), no role cards and two memory templates. A survey of other local workspaces found a shared, mature `.agents/` layout: 13 language/domain rule packs layered over 10-16 common rules, 20-60 reusable engineering/governance skills (plus optional tool-specific packs such as Xmake/Qt/NocoBase), role references in workflow rules and several expert-team orchestrations in WorkBuddy/CodeBuddy. Community projects (Superpowers v7.1.0 with 15 process skills, Anthropic Agent Skills, agency-agents, wshobson/agents, VoltAgent subagents) converge on a small set of high-value practices: trigger-rich skill descriptions, progressive disclosure, explicit process disciplines (brainstorming/planning/TDD/debugging/verification/review), specialist roles with bounded permissions, lead/member team orchestration and attribution/license awareness.

At the same time, bundling every found asset would overwhelm context budgets, import project-specific or unvetted content and blur the boundary between generic presets and repository-local governance. AgentsKit needs a curated, validated built-in preset library that is useful out of the box, remains offline/stdlib-only and keeps `.agents/` as the single source of truth.

## Decision

1. **Layered built-in presets under `packs/`** remain the canonical authoring source:
   - `packs/rules/common/` (15 language-agnostic rules) plus language/domain packs (`cpp`, `csharp`, `dart`, `golang`, `java`, `kotlin`, `perl`, `php`, `python`, `rust`, `swift`, `typescript`, `web`) with `paths:` metadata and extension of `common/`.
   - `packs/skills/<name>/SKILL.md`: 32 curated workflow, quality, engineering, operations, design and governance skills. Each has valid `name`/`description` frontmatter, a concise body (<~500 lines) and no project-specific secrets/paths.
   - `packs/agents/<role>.md`: 24 expert role cards with `mode`, `read_only`, `tools`, `skills`, `model` frontmatter; `read_only: true` roles deny edit/write/shell tools.
   - `packs/teams/<team>.md`: 7 declarative expert-team definitions with `lead`, `members`, shared `skills` and workflow/exit criteria. Teams compose existing roles; they are metadata/instructions, not a daemon, gateway or host-specific team API.
   - `packs/memorys/`: templates for `status`, `conventions`, `decisions`, `pitfalls`, `backlog` (Markdown only; no storage engine).
   - `packs/targets/default.json` and `packs/mcp/servers.json` remain the default host declarations and MCP pin catalog.
2. **Curate, do not dump**: include generic reusable presets with broad value; keep vendor/tool-specific skill families (for example Xmake, Qt, NocoBase, industrial reference packs) and external-CLI-dependent skills out of the default built-ins (they remain candidates for optional/future packs). Preserve the English-default policy.
3. **Provenance and attribution**: record sources and community inspiration in `packs/NOTICE.md`; adapt concepts/processes rather than copying unreviewed third-party prompts/scripts, and respect upstream licenses.
4. **Protocol extension (optional `.agents/teams/`)**: `.agents/` may contain `teams/<team>.md` with the same frontmatter contract as team packs; hosts may render teams as orchestration metadata once adapters support it. Non-MCP materialization/rendering/drift remains tracked by ADR-0016 and is not claimed as implemented by this ADR.
5. **Validation**: add stdlib tests (`tests/test_presets.py`) that validate skill frontmatter/uniqueness, rule pack completeness, role/team frontmatter and references, read-only tool restrictions, memory templates and catalog documentation. Adding/changing presets requires tests and a CHANGELOG entry.

## Consequences

- New projects and migrations have a substantial, coherent starting preset covering common languages, workflow discipline, specialist review and team orchestration without pulling in vendor-specific noise.
- Existing behavior of `init`/`sync` is unchanged: v0.1.0 still writes only the MCP-complete skeleton; non-MCP pack materialization remains roadmap work and is documented honestly.
- `packs/` grows in file count but remains lightweight Markdown/JSON with no runtime dependencies or scripts; token cost per project stays controlled because hosts load skills/rules on demand and projects select relevant packs.
- Future pack maintenance must keep skill/role/team references consistent and update `packs/README.md`, `packs/NOTICE.md`, tests and CHANGELOG together.
