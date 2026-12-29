---
name: skill-router
description: "Use when user intent is ambiguous, multiple skills might apply or the user asks which workflow to use. Analyzes intent and context, then recommends a minimal skill combination with rationale."
---

# Skill Router

## Entry Workflows (prefer these first)

AgentsKit exposes a small front door of scenario workflows; each is a thin orchestration entry that loads its required specialist skills phase by phase:

| Intent | Entry workflow | Required specialist flow |
|---|---|---|
| Feature/product delivery | `deliver-feature` | `brainstorming` -> `spec-driven-development` -> `writing-plans` -> `incremental-implementation` + `test-driven-development` -> `verification-before-completion` -> `shipping-and-launch` |
| Review a change/branch | `review-change` | `requesting-code-review` -> `receiving-code-review` -> `code-simplification` -> `verification-before-completion` |
| Bug/test failure/regression | `debug-fix` | `systematic-debugging` -> `test-driven-development` -> `verification-before-completion` |
| Refactor/cleanup/architecture shape | `refactor-architecture` | `codebase-design` -> `code-simplification` -> `incremental-implementation` -> `verification-before-completion` |
| UI/frontend delivery | `ui-delivery` | `frontend-design` -> `accessibility-engineering` -> `browser-testing` -> `verification-before-completion` -> `shipping-and-launch` |
| Security/release readiness | `security-release` | `security-hardening` -> `verification-before-completion` -> `shipping-and-launch` |
| Research/design decision | `research-decide` | `research` -> `brainstorming` -> `domain-modeling` -> `documentation-and-adrs` |
| Docs/repo/agent governance | `docs-governance` | `documentation-and-adrs` -> `doc-audit` / `repo-audit` -> `self-governance` |

Direct specialist calls remain valid; use them when the user names one or the task is single-purpose. When no entry workflow fits, recommend the minimal specialist combination below.

## Workflow

1. **Classify intent**: implementation, fix/debug, refactor/cleanup, design/architecture, test/coverage, docs/audit, security, performance, UI/frontend, CI/release, exploration/research or governance.
2. **Check context**: current phase, affected stack/files, whether a task is already in progress, recent skills used and constraints (read-only, offline, approval gates).
3. **Match skill(s)** (prefer the entry table above; see `common/skill-guide.md` in `.agents/rules/` for the full table):
   - Full project / solo product delivery -> `brainstorming` (grilling) -> `spec-driven-development` -> `api-interface-design` -> `codebase-design` -> `prototype` (when a runnable answer helps) -> `frontend-design` (when UI is involved) -> `incremental-implementation` (+ `test-driven-development`) -> `browser-testing` (when UI is involved) -> `requesting-code-review` -> `shipping-and-launch`; use `writing-plans`/`verification-before-completion`/`lesson-review` as supporting checks.
   - Feature/spec -> `brainstorming` -> `spec-driven-development` -> `writing-plans` -> `incremental-implementation` + `test-driven-development`
   - Bug/perf regression -> `systematic-debugging` (tight red-capable loop gate) + `test-driven-development` for regression test
   - Review -> `requesting-code-review` (two-axis Standards + Spec reviews) / `receiving-code-review`; PR body -> `finishing-a-development-branch`
   - Risk/unknown/high-stakes -> `think-before-act` + `doubt-driven-development`
   - Ambiguous domain terms/glossary/ADRs -> `domain-modeling` + `documentation-and-adrs`; module shape/seams -> `codebase-design`
   - Production visibility/launch -> `observability-and-instrumentation`, `shipping-and-launch`
   - Migration/deprecation -> `deprecation-and-migration`; MCP server -> `mcp-server-builder`; codebase deepening survey -> `codebase-design` + `code-simplification`
   - Session handoff/phase boundary -> `handoff` + `context-engineering`; retro/environment lessons -> `lesson-review`; failed session -> `session-diagnosis`; research -> `research`
   - Contract/API -> `api-interface-design` + `source-driven-development`
   - Security -> `security-hardening`; Performance -> `performance-optimization`
   - UI -> `frontend-design` + `browser-testing`; throwaway variants/logic demo -> `prototype`
   - Docs -> `doc-audit` / `repo-audit`; Agent system -> `ecosystem-scan` / `self-governance`
   - Multi-option design/governance rulings -> `adjudication-walkthrough` (+ `decision-lenses` for community/long-term/recommendation lenses); bounded multi-role artifact review -> `expert-panel-review`
   - Memory curation/cold-hot memory queries -> `memory-curation`
   - Agent documents/skills/steering files -> `writing-skills`; agent-environment retro -> `lesson-review`
4. **Output a short recommendation**: skill name(s), why each applies, expected order and any skill explicitly not needed. Ask the user to choose when directions are genuinely ambiguous.

## Aliases (other skill catalogs -> canonical AgentsKit skills)

Workflow entry aliases: `feature`/`deliver` -> `deliver-feature`; `code-review`/`review` -> `review-change`; `bug`/`fix` -> `debug-fix`; `refactor`/`architecture` -> `refactor-architecture`; `ui`/`frontend` -> `ui-delivery`; `release`/`security` -> `security-release`; `research`/`decide` -> `research-decide`; `docs`/`governance` -> `docs-governance`.

Specialist/community aliases: `grill-me`/`grill-with-docs`/`grilling` -> `brainstorming` (+ `domain-modeling` for docs); `to-spec` -> `spec-driven-development`; `to-tickets` -> `writing-plans`; `implement`/`implement-spec` -> `executing-plans` or `subagent-driven-development`; `tdd` -> `test-driven-development`; `diagnosing-bugs` -> `systematic-debugging`; `improve-codebase-architecture` -> `codebase-design` + `code-simplification`; `pr` -> `finishing-a-development-branch`; `retro` -> `lesson-review`; `writing-for-agents` -> `writing-skills` + `context-engineering`; `expert-panel`/`panel-review` -> `expert-panel-review`; `community practice`/`long-term account`/`most reasonable option` -> `decision-lenses`.

Common project aliases: `api-and-interface-design` -> `api-interface-design`; `frontend-ui-engineering` -> `frontend-design`; `browser-testing-with-devtools` -> `browser-testing`.

## Rules

- Prefer one matching workflow entry first; name its phases and required specialists only as needed. Recommend a small specialist set when no entry fits; for a full project, keep the phase sequence visible.
- Workflow entries are two-layer orchestrations only: never nest workflow entries inside another workflow; specialist skills are the detailed procedures.
- Use canonical skill names in recommendations; consult the alias list above when mapping external names.
- Do not force a skill when the user declines; do not repeat the same suggestion in one session.
- If no skill matches, say so and proceed with project rules and constraints.
