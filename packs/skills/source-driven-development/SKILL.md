---
name: source-driven-development
description: "Use when adding or upgrading dependencies, integrating external APIs/frameworks, writing Docker/CI configs or writing framework-specific code from memory. Verifies versions and behavior against official documentation and records sources."
---

# Source-Driven Development

Every external dependency/API decision is grounded in current official documentation, not stale training memory.

## When to Use

New/upgraded dependencies, unfamiliar SDK/framework APIs, build/CI/Docker configuration, protocol/spec integration, or any time you are about to write version-specific code from memory.

Skip for pure language/stdlib logic, typo/rename changes or project-internal APIs with stable tests.

## Process

1. **Detect versions**: read manifests/lockfiles (`Cargo.toml`, `package.json`, `pyproject.toml`, `go.mod`, Dockerfile, CI config) and state the exact versions in use.
2. **Fetch authoritative docs**: official docs, changelog, migration guide, release notes, spec/RFC and tool `--help`. Prefer primary sources over blog posts.
3. **Implement according to docs**: match the documented API/feature flags/build steps; note MSRV/minimum runtime and platform constraints.
4. **Cite evidence**: include source URL/version/date in task notes or decisions memory when the choice is non-obvious.
5. **Verify**: compile/test minimally; check deprecations and wire-format/semantic behavior where relevant.

## Guardrails

- If docs and local behavior conflict, record the exact version and evidence instead of assuming.
- Do not add unverified dependencies/scripts; check license and maintenance.
- For API/protocol changes combine with `api-interface-design`; for upgrades combine with `security-hardening` and `test-harness`.
