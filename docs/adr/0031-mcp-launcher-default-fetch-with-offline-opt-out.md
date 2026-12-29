# ADR-0031: MCP Launcher Default Fetch with Explicit Offline Opt-Out

- Status: Accepted (2026-12-22, owner-adjudicated D-01 option A; amends ADR-0009)
- Related: [ADR-0009](0009-offline-fail-closed-mcp-launcher.md), [ADR-0010](0010-launcher-catalog-snapshot-separation.md), [ADR-0030](0030-audit-remediation-asset-and-path-hardening.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

ADR-0009 accepted a strict offline fail-closed launcher default with explicit fetch opt-in, but the implementation still invoked `npx --yes` and `pixi run`. The audit flagged this policy/implementation mismatch and the owner adjudicated D-01 option A: default network fetch is preferable for out-of-box usability (fresh `init` enables `local-codegraph` and `local-serena`, which work without manual package installation), while offline/CI users need an explicit no-network switch. `check`/`status`/`doctor` must remain offline and read-only; `init`/`sync` must stay offline and make only guarded local writes (no network calls or project scripts).

## Decision

1. **Default allow fetch for pinned built-ins.** Built-in `npm` and `pixi` launchers may fetch/install their pinned package or environment at launch time by default (`npx --yes <pkg>@<version>`, `pixi run -e <env> <task>`). Explicit `command` overrides remain user-owned and unchanged; launchers remain thin dispatchers, never gateways.
2. **Explicit offline controls.** `.agents/mcp.json` accepts optional boolean `allow_fetch` at top level and per server (default `true`); runtime `.agents/mcp.local.json` may override it globally or per server. `AGENTS_KIT_MCP_OFFLINE=1` (also `true`/`yes`/`on`) forces offline for every built-in regardless of config. Precedence: env force-off > local server > local global > project server > project global > default `true`. Non-boolean values in project config fail validation (exit 2).
3. **Offline mode fails closed without network.** When fetch is disabled, npm servers require `npm` and preflight local cache availability via `npm exec --offline --yes --package=<spec> -- node -e "process.exit(0)"`, then launch with `npx --offline --yes <spec>` and `npm_config_offline=true`; pixi launches with `pixi run --as-is` (no install/lock updates). Missing cached packages/environments exit 2 with an install/override hint and make no network request. `check`/`status`/`doctor` remain strictly offline/read-only; `init`/`sync` remain offline and limited to guarded local writes.
4. **Transparency without warnings.** `mcp list`/`mcp status` JSON exposes `allow_fetch` on each resolved server plus config-level `allow_fetch`/`offline_forced`; human server lines show `fetch=allowed|disabled`; `doctor --json`/human adds an informational `mcp_fetch` check. These report mode only and never download.
5. **Supersede ADR-0009's default.** ADR-0009 is amended by this ADR: its offline fail-closed default is replaced by default fetch + explicit offline opt-out; its safety intent (no gateway, clear failure hints, no network in read-only commands) is preserved. Project security rules and EN/zh docs are updated accordingly.
6. **Tests.** Cover config defaults, invalid types, top-level/per-server/local/env precedence, `mcp list`/`doctor` fields, actual launcher default `npx --yes`, offline preflight rejection without invoking `npx`, offline cache success `npx --offline`, and pixi `--as-is`.

## Consequences

- Fresh `init` works out-of-box with network access (`local-codegraph`/`local-serena`) without extra package-install steps; static scanners may still flag `npx --yes`, so offline/CI profiles set `allow_fetch: false` or `AGENTS_KIT_MCP_OFFLINE=1`.
- Offline hosts and CI can enforce no-network deterministically and get explicit failures when local caches/environments are missing.
- Read-only commands (`check`/`status`/`doctor`) stay deterministic/offline; `init`/`sync` never call the network or execute project scripts and only write guarded local config/generated outputs; network/installation happens only inside the launcher process when explicitly allowed by policy.
- ADR-0009's stricter preflight default is deferred/amended; no new CLI subcommand or gateway is introduced.
