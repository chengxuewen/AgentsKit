# ADR-0027: Minimal Memory Backend Integration (targets.json, init --memory, sync/check)

- Status: Accepted (2026-12-21, owner-directed; amends ADR-0026; amended by [ADR-0045](0045-memory-mcp-server-naming.md))
- Related: [ADR-0001](0001-narrow-scope-agents-kit.md), [ADR-0002](0002-python-stdlib-cli.md), [ADR-0003](0003-keep-dot-agents-source-of-truth.md), [ADR-0026](0026-memory-architecture.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

ADR-0026 established layered memory with cold Markdown canonical and optional sidecar/external MCP recipes, but left integration mostly manual: consumers had to copy the sidecar script, hand-edit `.agents/mcp.json`, and hand-craft prompts. Meanwhile `sync` rendered a multi-line memory digest into `AGENTS.md`, so large `memorys/*.md` files still consumed context every session. The owner directed a simpler, retrieval-first result:

- use an existing memory framework directly (Basic Memory default; ReMe/sqlite-fts5/markdown switchable);
- keep other-project onboarding to existing commands with no new `memory` command tree;
- keep cold Markdown canonical and avoid preloading memory content.

## Decision

1. **One optional config field.** `.agents/targets.json` accepts optional `memory`:
   - string backend: `basic-memory` (default when `--memory` is passed without a value), `reme`, `sqlite-fts5`, `markdown`, `none`;
   - optional object: `{"backend": "...", "digest": "tiny|off|full", "workspace": "relative/path", "mcp_server": "memory"}` with strict validation and path containment.
   - Omitted `memory` preserves legacy full digest rendering. Active backends default to `digest: "tiny"`; explicit `none` defaults to `digest: "off"`; workspace defaults to `.cache/agents-kit/memory/<backend>`.
2. **Minimal CLI surface.** Only `agents-kit init --memory [BACKEND]` is added. There is no `agents-kit memory ...` subcommand family. Switching backends is editing the `memory` field and running the existing `agents-kit sync`; `check` validates and `status`/`doctor` report backend availability. `init --memory` also materializes the five memory templates and `skills/memory-curation` through initial packs.
3. **Derived MCP entry + tiny router.** `sync` derives the `memory` MCP server entry from `targets.json` into generated `.mcp.json` / `.opencode/opencode.json` without requiring or rewriting `.agents/mcp.json`; a conflicting custom `.agents/mcp.json` server or built-in catalog server name fails closed. When an active memory backend is configured, `sync` creates a minimal `AGENTS.md` or appends missing marker blocks without overwriting existing narrative, then renders the `agents-memory` marker as a short router for active backends (no memory excerpts), cold-only links for `markdown`, or empty content for `off`/`none`. Full digest remains available via `digest: "full"` or legacy omitted memory field with an untrusted-data warning and escaping. `init --memory` for MCP backends (`basic-memory`, `reme`, `sqlite-fts5`) adds `.cache/agents-kit/` to `.gitignore` when absent (`markdown`/`none` do not modify `.gitignore`). `workspace` must stay under `.cache/agents-kit/memory/<subdir>/`; cache/staging paths inside `.agents/` are rejected.
4. **Backend behavior.**
   - `basic-memory` (default, AGPL-3.0 external tool): generated command `basic-memory mcp` with isolated `BASIC_MEMORY_CONFIG_DIR`/`BASIC_MEMORY_HOME` under the git-ignored cache workspace, `BASIC_MEMORY_DEFAULT_PROJECT=main`, `BASIC_MEMORY_MCP_PROJECT=main`, and `BASIC_MEMORY_READ_ONLY=true`; `sync` mirrors `.agents/memorys/*.md` into `<workspace>/notes/` (skipping secret-like/binary/oversized files and pruning stale mirror notes) so the external indexer reads cold memory without writing canonical `.agents/`; indexer metadata may be added only in the cache mirror. Install hint: `uv tool install basic-memory`.
   - `reme` (Apache-2.0, **advanced/manual** external service/tool): generated command `reme start service.backend=mcp service.transport=stdio workspace_dir=<workspace>`; user must pin a release and configure LLM/embedding/workspace import separately; the default cache workspace is disposable, and switching config alone does not make ReMe ready. Install hint: `pip install "reme-ai[core]"`.
   - `sqlite-fts5`: `sync` materializes the standalone stdlib sidecar from `templates/memory-cache.py.tmpl` into `<workspace>/memory-cache.py` (missing template fails sync); generated command uses `python3` on POSIX and `py -3` on Windows; the sidecar exposes a local stdio MCP server (`serve`) with strict UTF-8 JSON-RPC argument validation and `memory_search`/`memory_get`/`memory_status`/`memory_propose`, lazily rebuilding missing/stale/corrupt FTS5 caches. `memory_get`/`context` only read included Markdown sources and apply the same size/binary/secret filters as indexing.
   - `markdown`: cold Markdown only, no MCP server; `none`: no memory integration.
5. **Boundaries preserved.** External frameworks are never bundled, vendored, modified or auto-installed; AgentsKit only prints official install hints. `agents_kit` embeds no memory database/vector store/engine and never imports or executes the sidecar. The sidecar template is an optional generated asset materialized only when `sqlite-fts5` is selected, not runtime code imported by the core. `check` remains read-only and independent of caches/external binaries. Cold `.agents/memorys/*.md` stays canonical; cache mirrors and indexes are disposable and git-ignored. Staging proposals remain non-canonical.
6. **Docs/tests.** PROTOCOL, docs/10, README/MANUAL and zh-CN mirrors describe one-command setup and one-field switching; tests cover config validation, init/sync/check/status/doctor, backend switching, cache independence, collision/error handling and MCP sidecar tools.

## Consequences

- Other projects enable memory with one init flag (or one field plus `sync`), and switch frameworks without new commands or rewriting cold memory.
- Always-on memory context drops from a multi-KB digest to a small router when an active backend or `markdown` is selected.
- Users take on external framework installation/licensing for Basic Memory (AGPL-3.0 external tool) or ReMe (Apache-2.0 service); `sqlite-fts5` remains an offline stdlib fallback.
- Existing `.agents/mcp.json` custom MCP servers remain valid; only the reserved derived memory server name is validated for collisions.
