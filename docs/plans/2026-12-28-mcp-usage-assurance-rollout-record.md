# MCP Usage Assurance Rollout Record

- Status: in progress — host e2e accepted; baseline captured; trial window pending
- Owner: repository owner/maintainer
- rollout_start: `2026-12-29T02:00:00Z`
- trial_end: `2027-01-12T02:00:00Z` (14 days after rollout_start)
- Default trial window: 14 days AND at least 10 project sessions in scope; below the floor the result is `inconclusive` and no server may be disabled.
- Pre-rollout baseline: captured before rollout triggers at `--now 2026-12-29T02:00:00Z` over the historical window `2026-12-15T02:00:00Z`..`2026-12-29T02:00:00Z`; do not use post-rollout sessions as baseline.
- Baseline command (Unix; Windows use `py -3`):
  `python3 .cache/agents-kit/tools/mcp-usage-report.py --repo . --db "$HOME/.local/share/opencode/opencode.db" --since 14d --now 2026-12-29T02:00:00Z --max-db-bytes 12G --max-wal-bytes 1G --max-rows 5000000 --timeout-seconds 600 --json`
- Baseline result: `ok: true`, schema 1, `ROW_MALFORMED` 113883 rows skipped, `ROW_TOO_LARGE` 38 rows skipped; baseline project sessions in scope: 54 (read-only aggregate count). Per-server baseline: `local-codegraph` calls 0 / failures 0 / sessions 0 / unused true; `local-playwright` 0 / 0 / 0 / unused true; `local-serena` 57 / 1 / 3 / unused false; derived `local-memory-sqlite-fts5` 0 calls / derived true / unused false.
- Baseline evidence: `docs/plans/2026-12-28-mcp-usage-assurance-rollout-baseline.json`; SHA-256 `d17bedcacb1fce49a23eacbc579faaad098d2e8c69664205a1ba4afa235100b0`.
- Trial result: PENDING — trial window has not elapsed (ends `2027-01-12T02:00:00Z`); record trial per-server calls/failures, session denominator, decision, owner/date and report evidence hash after 14 days AND >=10 project sessions in scope. Below the floor the result is `inconclusive`; no server is disabled now.
- Zero-use disable decision: only eligible non-derived servers with zero calls after the floor is met; use `agents-kit mcp disable <name>` + `agents-kit sync`; re-enabling a server + `sync` regenerates the cached usage report after zero-enabled removal.
- Host e2e acceptance evidence: `docs/plans/2026-12-28-mcp-usage-assurance-host-e2e-evidence.json` — accepted, exit 0, date `2026-12-29T01:54:32Z`, OpenCode `v2.6.7`, model `deepseek/deepseek-flash`, per-server deltas `local-codegraph` +1 / 0 failures, `local-serena` +3 / 0 failures, tools counts 1/2; SHA-256 `50e0249123b8ee0805eab85e303cd678c0f1c8ef00b77704ab75b6128c0ae138`. Exit 3/managed-config skip requires explicit owner waiver recorded there and never counts as pass.
- Opt-in live launcher smoke: `AGENTS_KIT_MCP_E2E=1` `local-codegraph`, `local-serena`, and `local-playwright` all returned `ok: true` with tools/list evidence (2026-12-29).
