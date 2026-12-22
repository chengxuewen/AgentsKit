# ADR-0009：默认离线 Fail-Closed 的 MCP Launcher 与显式联网开关

- 状态：Accepted (2026-12-21，用户逐项裁决通过；已由 ADR-0031 修订)
- 相关：[docs/zh-CN/adr/0007-opencode-mcp-format-compatibility.md](0007-opencode-mcp-format-compatibility.md)、[docs/zh-CN/adr/0008-safe-mcp-migration-on-sync.md](0008-safe-mcp-migration-on-sync.md)、[docs/zh-CN/adr/0031-mcp-launcher-default-fetch-with-offline-opt-out.md](0031-mcp-launcher-default-fetch-with-offline-opt-out.md)、[.agents/memorys/decisions.md](../../../.agents/memorys/decisions.md)

## 背景

内置 MCP launcher 目前对 npm 服务器调用 `npx --yes pkg@version`、对 Serena 调用 `pixi run -e serena mcp-serena`。npm 的 `npx --yes` 会把缺失包安装到 npm 缓存且不提示；`pixi run` 在未限制时会修改环境。这与 AgentsKit“不联网 / 不自动安装”的承诺冲突，也让离线/CI 行为不可预测。社区示例（OpenCode 文档）普遍使用 `npx -y`，因此不能直接砍掉便利性而不给迁移路径。

## 决策

采用 **默认严格离线 fail-closed + 显式 opt-in**：

1. launcher 启动内置服务器前做 preflight：检查必需可执行文件、本地包/环境是否存在；缺失时以 exit 2 明确失败并给出安装/覆盖命令提示，不隐式下载或安装。
2. 只有通过项目/服务器配置显式 opt-in（如 `allow_fetch: true` 或等价字段），或用户自己提供显式 `command`/`args` 时，才允许 `npx` 拉包、`pixi` 准备环境等可能联网/改环境的行为。
3. 文档与 `mcp list`/`doctor` 依赖探测如实描述契约：默认离线，opt-in 行为由用户显式授权。
4. 显式 `command`/`args` 覆盖继续归用户所有，按用户配置执行。

实现与测试纳入已接受的 v0.2 加固批次；当前 launcher 行为在落地前保持不变。

## 后果

- 离线/内网/CI 环境可预测地失败并给出清晰提示，不会挂起或偷偷修改缓存/环境。
- 通过显式 opt-in 配置保留上手便利，而不是隐藏联网行为。
- 需要跨平台 preflight 逻辑与测试（npm 本地/缓存可用性、pixi 环境检测、node/pixi 存在性），并为误报预留显式覆盖逃生口。

## 实现更新（2026-12-22）

严格离线默认策略已由 ADR-0031 修订并实现：固定的 npm/pixi 内置项默认允许拉取；`allow_fetch: false` 或 `AGENTS_KIT_MCP_OFFLINE=1` 时执行离线预检/`npx --offline`/`pixi --as-is`，缺失缓存/环境退出 2。测试覆盖默认拉取与离线路径。
