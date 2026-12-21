# ADR-0002: Implement CLI with Python 3.8+ Stdlib; No Rust/TUI

- Status: Accepted (2026-12)
- Related: [docs/06-dev-workflow.md](../06-dev-workflow.md)

## Context

- All 6 existing implementations are stdlib Python (explicitly Python 3.8 compatible);
- Every remote host has Python; no additional runtime needed;
- The tool is templates, JSON validation and git calls; no performance/concurrency pressure;
- Rust requires multi-platform builds, intranet artifact distribution and binary sync per upgrade;
- Owner explicitly declined a TUI; CLI only.

## Decision

- CLI uses Python 3.8+ standard library; no third-party runtime dependencies;
- No TUI/WebUI/daemon; no Rust implementation;
- If single-binary distribution becomes necessary, revisit Rust after interfaces stabilize.

## Consequences

- Runs offline from repo/artifact with no extra deps on CI/remotes;
- Must enforce Python 3.8 compatibility and stdlib-only constraints;
- Performance is sufficient for pure file processing; no async/database dependencies.
