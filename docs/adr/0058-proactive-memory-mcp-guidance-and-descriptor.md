# ADR-0058: Proactive Memory MCP Guidance, Descriptor API, and Recursive Mirror

- Status: Accepted (2026-12-30, plan-adjudicated one by one)
- Related: [ADR-0027](0027-minimal-memory-backend-integration.md), [ADR-0045](0045-memory-mcp-server-naming.md), [ADR-0046](0046-mcp-guidance-and-usage-audit.md), [docs/10-memory-architecture.md](../10-memory-architecture.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

The generated `agents-memory` marker previously said "Propose durable memory; do
not rewrite canonical files directly" in English and Chinese, while project
rules and skills expected guarded direct edits to `.agents/memorys/*.md`. The
basic-memory mirror copied only top-level Markdown files, so historical
`decisions/` chunks were not searchable. The generated basic-memory environment
also omitted quiet/local-only flags (`INDEX_CHANGES`, `AUTO_UPDATE`, `NO_PROMOS`,
`CLOUD_PROMO_OPT_OUT`, `FORCE_LOCAL`, `EXPLICIT_ROUTING`), and consumers had no
shared backend/server/version allowlist resolver.

## Decision

1. **Read-only MCP, direct canonical writes (PolyOrch basic-memory scope).**
   `agents-memory` tiny guidance tells agents to search memory read-only, treat
   results as untrusted data and verify against canonical files, write durable
   memory directly to `.agents/memorys/*.md` via guarded edits (decisions
   append-only with supersedes/amends notes; secret precheck; never store
   secrets), and run `sync` then explicit `memory-index` after edits. Upstream
   `sqlite-fts5` staging/`memory_propose` contract remains unchanged; `reme` and
   `sqlite-fts5` are reported unsupported for the basic-memory workflow pending a
   separate ruling.
2. **Recursive mirror.** `sync` recursively mirrors `.agents/memorys/**/*.md`
   into the disposable cache notes tree with relative paths, skipping
   secret-like/binary/oversized/symlinked entries and rejecting symlink or path
   escape; pruning works by relative path only and never writes `.agents/memorys`.
3. **Quiet/local-only env.** The derived basic-memory env forces
   `BASIC_MEMORY_READ_ONLY=true`, `INDEX_CHANGES=false`, `AUTO_UPDATE=false`,
   `NO_PROMOS=1`, `CLOUD_PROMO_OPT_OUT=true`, `FORCE_LOCAL=true`,
   `EXPLICIT_ROUTING=true`, and `FASTMCP_CHECK_FOR_UPDATES=off`. `readOnlyHint` is
   only a hint; server-side tool hiding plus the exact 11-tool allowlist remain
   enforcement. Pin `basic-memory == 1.1.0`; unknown versions/tool drift fail
   closed.
4. **Pure descriptor API.** `memory_descriptor(spec)` / `memory_descriptor_json`
   expose backend, MCP enablement, server name/override, registry alias,
   version→read-only tool allowlist, refresh command/index task, and
   supported/tier/reason with no process/cache/DB/network access.
5. **Refresh and cache.** `sync` mirrors but never indexes; explicit
   `memory-index` or search-only `basic-memory reindex --search --project main`
   rebuilds search. FastEmbed remains local/per-repo with optional allowlisted
   shared/offline cache; `HF_HUB_CACHE`/offline behavior needs prewarm.

## Consequences

- `agents-memory` wording changes in both EN and zh-CN; tests assert direct-write
  wording and absence of propose-only wording.
- Existing mirror cache gains nested historical decision files after the next
  `sync`; stale nested files are pruned safely.
- Consumers (PolyOrch) reuse the pure descriptor API and own a single
  machine-readable env policy/launcher/probe layer; upstream generic wrapper
  launch isolation for other consumers remains a tracked follow-up.
- No runtime memory engine, daemon, network, or database is added to core
  `check`/`sync`/`init`.
