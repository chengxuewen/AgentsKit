# ADR-0009: Offline Fail-Closed MCP Launcher with Explicit Fetch Opt-In

- Status: Accepted (2026-12-21, user-adjudicated one by one; amended by ADR-0031)
- Related: [docs/adr/0007-opencode-mcp-format-compatibility.md](0007-opencode-mcp-format-compatibility.md), [docs/adr/0008-safe-mcp-migration-on-sync.md](0008-safe-mcp-migration-on-sync.md), [docs/adr/0031-mcp-launcher-default-fetch-with-offline-opt-out.md](0031-mcp-launcher-default-fetch-with-offline-opt-out.md), [.agents/memorys/decisions.md](../../.agents/memorys/decisions.md)

## Context

Built-in MCP launchers currently invoke `npx --yes pkg@version` for npm servers and `pixi run -e serena mcp-serena` for Serena. npm's `npx --yes` installs missing packages into the npm cache without prompting; `pixi run` may modify environments unless restricted. This conflicts with AgentsKit's "no network / no auto-install" promise and makes offline/CI behavior unpredictable. Community examples (OpenCode docs) commonly use `npx -y`, so convenience cannot simply be removed without a migration path.

## Decision

Adopt **strict offline fail-closed default with explicit opt-in**:

1. Launcher performs preflight checks for required executables and local package/environment availability before spawning a built-in server. Missing prerequisites fail with exit 2 and an actionable install/override hint; no implicit download/installation.
2. Network-assisted resolution/fetching (e.g. `npx` package fetch, `pixi` environment materialization) is allowed only when explicitly opted in via project/server configuration (e.g. `allow_fetch: true` or equivalent) or an explicit user-supplied `command`/`args`.
3. Documentation and `mcp list`/`doctor` dependency probes must describe this contract accurately: default offline, opt-in behavior is user-authorized.
4. Explicit `command`/`args` overrides remain user-owned and are executed as configured.

Implementation and tests are tracked in the accepted v0.2 hardening batch; current launcher behavior remains unchanged until landed.

## Consequences

- Offline/air-gapped/CI environments fail predictably with clear hints instead of hanging or mutating caches.
- Onboarding convenience is preserved through explicit opt-in configuration rather than hidden network behavior.
- Preflight logic needs cross-platform checks/tests (npm local/cache availability, pixi environment detection, node/pixi presence) and documented false-negative escape hatches.

## Implementation update (2026-12-22)

The strict offline default was amended by ADR-0031 and is now implemented: pinned npm/pixi built-ins fetch by default, while `allow_fetch: false` or `AGENTS_KIT_MCP_OFFLINE=1` performs offline preflight/`npx --offline`/`pixi --as-is` with exit 2 on missing cache/environment. Tests cover both online-default and offline paths.
