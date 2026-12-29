# ADR-0054: Optional Rule Reference Integrity and Mount/MCP Lock

- Status: Accepted (2026-12-29; implementation in progress for the PolyOrch upstream-feedback pilot)
- Related: [ADR-0027](0027-minimal-memory-backend-integration.md), [ADR-0046](0046-mcp-guidance-and-usage-audit.md), [ADR-0052](0052-optional-structured-memory-lint.md)

## Context

Rules may cite local C/D/PIT memory IDs, name repository paths, and describe MCP server routing. A stale citation/missing path or a routing rule that is written but not mounted (or does not mention enabled servers) is invisible to the default RulesGate, which checks only relative Markdown links and symlinks. New checks must stay opt-in, generic across hosts, and configurable by allowlists/paths.

## Decision

1. Add optional top-level `rule_lint` configuration in `.agents/targets.json`:
   - `profile`: `off` (default) or `strict`.
   - `allow_ids`: optional list of external C/D/PIT IDs accepted by citation resolution.
   - `allow_paths`: optional list of backticked repository path tokens accepted missing.
   - `mcp_router_rule`: optional safe relative path under the source directory (for example `rules/common/tool-routing.md`) identifying the MCP routing rule.
2. When `profile = "strict"`, RulesGate additionally reports:
   - `RULE_REFERENCE_MISSING` for C/D/PIT references in rules that do not resolve to local `.agents/memorys` IDs or `allow_ids` (fenced code skipped);
   - `RULE_PATH_MISSING` for backticked `.agents/`/`.opencode/`/`scripts/`/`docs/`/`tests/`/`packs/`/`templates/`/`examples/` path tokens that do not exist (placeholders/fenced code/allowlisted paths/`.agents/mcp.local.json` skipped);
   - `RULE_MCP_ROUTER_MISSING`, `RULE_MCP_SERVER_UNROUTED`, `RULE_MCP_SERVER_UNKNOWN` when `mcp_router_rule` is configured (enabled effective MCP servers must be named in the router rule; `local-*` tokens named there must be known resolved servers);
   - `RULE_INSTRUCTION_MISSING` for missing literal local entries in an enabled OpenCode host `instructions[]` and `RULE_MCP_ROUTER_NOT_MOUNTED` when the configured MCP router rule is not listed there.
3. Existing RulesGate link/symlink/empty checks and default `off` behavior are unchanged. Status `config.rule_lint` exposes the parsed policy; no new command tree, network, or runtime dependency is added.

## Consequences

- Projects can opt into citation/path integrity and MCP routing/mount checks; existing repositories are unaffected unless strict profile is enabled.
- Projects using existing common rule templates that mention optional local-only files can use `allow_paths`, and projects can set `mcp_router_rule` only when they maintain an explicit routing rule.
- OpenCode-specific mount verification is reported only when an enabled OpenCode host exists; other hosts keep existing adapter/rule checks.
