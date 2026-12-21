# 03 · 功能模块与范围

[English](../03-features.md) | 简体中文

## 功能全景

| 模块 | 职责 | MVP | 后续 |
|---|---|---|---|
| 模板包（packs） | 精选内置预设：22 个通用规则 + 16 个语言/领域规则包（105 个规则文件）、44 个技能、26 个带输出/停止契约的专家角色、10 个带停止/交接元数据的声明式专家团、5 个记忆模板、`index.json`、5 个 profiles、optional 命名空间策略、MCP pin 目录与默认 targets（见 [packs/README.md](../../packs/README.md)）；`packs install` 可把 profile/pack 物化到 `.agents/` 并维护冲突安全账本 | ✅ | pack 独立版本/pack 升级/optional 与领域包内容 |
| 脚手架 | `init` 生成项目 `.agents/`、根文档、宿主基础配置、hooks 建议 | ✅ | 更多语言包 |
| 迁移 | `adopt --check/--write` 识别旧 targets 路径与 schema | ✅ | 旧脚本清理建议 |
| 多工作区 | 显式 `.agents/workspace.json` manifest（`members/parent/inherit`）、fail-closed 校验、根拥有的聚合生成层、本地记忆 + 只读祖先摘要、`workspace list/validate/check/sync` | ✅ | 共享记忆 promote、工作区级 upgrade/lock |
| 渲染引擎 | `.agents/` → 各宿主 Generated Layer，幂等确定性 | ✅ | 更多 adapter |
| 宿主适配 | `opencode`（原生 skills + 渲染 agents）、`project`（`.mcp.json`）、`codebuddy`（rules `.mdc`/skills/agents）、`qoder`（rules/skills/agents）；可配置 `delivery`（`native|copy|symlink`） | ✅ | Claude/Cursor/Codex 交给 rulesync/ruler；根 AGENTS markers |
| 门禁 | drift、skills、rules、memory、mcp、nested | ✅ | `--strict`、报告格式扩展 |
| 状态/诊断 | `status --json`、`doctor` | ✅ | Orca 只读面板消费 |
| 升级 | `upgrade --to VERSION`，lock 哈希三方合并、冲突报告 | ✅ 基础 | 选择性 pack 升级 |
| Git 集成 | `check --staged`、`--worktrees`、子模块 P-mode | ✅ | — |
| 分发/覆盖 | 版本产物、缓存、离线 wheel/vendor、dev 覆盖、`FORBID_DEV` | ✅ | `dev-remote.sh`、自动发布 |
| MCP 生命周期 | schema 2 内置目录（4 项）、`.agents/mcp.json` schema 2 选择/覆盖/自定义条目、`mcp list/status/enable/disable`、`init --mcp`、launcher 分发、`.mcp.json` + opencode `mcp` 渲染、`mcp` 门禁；兼容读取与迁移旧 schema 1 | ✅ | 参考 MSRCS `mcp-cli` 的 setup/sync/index；更丰富探测 |
| 记忆 | 仅模板 + 编号/所有权/配额/摘要门禁 | ✅ | 共享 `.agent-memory` 小实验（独立评估） |
| TUI/WebUI | 无 | ❌ | 可选 Orca 只读面板 |
| MCP 网关/LSP bridge/存储引擎/锁/租约 | 无 | ❌ | 不计划 |

---

## MVP 必须交付

1. `agents-kit init --languages ... --hosts opencode,project [--mcp ...]`：生成 MCP 完整骨架，Python 3.8+ 可运行（显式 4 项 + 跨平台 launcher 核心 `scripts/agents/mcp-launch.py` 及 `.sh`/`.cmd` 包装）。
2. `agents-kit sync`：渲染 MCP `.mcp.json` 与 OpenCode `mcp`（保留非 MCP 键）以及启用宿主 adapter 输出（OpenCode agents、CodeBuddy rules/skills/agents、Qoder rules/skills/agents），执行只读权限降级；幂等。
2a. `agents-kit packs install`：从内嵌 `packs/` 物化所选 profile/pack id 到 `.agents/`，更新 `targets.json.packs` 与 `kit.lock` pack 账本，冲突安全。
3. `agents-kit check`：只读校验生成层漂移、技能/规则/记忆/MCP 基础规则；退出码 0/1/2。
3a. `agents-kit mcp list/status/enable/disable`：只读查看 catalog/选择/依赖/一致性，以及仅改配置的启停。
4. `agents-kit status --json`、`doctor`。
5. 统一 `.agents/targets.json` schema 3 与 `.agents/kit.lock`。
6. `agents-kit adopt --check` 识别 4 种旧 targets 路径与 `targets[]`/`hosts[]`。
7. 分发与覆盖协议：dev 覆盖环境变量、`FORBID_DEV` 拒绝、缓存解析骨架、发布构建脚本。
8. 测试：标准库 unittest；至少一个 fixture 覆盖 P-mode 与生成漂移拒绝。

## 后续按需

- 根 AGENTS marker 渲染；按需接入 `claude`/`cursor`/`codex` adapter。
- `upgrade` 三方合并与 `.rej` 输出。
- `check --staged` 基于 git 索引快照；`--worktrees`；`--nested` 报告。
- MCP pin/launcher 探测与 setup 扩展（参考 MSRCS `scripts/gate-mcp.py`、`scripts/mcp-cli.py`），kit 不做 MCP 网关或自动安装。
- 个人全局技能安装（Superpowers 式 `agents-kit user install`，可选）。
- Orca 插件只读状态面板（读取 `status --json`）。

## 明确放弃 / 不计划

- Rust 重写（保留为未来可选，若需单二进制分发再评估）。
- Ratatui TUI、WebUI、静态导出、daemon。
- Basic Memory 适配器、OKF/MIF/UMP/OMP 标准、SQLite 写锁、租约、inbox/accept、content_hash、JSONL 审计。
- MCP 网关（mcphub/Argus）、LSP bridge、lsp-cli。
- 自研 Claude Code / Cursor / Codex 适配器（实际未使用；且现有仓库 `forbidden_paths` 禁止 `.claude/skills`、`.cursor/skills`）。
- cdylib 插件扩展、跨主机迁移。
