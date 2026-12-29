# ADR-0031：MCP Launcher 默认允许联网拉取并提供显式离线开关

- 状态：Accepted（2026-12-22，owner 裁决 D-01 方案 A；修订 ADR-0009）
- 关联：[ADR-0009](0009-offline-fail-closed-mcp-launcher.md)、[ADR-0010](0010-launcher-catalog-snapshot-separation.md)、[ADR-0030](0030-audit-remediation-asset-and-path-hardening.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

ADR-0009 接受了“默认严格离线 fail-closed + 显式 fetch opt-in”，但实现仍使用 `npx --yes` 与 `pixi run`。审计标记了这一策略/实现不一致，owner 裁决 D-01 方案 A：默认允许联网拉取更利于开箱即用（新 `init` 默认启用 `local-codegraph` 与 `local-serena`，无需先手工安装包即可工作），同时离线/CI 需要显式断网开关。`check`/`status`/`doctor` 必须保持离线只读；`init`/`sync` 必须保持离线且只进行受 guard 保护的本地写入（不联网、不执行项目脚本）。

## 决策

1. **固定版本内置项默认允许拉取。** 内置 `npm`/`pixi` launcher 启动时默认允许拉取/安装固定版本的包或环境（`npx --yes <pkg>@<version>`、`pixi run -e <env> <task>`）。显式 `command` 覆盖仍归用户所有且保持不变；launcher 保持薄分发器，不做网关。
2. **显式离线控制。** `.agents/mcp.json` 支持可选布尔 `allow_fetch`（顶层与每服务器，默认 `true`）；运行期 `.agents/mcp.local.json` 可全局或按服务器覆盖；`AGENTS_KIT_MCP_OFFLINE=1`（也支持 `true`/`yes`/`on`）强制所有内置项离线。优先级：环境强制离线 > 本地服务器 > 本地全局 > 项目服务器 > 项目全局 > 默认 `true`。项目配置中的非布尔值校验失败（退出 2）。
3. **离线模式 fail-closed 且不联网。** 关闭 fetch 时，npm 服务器要求存在 `npm`，先用 `npm exec --offline --yes --package=<spec> -- node -e "process.exit(0)"` 预检本地缓存，再用 `npx --offline --yes <spec>` 与 `npm_config_offline=true` 启动；pixi 使用 `pixi run --as-is`（不安装/不改 lock）。缺少本地缓存/环境时退出 2 并给出安装/覆盖提示，不发起网络请求。`check`/`status`/`doctor` 保持严格离线只读；`init`/`sync` 保持离线且仅进行受 guard 保护的本地写入。
4. **透明但不报警。** `mcp list`/`mcp status` JSON 在每个 resolved server 暴露 `allow_fetch`，并暴露配置级 `allow_fetch`/`offline_forced`；人类可读行显示 `fetch=allowed|disabled`；`doctor --json`/文本新增信息性 `mcp_fetch` 检查；这些只报告模式，绝不下载。
5. **取代 ADR-0009 的默认值。** ADR-0009 由本 ADR 修订：离线 fail-closed 默认改为“默认允许 fetch + 显式离线关闭”；其安全意图（不做网关、清晰失败提示、只读命令不联网）保留。项目安全规则与 EN/zh 文档同步更新。
6. **测试。** 覆盖配置默认值、非法类型、顶层/每服务器/本地/环境优先级、`mcp list`/`doctor` 字段、launcher 默认 `npx --yes`、离线预检拒绝且不调用 `npx`、离线缓存成功 `npx --offline` 与 pixi `--as-is`。

## 后果

- 新 `init` 默认即可使用（有网络时 `local-codegraph`/`local-serena` 无需额外手工安装）；静态扫描器仍可能标记 `npx --yes`，因此离线/CI profile 设置 `allow_fetch: false` 或 `AGENTS_KIT_MCP_OFFLINE=1`。
- 离线主机/CI 可确定性禁止联网，本地缓存/环境缺失时明确失败。
- 只读命令（`check`/`status`/`doctor`）保持确定性/离线；`init`/`sync` 不联网、不执行项目脚本，只写受 guard 保护的本地配置/生成输出；联网/安装仅在 launcher 进程内且策略明确允许时发生。
- ADR-0009 更严格的默认 preflight 被延后/修订；不新增 CLI 子命令或 gateway。
