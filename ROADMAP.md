# Roadmap

This file is a lightweight entry point to the project roadmap. The maintained sources are:

- Feature scope and status: [docs/03-features.md](docs/03-features.md)
- Open work and backlog: [.agents/memorys/backlog.md](.agents/memorys/backlog.md)
- Architectural decisions: [docs/adr/README.md](docs/adr/README.md)
- Release process: [docs/06-dev-workflow.md](docs/06-dev-workflow.md#release-process)

## Near-term priorities

1. Ship and operate the v0.1.0 release baseline (reproducible `.pyz`/wheel artifacts, `SHA256SUMS`, CHANGELOG-derived release notes, CI on the canonical/mirrored host; signing/provenance and remote/pack publication are owner decisions).
2. Keep Phase 1 boundary/contract hardening healthy: `desired.py`, package facades, golden JSON/exit-code fixtures, single/workspace parity, and faster local verification (full `verify` remains the final gate).
3. Keep `.agents/` governance and preset content single-sourced, current, and curated; run the periodic preset curation review in [packs/EVALUATION.md](packs/EVALUATION.md) and avoid expanding into a daemon/control-plane product.
4. Treat workspace/journal/ecosystem-scan/upgrade orchestration as maintenance mode under [ADR-0044](docs/adr/0044-maintenance-mode-scope-governance.md); evaluate explicit follow-ups only with an ADR/owner decision: ADR-0010/0011 launcher snapshot/platform semantics, host bridge/import workflows, remote shared packs, per-pack versions/provenance/signing, and release automation beyond the GitHub mirror workflow.

Items that are explicitly out of scope remain listed in [docs/03-features.md](docs/03-features.md) and [CONSTRAINTS.md](CONSTRAINTS.md).
