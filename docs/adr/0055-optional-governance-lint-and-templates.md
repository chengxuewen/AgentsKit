# ADR-0055: Optional Governance Lint and Reusable Templates

- Status: Accepted (2026-12-29; implementation in progress for the PolyOrch upstream-feedback pilot)
- Related: [ADR-0019](0019-packs-install-and-multihost-adapters.md), [ADR-0021](0021-post-review-hardening.md), [ADR-0054](0054-optional-rule-reference-and-mcp-lock.md)

## Context

Projects often need light structural checks on role/team sources and confirmation that generated host files are tracked and not ignored. Heavier project-specific gate protocols, negative-proof discipline, evidence checks, quotas, and role acceptance conventions should be reusable templates rather than a project gate runner embedded in AgentsKit `check`. Default behavior must stay unchanged, and git-dependent checks must fail explicitly outside a readable local git worktree.

## Decision

1. Add optional top-level `governance_lint` configuration in `.agents/targets.json`:
   - `profile`: `off` (default) or `strict`.
   - `require_acceptance`: optional boolean (default `false`) requiring a non-empty `My acceptance:` line in each role body.
   - `generated_tracked`: optional boolean (default `false`) enabling generated-file tracking checks.
   - `generated_paths`: safe relative paths checked for existence/tracking/ignore; default `["AGENTS.md", ".mcp.json", ".opencode/opencode.json"]`.
2. Add a lightweight optional `governance` gate (registered in check and workspace member checks) that when strict:
   - reports `ROLE_FIELD_MISSING` (required name/description/mode), `ROLE_NAME_MISMATCH`, and optional `ROLE_ACCEPTANCE_MISSING`;
   - reports `TEAM_FIELD_MISSING` (required name/description/lead/members) and `TEAM_ROLE_MISSING` for references to unknown roles;
   - when `generated_tracked` is true, uses only local read-only git queries (`rev-parse`, `ls-files`, `check-ignore`) to report `GENERATED_TRACKED_MISSING`, `GENERATED_TRACKED_UNTRACKED`, `GENERATED_TRACKED_IGNORED`, and `GENERATED_TRACKED_UNAVAILABLE` (never silent pass when git or a worktree is unavailable).
3. Ship `templates/governance-patterns.md` with copyable patterns for tri-state (`ok`/`skip`/`fail`) gate protocols, executable constraints with observed negative proof, evidence/claim lint, role acceptance, quotas, and generated-file tracking. AgentsKit does not execute a project gate runner inside `check`.
4. Status `config.governance_lint` exposes the parsed policy; no new command tree, network, or runtime dependency is added.

## Consequences

- Existing projects are unaffected; configured projects gain small structural checks and explicit handling of non-git generated-tracked checks.
- `check --staged` uses the real checkout's git repository for generated-tracked queries while checking the staged snapshot files.
- Project-specific gate frameworks remain project-owned and can be copied from the template without bloating AgentsKit core.
