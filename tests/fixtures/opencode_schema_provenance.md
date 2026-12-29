# OpenCode Schema Provenance

- OpenCode version: 2.6.7 (installed local binary; observed 2026-12-28)
- Capture date: 2026-12-28
- Capture method: read-only `opencode --version`, `opencode debug paths db` (path only; no database open), and read-only schema inspection (`sqlite_master`, `PRAGMA table_info`) on a private snapshot; plus official OpenCode `packages/core/src/database/schema.gen.ts` DDL. No prompt/row content or secrets were recorded.
- Fallback source: official OpenCode repository `packages/core/src/database/schema.gen.ts` when owner host capture is unavailable.

## Observed tables and columns (relevant subset)

- `session_v2`: includes `id`, `project_id`, `directory`, `time_created`, `time_updated`.
- `project`: includes `id`, `worktree`.
- `project_directory` (separate table): `project_id`, `directory`, `type`, `strategy`, `time_created`.
- `session_message`: `id`, `session_id`, `type`, `seq`, `time_created`, `time_updated`, `data`.
- `session_part`: `message_id`, `session_id`, `ordinal`, `type`, `call_id`, `time_created`, `time_updated`, `data`.
  - Tool discriminator: `session_part.type = 'tool'` column (not a JSON field).
  - Tool name: `json_extract(data,'$.name')`.
  - Status: `json_extract(data,'$.state.status')`.
  - Call identity: `call_id` column when present.
  - Nested tool calls: `json_extract(data,'$.state.metadata.toolCalls')` entries expose `$.tool` / status.
- `credential` / `env_secret` tables exist in v2.6.7; the report never selects or emits their values and treats the private snapshot as sensitive temporary data.
- Inline layout: pre-2.4.0 or `experimental.part_rows:false` databases store tool blocks in `session_message.data.content[]`; OpenCode 2.4.0 (2026-11-23) moved assistant parts to `session_part` by default. Mixed databases may contain both; the report merges `session_part` rows (ordinal order) with remaining inline content and dedupes by session/call identity.

## Legacy layout status

- Legacy `part` table (schema 1): shape is supported only when observed JSON paths match the verified fallback (`$.name` or `$.tool`, `$.state.status`/`$.status`, `$.callID`/`$.call_id`). If a database exposes an unrecognized/missing schema, the report fails closed with `SCHEMA_UNSUPPORTED` and emits no `unused[]`.

## Fixture consistency

Tests in `tests/test_mcp_usage_report.py` build synthetic SQLite fixtures from this provenance: v2.6.7 `session_part` columns/JSON paths, `session_message.data.content[]` inline blocks, legacy `part` shape, mixed/duplicate rows, nested toolCalls and unknown-schema failure.
