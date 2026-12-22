# 01 · 定义与定位

[English](../01-positioning.md) | 简体中文

## 一句话定义

**AgentsKit** 是仓库内的 Agent 治理单源工具包：用 `.agents/` 声明规则、技能、角色、MCP 与记忆模板，由 CLI 确定性地渲染到各 Agent 宿主配置，并用只读门禁保证不漂移。

## 命名

| 层面 | 名称 |
|---|---|
| 仓库 / PyPI 发行名 | `agents-kit` |
| Python 包 | `agents_kit` |
| CLI 命令 | `agents-kit` |
| 展示名 | AgentsKit |
| 仓库 URL | <https://gitee.com/chengxuewen/AgentsKit.git> |

不采用 `AgentOutrigger` 作为当前工具名：该名称对应的是先前提出的完整控制平面，已评估为过重；`AgentsServo` 又会误导为常驻服务。AgentsKit 更贴合“`.agents/` + 工具包”的实际形态。

## 背景与调研结论（2026-12）

只读调研覆盖：本地 Orca 工作区/插件/机器人，及 6 台已连接远端服务器的 7 个活跃仓库（ModuKit、OpenDIADS、PolyOrch、OmniLet、MSRCS、ms_rtc 主仓 + 3 个 worktree、MediaServo 子模块）。

关键事实：

1. **已有体系覆盖约 70% 设想**：各仓已有 `.agents/` 单源 + `sync/check/status` + pre-commit/CI 门禁 + 角色卡渲染 + MCP pin/launcher/校验 + 记忆模板/摘要门禁 + LSP 包装。
2. **重复而非空白**：同一套工具存在 6 份分叉实现，targets 路径与 schema（`targets[]` / `hosts[]`）、MCP 启动方式、目录约定各不相同。
3. **实际只用 OpenCode**：项目中没有项目级 `.claude/`、`.cursorrules`、`.codex/`；本机未安装 `claude`、`codex`、`cursor`；现有 `forbidden_paths` 明确禁止 `.claude/skills`、`.cursor/skills`。
4. **真实漂移**：`ms_rtc` 的 worktree `talk` 的 `.agents/memorys/status.md` 与主仓/auth/deck 不同；`deck` 缺 `.mcp.json`；MediaServo 记忆约 931 KB 随分支提交；`.serena/memories` 与 `.codegraph` 形成多套索引。
5. **Orca 不管项目级配置**：Orca 管 bot home 的 `AGENTS.md`/`CLAUDE.md`/skills 链接、agent hooks、工作区与任务；Orca MCP 注册几乎为空（仅一台主机有 `context7`，0 workspace 启用）。

因此结论是：**不立项完整 AgentOutrigger 控制平面；把既有 `.agents/` 工具链收敛为一个共享 Python CLI：AgentsKit。**

## 目标

- 新项目 `agents-kit init` 一条命令得到完整 `.agents/` 骨架与可运行配置。
- 技能/规则更新只维护一份来源，经 `upgrade`/`sync` 同步到所有已接入仓库。
- 统一 targets schema 与渲染/校验实现，替代 6 份复制脚本。
- 所有门禁在本地、CI、离线 SSH 主机结果一致。
- 与 Python 3.8+ 标准库兼容，零第三方依赖、离线可用。
- 为 dev 迭代提供显式覆盖机制，同时保证 CI/生产可复现。

## 非目标

- ❌ Agent 运行时或会话托管
- ❌ 内嵌记忆引擎/存储后端或捆绑 Basic Memory/ReMe 代码（仅通过 `targets.json.memory` 外部 MCP 后端接入，ADR-0027）
- ❌ SQLite 写锁、租约、inbox/accept、content_hash、JSONL 审计
- ❌ MCP 网关（mcphub/Argus）或策略拦截器
- ❌ LSP bridge / `lsp-cli` 包装
- ❌ 独立 TUI / WebUI / 静态导出 / daemon
- ❌ cdylib 插件扩展、跨主机迁移
- ❌ 自研 Claude Code / Cursor / Codex 多格式适配（未来按需交给 `rulesync` / `ruler`）
- ❌ 在消费仓库引入 `.outrigger/` 或第二套配置真源

## 边界原则

- **只做生成与校验**：不做运行、不做存储、不做网络代理。
- **宿主优先**：OpenCode + 项目 `.mcp.json`；其余 adapter 默认禁用或可选。
- **确定性**：同一输入输出逐字节一致；生成文件不写 kit 版本号。
- **只读门禁**：`check/status/doctor` 不写盘、不联网、不执行项目脚本。
- **显式升级**：只有已发布版本的 `upgrade` 能改 `kit.lock`；dev 模式永不写 lock。
