# ADR-0007：OpenCode MCP 配置格式兼容（V1/V2/JSONC）

- 状态：Accepted (2026-12-21，用户逐项裁决通过)
- 相关：[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)、[docs/zh-CN/04-architecture.md](../04-architecture.md)、[.agents/memorys/decisions.md](../../../.agents/memorys/decisions.md)

## 背景

OpenCode 当前官方 MCP 文档使用 V2 形态：服务器名在 `mcp.servers.<name>` 下，禁用使用 `disabled: true`，示例文件为 `opencode.jsonc`。既有消费仓库与 AgentsKit 当前渲染器使用 V1 形态：服务器名直接位于 `mcp` 下，使用 `enabled` 与 local `type`。`render_opencode_config()`（`agents_kit/mcp.py:660`）目前只生成 V1，且只解析纯 JSON。

## 决策

对 OpenCode MCP 配置采用**双格式支持**：

1. 读取/渲染/校验同时支持 V1（`mcp.<name>`）与 V2（`mcp.servers.<name>`，使用 `disabled` 而非 `enabled`）。
2. 增加 host 级策略 `mcp_format: "auto" | "v1" | "v2"`（默认 `"auto"`）。已有配置按结构自动识别；无配置的新项目默认当前官方 V2。
3. 兼容读取 JSONC（注释/尾逗号）。目标为纯 `.json` 时写回纯 JSON；若 `.jsonc` 含注释则 fail-closed 明确报错，在支持保留注释的编辑前不破坏性重写。
4. V1 继续支持既有仓库，直到未来显式做出弃用裁决；本版本不强制迁移。

实现与测试纳入已接受的 v0.2 加固批次；本 ADR 记录有约束力的决策，当前 README/PROTOCOL 仍如实标示每个提交已实现的内容。

## 后果

- 既有 V1 仓库无改动；新仓库与当前 OpenCode 文档一致；显式 host 策略消除自动识别歧义。
- 需在 Linux/macOS/Windows 上测试两套解析/渲染分支与 JSONC fixture。
- JSONC 注释保留暂不在范围内，但会安全失败而不是破坏用户文件。
- 不替代任何既有 ADR；它细化了 ADR-0003（`.agents/` 单一真源）对宿主格式演进的约定。

## 实现状态（2026-12-23）

已实现：OpenCode 配置支持 V1（`mcp.<name>`）与 V2（`mcp.servers.<name>`）渲染/识别；host 级 `mcp_format: "auto" | "v1" | "v2"`（默认 `auto`，已有 V1 结构保持 V1，无配置新项目默认 V2）；`read_opencode_config` 支持读取 JSONC 注释/尾逗号；`.jsonc` 目标含注释/尾逗号时拒绝重写（fail-closed），纯 JSON 内容的 `.jsonc` 可写；保留非 MCP 键，显式策略可转换格式。测试覆盖默认 V2、V1 保持、显式策略转换、纯 JSON `.jsonc`、注释 fail-closed 与非法策略校验（`tests/test_mcp_migration.py`、`tests/test_mcp.py`）。
