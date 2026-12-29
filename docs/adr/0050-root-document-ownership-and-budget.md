# ADR-0050: Root Document Ownership and Budget Controls

- Status: Accepted (2026-12-29; implementation in progress for the PolyOrch upstream-feedback pilot)
- Related: [ADR-0021](0021-post-review-hardening.md), [ADR-0027](0027-minimal-memory-backend-integration.md), [ADR-0046](0046-mcp-guidance-and-usage-audit.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

AgentsKit renders `agents-skills`/`agents-memory`/`agents-mcp` marker regions into existing root documents and creates a minimal `AGENTS.md` when memory or eligible MCP is active. The full skills table and full memory excerpts can grow arbitrarily large; a PolyOrch consumer run produced a 27,338-byte `AGENTS.md`, over that project's 16,384-byte resident-context budget. Projects with their own compact hub generators also need to keep some markers under project ownership without AgentsKit rewriting or drift-checking them. Existing projects must keep byte-identical generated output unless they opt in.

## Decision

1. Add optional top-level `root_docs` configuration in `.agents/targets.json` (all fields optional; absent field preserves current behavior):
   - `markers`: object mapping logical roles `skills`/`memory`/`mcp` to marker names; defaults are `agents-skills`/`agents-memory`/`agents-mcp`; names must match `[A-Za-z0-9][A-Za-z0-9_.-]*`, be unique across roles, and are validated fail-closed.
   - `managed`: ordered unique subset of `["skills","memory","mcp"]`, default all three; markers whose role is not managed are neither rendered, appended, replaced, paired-checked, nor drift-checked by AgentsKit. `managed: []` disables root-document management for the project.
   - `skills_summary`: `"full"` (default) or `"compact"`; compact truncates skill descriptions to 80 characters plus `...` in the generated skills table while keeping links and workflow/specialist grouping.
   - `max_bytes`: optional positive integer byte budget for each generated/kit-managed root document; `check` reports `ROOT_DOC_BUDGET_EXCEEDED` when an existing managed root document exceeds it.
2. Extend `memory.digest` with `"compact"` (in addition to `off`/`tiny`/`full`): render a heading plus links to canonical memory files only, with no memory excerpts. Omitted `memory` keeps legacy `full`; active backends keep default `tiny`.
3. Marker lifecycle, custom-marker pairing checks, minimal-document rendering, drift checks, and workspace sync/check consume the same `root_docs` specification. Malformed or duplicate managed markers still fail closed; unmanaged project markers are ignored by AgentsKit.
4. No new CLI command tree, memory engine, daemon, or network behavior is added.

## Consequences

- Projects that omit `root_docs` and use existing digest values keep identical generated root documents and checks.
- Projects can opt into project-owned markers, project marker names, compact skill summaries/pointer memory digests, and byte budgets; `check` reports the new budget diagnostic only when configured.
- Existing PolyOrch marker workarounds can remain until a later pilot close-out proves the upstream option covers them; no automatic migration is implied.
- Status `config.root_docs` exposes the parsed effective configuration.
