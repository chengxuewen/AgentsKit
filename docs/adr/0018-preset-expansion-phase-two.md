# ADR-0018: Preset Expansion Phase Two (Metadata, Optional Namespace and Quality Gates)

- Status: Accepted (2026-12-21, user-adjudicated item by item; implemented; profile selection extended by ADR-0032)
- Related: [packs/README.md](../../packs/README.md), [packs/EVALUATION.md](../../packs/EVALUATION.md), [packs/optional/README.md](../../packs/optional/README.md), [docs/09-preset-landscape.md](../09-preset-landscape.md), [PROTOCOL.md](../../PROTOCOL.md), [ADR-0017](0017-built-in-preset-library.md), [ADR-0016](0016-self-governance-non-mcp-transition.md)

## Context

After ADR-0017 established the curated core preset library (82 rule files, 32 skills, 24 roles, 7 teams), a second research pass against community projects (Superpowers, Anthropic skills, addyosmani/agent-skills, mattpocock/skills, Compound Engineering, wshobson/agents, agency-agents, Trail of Bits, Claude Agent Teams/subagent guidance) and local workspaces identified content and infrastructure gaps: missing spec/domain/doubt/a11y/observability/ADR/migration/release/MCP/handoff/diagnosis/research skills; missing communication/tool-routing/platform/container/observability/accessibility/database rules and C/Shell/SQL/Web-a11y packs; role cards lacked structured output/stop/obstacle contracts; teams lacked stop/round/handoff/deliverable metadata and some common team patterns; and presets lacked machine-readable catalog/profiles, optional-pack policy and metadata/quality gates. All eight decisions below were adjudicated one by one by the owner.

## Decision

1. **Core vs optional boundary**: keep the default core curated and general-purpose; introduce `packs/optional/` policy/namespace for UI/security-deep/Office/OpenSpec/tool/domain packs; optional content is excluded from default index/profiles/materialization until reviewed and explicitly selected or promoted.
2. **Skills**: add 12 core skills — `spec-driven-development`, `domain-modeling`, `doubt-driven-development`, `accessibility-engineering`, `observability-and-instrumentation`, `documentation-and-adrs`, `deprecation-and-migration`, `shipping-and-launch`, `mcp-server-builder`, `handoff`, `session-diagnosis`, `research` (44 core skills total). Do not duplicate `skill-creator`/`find-skills`; extend `writing-skills`/`skill-router` guidance instead.
3. **Rules**: add 7 common rules (`communication`, `tool-routing`, `platform-compatibility`, `containers`, `observability`, `accessibility`, `database-migrations`), `web/accessibility.md`, and C, Shell and SQL language/domain packs (22 common rules, 16 language/domain packs, 105 rule files).
4. **Roles**: enrich all role cards with `Output format`, `Stop conditions and obstacles` and `When not to use`; add `test-engineer` and `sre-reviewer` (26 roles total). Read-only roles continue to deny edit/write/shell.
5. **Teams**: add `when_not_to_use`, `max_rounds`, `stop_conditions`, `handoff` and `deliverables` metadata to all teams and add `architecture-review-team`, `migration-team`, `incident-postmortem-team` (10 teams total). Document skill vs subagent vs team selection and lead-mediated handoff.
6. **Metadata and selection**: add `packs/index.json` (machine-readable entries/counts/summaries) and `packs/profiles/{minimal,standard,frontend,backend-security,full}.json`; CLI pack commands and non-MCP materialization remain future work under ADR-0016/0012.
7. **Quality gates**: extend `tests/test_presets.py` with description character budgets, duplicate/similarity guards, role output/stop contract checks, team metadata checks, index/profile consistency, optional namespace isolation and no-script/secret-file checks in default presets; document offline trigger/behaviour evaluation in `packs/EVALUATION.md` without adding network/LLM calls to CI.
8. **Optional scaffold**: add `packs/optional/README.md`, `_template/README.md` and `_template/pack.json` with provenance/license/security/quality policy; no third-party optional content is bundled in this phase.

## Consequences

- The default core is broader and more actionable (105 rules, 44 skills, 26 roles, 10 teams) while keeping metadata compact (description budgets enforced by tests) and generic.
- Roles and teams now return structured outputs, know when to stop and document when not to use them; teams expose bounded rounds/handoff/deliverables in declarative frontmatter/protocol.
- `index.json`/profiles make future preset selection/materialization and CLI commands straightforward; tests prevent catalog/profile drift and silent context bloat.
- Optional/third-party expansion has a clear, audited path without contaminating default presets or violating upstream licenses; promotion requires explicit review and ADR/decision.
- `init`/`sync` behavior is unchanged; non-MCP materialization/rendering/drift remains tracked by ADR-0016 and packaging by ADR-0012.
