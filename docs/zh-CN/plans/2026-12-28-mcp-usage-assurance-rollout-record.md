# MCP 使用保障 Rollout 记录

- 状态：进行中——host e2e 已接受；基线已采集；trial 窗口待完成
- Owner：仓库 owner/maintainer
- rollout_start：`2026-12-29T02:00:00Z`
- trial_end：`2027-01-12T02:00:00Z`（rollout_start 后 14 天）
- 默认 trial 窗口：14 天且范围内至少 10 个项目会话；低于分母结果为 `inconclusive`，不得禁用任何 server。
- Pre-rollout 基线：在 rollout 触发词前以 `--now 2026-12-29T02:00:00Z` 采集历史窗口 `2026-12-15T02:00:00Z`..`2026-12-29T02:00:00Z`；不要把 rollout 后的会话当基线。
- 基线命令（Unix；Windows 使用 `py -3`）：
  `python3 .cache/agents-kit/tools/mcp-usage-report.py --repo . --db "$HOME/.local/share/opencode/opencode.db" --since 14d --now 2026-12-29T02:00:00Z --max-db-bytes 12G --max-wal-bytes 1G --max-rows 5000000 --timeout-seconds 600 --json`
- 基线结果：`ok: true`，schema 1，`ROW_MALFORMED` 跳过 113883 行，`ROW_TOO_LARGE` 跳过 38 行；基线范围内项目会话数：54（只读聚合计数）。每 server 基线：`local-codegraph` calls 0 / failures 0 / sessions 0 / unused true；`local-playwright` 0 / 0 / 0 / unused true；`local-serena` 57 / 1 / 3 / unused false；派生 `local-memory-sqlite-fts5` 0 calls / derived true / unused false。
- 基线证据：`docs/plans/2026-12-28-mcp-usage-assurance-rollout-baseline.json`；SHA-256 `d17bedcacb1fce49a23eacbc579faaad098d2e8c69664205a1ba4afa235100b0`。
- Trial 结果：待定——trial 窗口尚未结束（至 `2027-01-12T02:00:00Z`）；需在 14 天且范围内至少 10 个项目会话后记录 trial per-server calls/failures、会话分母、决策、owner/date 与报告 evidence hash。低于下限结果为 `inconclusive`；当前不禁用任何 server。
- 零使用禁用决策：仅在达到会话下限后，对 eligible 非派生且 calls 为零的 server 执行 `agents-kit mcp disable <name>` + `agents-kit sync`；零 enabled 删除缓存报告后，重新启用 server + `sync` 会重新生成缓存报告。
- Host e2e 验收证据：`docs/plans/2026-12-28-mcp-usage-assurance-host-e2e-evidence.json`——accepted，exit 0，日期 `2026-12-29T01:54:32Z`，OpenCode `v2.6.7`，模型 `deepseek/deepseek-flash`，每 server 增量 `local-codegraph` +1 / 0 failures、`local-serena` +3 / 0 failures，tools 数量 1/2；SHA-256 `50e0249123b8ee0805eab85e303cd678c0f1c8ef00b77704ab75b6128c0ae138`。exit 3/managed-config skip 需要在该文件显式记录 owner 豁免且绝不算通过。
- Opt-in live launcher smoke：`AGENTS_KIT_MCP_E2E=1` 下 `local-codegraph`、`local-serena`、`local-playwright` 均返回 `ok: true` 与 tools/list 证据（2026-12-29）。
