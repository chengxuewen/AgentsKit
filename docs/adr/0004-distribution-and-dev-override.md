# ADR-0004: Immutable Artifacts + Explicit Dev Override + Forbid Dev in CI

- Status: Accepted (2026-12)
- Related: [docs/05-distribution.md](../05-distribution.md), [docs/06-dev-workflow.md](../06-dev-workflow.md)

## Context

Must satisfy simultaneously:

1. Users (projects/CI/offline hosts) can obtain reproducible tool versions;
2. Developers iterating on AgentsKit can override installed versions and test against real projects;
3. Dev overrides must never leak into CI or production hooks.

Superpowers uses personal/agent-level plugin marketplaces and user-directory installs; rulesync/ruler/pre-commit use versioned CLIs + project config. AgentsKit is a project governance CLI and needs per-project reproducibility.

## Decision

- Release artifacts: immutable `.pyz`/`.whl`/`SHA256SUMS` on Gitee Release;
- Users: pin versions per project/CI, or use a thin shim resolving cached/vendored artifacts via `.agents/kit.lock`; no source clone required;
- Dev override priority: `--kit-bin`/`AGENTS_KIT_BIN` > `AGENTS_KIT_DEV` > vendor/cache > installed package;
- CI/prod pre-commit sets `AGENTS_KIT_FORBID_DEV=1` to refuse dev/bin overrides;
- Dev mode never writes `kit.lock`; generated files omit version.

## Consequences

- Clear separation of user/developer paths and offline support;
- Requires reliable resolver and sha256 verification;
- Operational artifact transfer to intranet hosts (mirror dir / Gitee Release download / vendor) still to decide.
