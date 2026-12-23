# ADR-0044: Maintenance-Mode Scope Governance for Complex Features

- Status: Accepted (2026-12-23, Phase 2 scope governance; confirms ADR-0001 narrow-scope positioning)
- Related: [ADR-0001](0001-narrow-scope-agents-kit.md), [ADR-0003](0003-keep-dot-agents-source-of-truth.md), [ADR-0020](0020-multi-workspace-manifest.md), [ADR-0026](0026-memory-architecture.md), [ADR-0035](0035-external-ecosystem-scan-workflow.md), [ADR-0043](0043-durable-transaction-journal.md), [ROADMAP.md](../../ROADMAP.md), [packs/EVALUATION.md](../../packs/EVALUATION.md)

## Context

AgentsKit deliberately stays a Python 3.8+ standard-library, repo-local governance CLI (ADR-0001/ADR-0002/ADR-0003). By v0.1.0 it also carries three complex, high-leverage subsystems beyond basic rendering/checking: multi-workspace aggregation and lock/upgrade orchestration (`workspace`), durable transaction journal/recovery, and the external ecosystem scanner. Each is useful and tested, but each also creates a natural surface for scope creep into daemons, lock/lease services, background schedulers, plugin runtimes or control-plane features that ADR-0001 explicitly rejected. Without an explicit maintenance boundary, future feature requests can keep expanding these subsystems faster than they can be kept honest, secure and maintainable.

## Decision

1. **Maintenance mode for complex subsystems.** `workspace`, the durable transaction journal/`recover`, `upgrade` transaction orchestration, and `ecosystem-scan` enter maintenance mode: bug fixes, security hardening, correctness/data-loss fixes, documentation truth and test coverage improvements are welcome; new user-facing capabilities or new state machines in these areas require a new accepted ADR with explicit owner approval before implementation.
2. **No control-plane drift.** Do not add a daemon, background worker, concurrent-writer lease/lock service, database, plugin host, generic MCP gateway, LSP bridge, memory storage engine or second config tree under the banner of these features. Concurrency remains an explicit non-goal unless a later owner-approved ADR changes the single-writer assumption; remote/shared packs, per-pack versioning/provenance/signing and host bridge/exporter work remain owner decisions (not implicit backlog commitments).
3. **Host expansion boundary.** Do not chase universal native host coverage (for example 40+ host adapters). Keep the tested adapters (OpenCode/project MCP/CodeBuddy/Qoder); other hosts use the documented rulesync/Ruler/import bridge guidance in [docs/14-recipes-and-troubleshooting.md](../14-recipes-and-troubleshooting.md) or a separately owner-approved adapter ADR.
4. **Preset curation cadence.** Review the built-in preset library before each minor release (or at least quarterly) using [packs/EVALUATION.md](../../packs/EVALUATION.md) and the latest `ecosystem-scan` report: remove/merge duplicate, low-value or outdated entries; keep the default profile curated and put optional/domain material under `packs/optional/`; record notable removals in CHANGELOG/memory. Growth is not a success metric by itself.
5. **Release and supply-chain boundaries.** Release artifacts remain reproducible stdlib builds with `SHA256SUMS`, tag/version verification, full verification and CHANGELOG-derived release notes. Detached signatures/attestations/provenance systems are evaluated as owner decisions: they must not add third-party runtime dependencies to the core CLI, and if adopted they belong in release automation documentation/artifacts rather than required user runtime.
6. **Change control.** Any exception to this ADR must be recorded as a new ADR (or explicit amendment) with owner approval, including scope, maintenance cost, security/trust boundary impact and test plan. Routine fixes and docs do not need a new ADR.

## Consequences

- The project keeps a clear, reviewable boundary: existing complex features stay reliable while new capability requests are forced through explicit owner decisions.
- Reviewers can reject scope expansion (daemons, leases, universal adapters, remote pack registries, signing infrastructure) unless it is an owner-approved ADR rather than an accidental roadmap drift.
- Backlog items remain honest: deferred ideas are documented as evaluations, not silently implied commitments.
