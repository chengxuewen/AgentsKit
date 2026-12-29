# AgentsKit Documentation

English | [简体中文](zh-CN/README.md)

Start with [../README.md](../README.md) for the landing page and quick start, or [../MANUAL.md](../MANUAL.md) for the operator quick reference. Normative contracts live in [../PROTOCOL.md](../PROTOCOL.md).

## Start here (tutorials)

- [README quick start](../README.md#3-quick-start)
- [MANUAL onboarding](../MANUAL.md)
- [02-scenarios](02-scenarios.md) — end-to-end usage scenarios

## How-to guides

- [14-recipes-and-troubleshooting](14-recipes-and-troubleshooting.md) — task recipes and failure fixes
- [07-migration](07-migration.md) — migrate existing repositories
- [06-dev-workflow](06-dev-workflow.md) — development loop, overrides, remote testing, RC
- [CONTRIBUTING.md](../CONTRIBUTING.md) — contribution workflow

## Reference

- [12-cli-reference](12-cli-reference.md) — commands, options, exit codes and JSON output
- [13-configuration-reference](13-configuration-reference.md) — MCP, targets and lock configuration
- [PROTOCOL.md](../PROTOCOL.md) — normative protocol and data contracts
- [03-features](03-features.md) — feature modules and scope
- [04-architecture](04-architecture.md) — layers, source layout and data flow
- [10-memory-architecture](10-memory-architecture.md) — memory backend contract
- [11-workflow-layering](11-workflow-layering.md) — workflow entry and specialist skill model
- [commit-conventions](commit-conventions.md) — commit format and hooks
- [adr/](adr/) — Architecture Decision Records
- [CHANGELOG.md](../CHANGELOG.md) — change history

## Explanation

- [01-positioning](01-positioning.md) — definition, goals and non-goals
- [03-features](03-features.md) — feature scope and roadmap
- [04-architecture](04-architecture.md) — architecture and boundaries
- [05-distribution](05-distribution.md) — distribution model and comparisons
- [08-risks-decisions](08-risks-decisions.md) — risks, open questions and ADR index
- [09-preset-landscape](09-preset-landscape.md) — preset research and curation
- [10-memory-architecture](10-memory-architecture.md) — memory architecture
- [11-workflow-layering](11-workflow-layering.md) — layered workflow model

## Plans and records

| Record | Status | Notes |
|---|---|---|
| [MCP usage assurance plan](plans/2026-12-28-mcp-usage-assurance.md) | Implemented; host e2e accepted; trial pending | `agents-mcp` router, usage report, verification helpers; rollout trial ends `2027-01-12T02:00:00Z` |
| [MCP usage assurance rollout record](plans/2026-12-28-mcp-usage-assurance-rollout-record.md) | In progress | Baseline captured; trial window pending |
| [MCP usage assurance host e2e evidence](plans/2026-12-28-mcp-usage-assurance-host-e2e-evidence.json) | Accepted | Sanitized exit-0 host e2e sign-off evidence |
| [MCP usage assurance rollout baseline](plans/2026-12-28-mcp-usage-assurance-rollout-baseline.json) | Recorded | Pre-rollout usage report evidence |
| [Memory switch CLI plan](plans/2026-12-28-memory-switch-cli.md) | Planned (not implemented) | Adds interactive `memory switch` in a sibling plan; no `memory` subcommand tree exists yet |
| [Expert panel remediation plan](plans/2026-12-29-expert-panel-remediation.md) | In progress (started 2026-12-29) | 9 owner adjudications ruled; batches for correctness/security, release/evidence, architecture/standards |
| [Long-range task plan](plans/2026-12-29-long-range-plan.md) | Planned (adjudicated 2026-12-29) | Private-use 0.2 -> 0.3 -> 1.0 horizons; contract freeze, hooks, docs reconciliation and 1.0 readiness gates |

## Governance and style

- [15-docs-and-cli-style](15-docs-and-cli-style.md) — documentation and CLI help style contract
- [adr/README.md](adr/README.md) — decision record index
- [06-dev-workflow](06-dev-workflow.md) — local verification and release workflow
- [CONTRIBUTING.md](../CONTRIBUTING.md) — contribution checklist
