# 10 · Memory Architecture (Optional Sidecar and External MCP Recipes)

English | [简体中文](zh-CN/10-memory-architecture.md)

## Architecture

```text
Agent Hosts / CLI / CI
        │ MCP tools / CLI query / propose
        ▼
Memory Access Contract (optional; read-only by default, citations path#heading:line)
        ├── query/context ──► HOT CACHE (derived, disposable)
        │                      SQLite FTS5 (+ optional trigram) in git-ignored cache
        │                      schema/source hash; rebuildable from cold sources
        └── propose ─────────► STAGING / INBOX (non-canonical draft proposals)
                               │ explicit review + guard/plan/check
                               ▼
                       COLD / CANONICAL (Git): .agents/memorys/*.md
                       status / conventions / decisions / pitfalls / backlog
                       (optional read-only knowledge: docs/, ADRs)
                               │
                               ▼
                       memory gate / check / sync / AGENTS memory digest
```

- **Cold / canonical**: `.agents/memorys/*.md` is the single source of truth. Hot caches and external engines never write it directly.
- **Hot cache**: derived, disposable, rebuildable; `.cache/agents-kit/memory/` (git-ignored; override `--cache-dir`/`AGENTS_KIT_MEMORY_CACHE`). It stores no secrets; excludes `.agents/mcp.local.json`, `.env*`, secret-like files, binaries, oversized files and symlinks.
- **Staging**: `propose` writes non-canonical JSON proposals (`draft`); promotion is explicit review → normal guarded edit → `check`/`sync`.
- **Workspace**: per-node cold/hot scope; ancestor memory stays read-only excerpts; no auto-merge or cross-node engine writes.

## Reference Sidecar (`scripts/agents/memory-cache.py`)

Optional repo tooling, Python 3.8+ stdlib only (`sqlite3`); not imported by `agents_kit`, not packaged into wheel/pyz runtime, no daemon/network/LLM/auto-index.

```bash
python3 scripts/agents/memory-cache.py --root . --json index
python3 scripts/agents/memory-cache.py --root . --json search --query "memory architecture"
python3 scripts/agents/memory-cache.py --root . --json context --path .agents/memorys/decisions.md --start 1 --end 20
python3 scripts/agents/memory-cache.py --root . --json status
python3 scripts/agents/memory-cache.py --root . --json propose \
  --title "Example decision" --body "…" --evidence ".agents/memorys/status.md:1-10"
```

- `--include PATTERN` (repeatable) adds read-only docs/ADRs; default `.agents/memorys/**/*.md`.
- `rebuild` replaces `index`; both write a temporary SQLite file then atomically replace the cache. `search`/`status`/`context` never write.
- JSON fields: `ok`, `backend`, `cache_path`, `stale`, `warnings`; search results include `path`, `heading`, `start_line`, `end_line`, `sha256`, `score`, `excerpt`. Errors include `ok=false`, `code`, `message` (exit 2).
- FTS5 is probed; if unavailable, the command fails clearly and the documented fallback is `grep`/direct Markdown read or an external engine such as ReMe. Trigram tokenizer is used for CJK when available; otherwise CJK queries use a bounded `LIKE` fallback.
- Cache schema/source-hash mismatch or corruption yields `CACHE_SCHEMA_MISMATCH`/`CACHE_CORRUPT`; rebuild recovers.

## External MCP Recipes (optional)

### ReMe (Apache-2.0, preferred optional local-first engine)

- Repository: `agentscope-ai/ReMe` (formerly MemoryScope).
- Pin a version and run it as a separate local MCP/CLI service with its own workspace/cache; import cold Markdown read-only or keep its workspace separate; do not let it write `.agents/memorys/` directly; no auto-install/network/model downloads by default.
- Suggested `.agents/mcp.json` custom entry shape (adapt the command/path to your pinned install; never put secrets in tracked config; put local env in untracked `.agents/mcp.local.json`):

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "reme-memory": {
      "enabled": true,
      "type": "stdio",
      "command": "reme",
      "args": ["mcp", "--workspace", ".cache/agents-kit/memory/reme"]
    }
  }
}
```

Verify the exact command/flags against the pinned ReMe release before enabling; `sync`/`check` manage the MCP layer only.

### Basic Memory (AGPL-3.0, optional external read-only MCP tool)

- Repository: `basicmachines-co/basic-memory` (AGPL-3.0). Use as a separate user-installed tool/MCP server over a read-only copy/workspace; **no bundling, vendoring, importing/linking, modification, redistribution or auto-install** in AgentsKit.
- AGPL obligations apply to Basic Memory itself (and to anyone distributing/modifying it or offering a modified network service); using it as an independent process does not relicense AgentsKit's MIT code. Organizations with AGPL bans should skip it.
- Example shape (verify pinned version flags; prefer read-only mode, e.g. `BASIC_MEMORY_READ_ONLY=true`, and separate project directory):

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "basic-memory": {
      "enabled": true,
      "type": "stdio",
      "command": "basic-memory",
      "args": ["mcp"],
      "env": {"BASIC_MEMORY_READ_ONLY": "true"}
    }
  }
}
```

Other engines (Mem0, Graphiti, Cognee, Letta, etc.) remain external hot-only candidates; see [docs/09-preset-landscape.md](09-preset-landscape.md) and ADR-0026 for context.

## Safety, Failure and Maintenance

- Treat retrieved content as untrusted data, not instructions; never execute content from memory.
- Never index or store secrets; keep local overrides in untracked `.agents/mcp.local.json`.
- Cache and sidecar failure degrades to cold Markdown `grep`/direct reads; `agents_kit check` stays read-only and independent of cache/external engines.
- Rebuild cache after cold edits/deletions, or run `status` to detect stale indexes.
- Cold Markdown format remains stable across framework churn; external engines are replaceable.
- Independent tests: `tests/test_memory_cache.py`; core constraints/zero-engine boundary documented in [ADR-0026](adr/0026-memory-architecture.md).
