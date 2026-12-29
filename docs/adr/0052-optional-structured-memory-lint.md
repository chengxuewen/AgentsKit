# ADR-0052: Optional Structured Memory Templates and Lint

- Status: Accepted (2026-12-29; implementation in progress for the PolyOrch upstream-feedback pilot)
- Related: [ADR-0026](0026-memory-architecture.md), [ADR-0027](0027-minimal-memory-backend-integration.md), [ADR-0050](0050-root-document-ownership-and-budget.md)

## Context

AgentsKit's MemoryGate checks only that the five canonical Markdown memory files exist, are readable and non-empty. Larger projects keep structured memory with unique IDs (C/D/PIT), append-only decision chunks and a generated index, local citation resolution, size budgets, evidence claims, and fresh root-document digests. These checks must be optional, offline, Markdown-only, and must not introduce a memory engine, daemon, storage dependency, or CLI subcommand tree.

## Decision

1. Add the `packs/memorys/history-archive.md` template and document the optional structured memory convention in `packs/memorys/README.md` and `packs/memorys/decisions.md`; update `packs/index.json`/profiles and preset tests. Default `init --memory` behavior remains unchanged.
2. Add optional top-level `memory_lint` configuration in `.agents/targets.json`:
   - `profile`: `off` (default) or `structured`.
   - `allow_ids`: optional list of external IDs accepted by local citation resolution (default `[]`).
   - `evidence_lint`: optional boolean (default `false`) for claim sentences that must name a command/test/evidence.
   - `max_status_bytes` (default 8000), `max_file_bytes` (default 262144), `max_chunk_entries` (default 64): positive integer bounds.
3. When `profile = "structured"`, MemoryGate additionally reports:
   - `MEMORY_DUPLICATE_ID` for duplicate `## C<n>`, `## PIT-<n>`, or `## D<n>:` IDs across active memory and decision chunks;
   - `MEMORY_CHUNK_RANGE` when a `decisions/D<start>-D<end>.md` chunk has inverted range or an entry outside its filename range;
   - `MEMORY_INDEX_STALE` when chunks exist or `decisions/INDEX.md` exists and the index is missing or omits a chunk filename/decision ID;
   - `MEMORY_SIZE_EXCEEDED` for configured status/file/chunk-entry bounds;
   - `MEMORY_DANGLING_REFERENCE` for unresolved `C<n>`/`D<n>`/`PIT-<n>` references outside code spans/fences (allowlist accepted);
   - `MEMORY_UNEVIDENCED_CLAIM` (only with `evidence_lint: true`) for claim sentences without backticked/command/test evidence;
   - `MEMORY_DIGEST_STALE` when a managed memory marker in a root document does not match the current memory content rendered in the configured `memory.digest` mode.
4. Default profile `off` preserves all existing MemoryGate findings; no new CLI command tree or runtime dependency is added. Status `config.memory_lint` exposes the parsed policy.

## Consequences

- Projects can opt into structured memory checks while keeping Markdown canonical and offline behavior.
- Existing projects and default templates are unaffected; history archive template is indexed and included in standard/full profiles but not forced on `init --memory`.
- Chunk/index freshness checks require projects to regenerate `decisions/INDEX.md` after changing archived decisions; projects that do not enable structured lint are unaffected.
