# Code Review Standards

## When to Review

Mandatory after writing/modifying code, before merging, and whenever security-sensitive code, architecture, public APIs or dependency manifests change. Pre-review requirements: automated checks pass, conflicts resolved, branch current with target.

## Review Checklist

- [ ] Change matches the stated requirement; no scope creep
- [ ] Correctness, edge cases and error handling
- [ ] Functions focused (<50 lines) and files cohesive (<800 lines)
- [ ] No deep nesting, duplicated business logic or unnecessary abstractions
- [ ] Security: no secrets, input validated, authz enforced, no injection paths
- [ ] Performance: no obvious N+1 queries, unbounded work or hot-path allocations
- [ ] Tests cover behavior and regressions; coverage meets project threshold
- [ ] Docs/comments updated where behavior or contracts changed
- [ ] Generated files updated from source; no hand edits
- [ ] Commit messages follow project conventions

## Severity Levels

| Level | Meaning | Action |
|---|---|---|
| CRITICAL | Security vulnerability, data loss, broken core flow | Block merge; fix before proceeding |
| HIGH | Real bug or significant quality/performance risk | Should fix before merge |
| MEDIUM | Maintainability or clarity concern | Consider fixing or record follow-up |
| LOW | Style/minor suggestion | Optional |

## Review Workflow

1. Read the diff and relevant context; run/verify tools where read-only access allows.
2. Check requirements/spec compliance first, then security, then correctness/quality, then tests/docs.
3. Report findings with severity, file:line, evidence and concrete remediation.
4. Distinguish verified facts from speculation; do not pad with generic advice.
5. Re-review fixes; approve only when no CRITICAL/HIGH findings remain.

## Agent Usage

Use specialized reviewers for deep surfaces: `code-reviewer`, `security-reviewer`, `performance-reviewer`, language reviewers and `doc-reviewer`. Read-only reviewers must not modify files or run mutating commands.
