# ADR-0054：可选规则引用完整性与挂载/MCP 锁

- 状态：已接受（2026-12-29；PolyOrch 上游反馈试点的实现进行中）
- 相关：[ADR-0027](0027-minimal-memory-backend-integration.md)、[ADR-0046](0046-mcp-guidance-and-usage-audit.md)、[ADR-0052](0052-optional-structured-memory-lint.md)

## 背景

规则可能引用本地 C/D/PIT 记忆 ID、点名仓库路径，并描述 MCP 服务器路由。过期引用/缺失路径，或写了路由规则却没挂载（或未提到已启用服务器），默认只检查相对 Markdown 链接和 symlink 的 RulesGate 看不到。新增检查必须可选、跨宿主通用，并可通过 allowlist/路径配置。

## 决策

1. 在 `.agents/targets.json` 增加可选顶层 `rule_lint` 配置：
   - `profile`：`off`（默认）或 `strict`。
   - `allow_ids`：引用解析接受的外部 C/D/PIT ID 可选列表。
   - `allow_paths`：允许缺失的反引号仓库路径 token 列表。
   - `mcp_router_rule`：源目录下的可选安全相对路径（如 `rules/common/tool-routing.md`），标识 MCP 路由规则。
2. 当 `profile = "strict"` 时，RulesGate 额外报告：
   - `RULE_REFERENCE_MISSING`：规则中的 C/D/PIT 引用无法解析到本地 `.agents/memorys` ID 或 `allow_ids`（跳过围栏代码）；
   - `RULE_PATH_MISSING`：反引号 `.agents/`/`.opencode/`/`scripts/`/`docs/`/`tests/`/`packs/`/`templates/`/`examples/` 路径不存在（跳过占位符/围栏代码/allowlist 路径/`.agents/mcp.local.json`）；
   - `RULE_MCP_ROUTER_MISSING`、`RULE_MCP_SERVER_UNROUTED`、`RULE_MCP_SERVER_UNKNOWN`：配置 `mcp_router_rule` 时，有效已启用 MCP 服务器必须在路由规则中被点名；规则中的 `local-*` token 必须是已知解析服务器；
   - `RULE_INSTRUCTION_MISSING`：已启用 OpenCode 宿主 `instructions[]` 中缺失的字面本地路径；`RULE_MCP_ROUTER_NOT_MOUNTED`：配置的 MCP 路由规则未列入其中。
3. 现有 RulesGate 链接/symlink/空文件检查与默认 `off` 行为不变。状态 `config.rule_lint` 暴露解析后的策略；不新增命令树、网络或运行时依赖。

## 后果

- 项目可主动启用引用/路径完整性与 MCP 路由/挂载检查；既有仓库除非启用 strict profile 否则不受影响。
- 使用现有 common 规则模板提到可选本地专用文件的项目可使用 `allow_paths`；仅在维护显式路由规则时配置 `mcp_router_rule`。
- OpenCode 专用挂载校验只在存在已启用 OpenCode 宿主时报告；其他宿主保留既有 adapter/规则检查。
