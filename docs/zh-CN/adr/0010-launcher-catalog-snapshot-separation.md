# ADR-0010：通用 Launcher 核心 + 生成的 Catalog 快照分离

- 状态：Accepted (2026-12-21，用户逐项裁决通过)
- 相关：[docs/zh-CN/adr/0009-offline-fail-closed-mcp-launcher.md](0009-offline-fail-closed-mcp-launcher.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)、[.agents/memorys/decisions.md](../../../.agents/memorys/decisions.md)

## 背景

`render_launchers()` 当前在 `init` 时把序列化后的内置 catalog（`packs/mcp/servers.json`）嵌入 `scripts/agents/mcp-launch.py`（`agents_kit/mcp.py:784-798`），而 `sync` 只生成 `.mcp.json` 与 `.opencode/opencode.json`（`agents_kit/services/sync.py:60-65`）。因此 catalog 更新不会传到已存在的 launcher，`check` 也只检查 launcher 文件是否存在。把 launcher 代码与 catalog 数据混在一个大脚本里，也让版本升级 diff 噪音大、审计和测试更困难。

## 决策

采用 **launcher 代码与 catalog 数据分离**，两者都作为生成层由 `sync` 管理：

1. 生成通用 launcher 核心（`scripts/agents/mcp-launch.py`）及 POSIX/Windows 包装（`.sh`/`.cmd`），不再内嵌 catalog。
2. 生成同目录 catalog 快照（如 `scripts/agents/mcp-catalog.json`），保存 kit catalog 解析到本仓库的内置默认/pin/provider 路径。
3. `sync` 幂等写入全部 launcher 生成资产；`check` 校验 launcher 代码/包装与 catalog 快照是否漂移（`.agents/mcp.json` 配置的自定义 launcher 路径归用户所有，只检查存在性）。
4. 运行时 launcher 读取同目录 catalog 快照、`.agents/mcp.json` 与仅运行期的 `.agents/mcp.local.json`；快照缺失/损坏时明确失败。
5. 迁移：`init` 生成的旧内嵌 catalog launcher 在下次 `sync` 时被替换；测试覆盖旧布局迁移和 drift 检测。

实现与测试纳入已接受的 v0.2 加固批次；当前 `init` 内嵌 launcher 在落地前保持不变。

## 后果

- catalog pin 更新产生小而清晰的数据 diff；launcher 模板变化产生独立代码 diff；两者都可 drift 校验且可复现。
- 多一个生成文件需要提交/审计，并由 launcher 按脚本所在目录可靠定位。
- 自定义 launcher 路径继续豁免自动生成，只做存在性校验。

## 实现状态（2026-12-22）

延后/尚未实现：`init` 仍把 catalog 嵌入 `scripts/agents/mcp-launch.py`；`sync` 不重新生成 launcher 代码/包装脚本或同级 `scripts/agents/mcp-catalog.json`，`check` 仅校验 launcher 存在性。仍记录在 `.agents/memorys/backlog.md`。
