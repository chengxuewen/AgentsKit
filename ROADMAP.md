# Roadmap

This file is a lightweight entry point to the project roadmap. The maintained sources are:

- Feature scope and status: [docs/03-features.md](docs/03-features.md)
- Open work and backlog: [.agents/memorys/backlog.md](.agents/memorys/backlog.md)
- Architectural decisions: [docs/adr/README.md](docs/adr/README.md)
- Release process: [docs/06-dev-workflow.md](docs/06-dev-workflow.md#release-process)

## Near-term priorities

1. Ship the v0.1.0 release baseline (tag, reproducible `.pyz`/wheel artifacts, `SHA256SUMS`, release notes, CI on the canonical/mirrored host).
2. Close remaining maintainability and test-contract debt: module boundary extraction, golden JSON/exit-code contracts, single/workspace plan parity, and faster local verification.
3. Keep `.agents/` governance and preset content single-sourced, current, and curated; avoid expanding into a daemon/control-plane product.
4. Evaluate explicit follow-ups only with an ADR/owner decision: ADR-0010/0011 launcher snapshot/platform semantics, additional host bridge/import workflows, remote shared packs, and release automation beyond the GitHub mirror workflow.

Items that are explicitly out of scope remain listed in [docs/03-features.md](docs/03-features.md) and [CONSTRAINTS.md](CONSTRAINTS.md).
