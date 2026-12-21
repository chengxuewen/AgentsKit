# Architecture Decision Records

English | [简体中文](../zh-CN/adr/README.md)

| ADR | Status | Decision |
|---|---|---|
| [0001](0001-narrow-scope-agents-kit.md) | Accepted | Do not launch full AgentOutrigger; converge on AgentsKit CLI |
| [0002](0002-python-stdlib-cli.md) | Accepted | Implement CLI with Python 3.8+ stdlib; no Rust/TUI |
| [0003](0003-keep-dot-agents-source-of-truth.md) | Accepted | Keep `.agents/` single source; no `.outrigger/` |
| [0004](0004-distribution-and-dev-override.md) | Accepted | Immutable artifacts + explicit dev override + forbid dev in CI |
| [0005](0005-localization-default-english.md) | Accepted | Localization: English default, Simplified Chinese switchable |
| [0006](0006-commit-conventions-and-self-governance.md) | Accepted | Commit conventions enforced by hooks + repository self-governance `.agents/` |

New ADRs use `NNNN-title.md` with: Status, Context, Decision, Consequences.
