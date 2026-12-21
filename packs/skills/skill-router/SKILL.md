---
name: skill-router
description: "Use when user intent is ambiguous, multiple skills might apply or the user asks which workflow to use. Analyzes intent and context, then recommends a minimal skill combination with rationale."
---

# Skill Router

## Workflow

1. **Classify intent**: implementation, fix/debug, refactor/cleanup, design/architecture, test/coverage, docs/audit, security, performance, UI/frontend, CI/release, exploration/research or governance.
2. **Check context**: current phase, affected stack/files, whether a task is already in progress, recent skills used and constraints (read-only, offline, approval gates).
3. **Match skills** (see `common/skill-guide.md` in `.agents/rules/` for the full table):
   - Feature/spec -> `brainstorming` -> `spec-driven-development` -> `writing-plans` -> `incremental-implementation` + `test-driven-development`
   - Bug -> `systematic-debugging` (+ `test-driven-development` for the regression test)
   - Review -> `requesting-code-review` / `receiving-code-review`
   - Risk/unknown/high-stakes -> `think-before-act` + `doubt-driven-development`
   - Ambiguous domain terms -> `domain-modeling`; docs/ADRs -> `documentation-and-adrs`
   - Production visibility/launch -> `observability-and-instrumentation`, `shipping-and-launch`
   - Migration/deprecation -> `deprecation-and-migration`; MCP server -> `mcp-server-builder`
   - Session handoff/failure review -> `handoff`, `session-diagnosis`; research -> `research`
   - Contract/API -> `api-interface-design` + `source-driven-development`
   - Security -> `security-hardening`; Performance -> `performance-optimization`
   - UI -> `frontend-design` + `browser-testing`
   - Docs -> `doc-audit` / `repo-audit`; Agent system -> `ecosystem-scan` / `self-governance`
   - Multi-option design/governance rulings -> `adjudication-walkthrough`
   - Memory curation/cold-hot memory queries -> `memory-curation`
4. **Output a short recommendation**: skill name(s), why each applies, expected order and any skill explicitly not needed. Ask the user to choose when directions are genuinely ambiguous.

## Rules

- Recommend the smallest useful set (usually 1-3 skills); do not dump the whole catalog.
- Do not force a skill when the user declines; do not repeat the same suggestion in one session.
- If no skill matches, say so and proceed with project rules and constraints.
