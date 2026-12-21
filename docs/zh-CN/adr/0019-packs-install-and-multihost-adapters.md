# ADR-0019：预设包安装与多宿主适配渲染

- 状态：Accepted（2026-12-21，用户逐项裁决）；宿主输出格式/pack 安全由 [ADR-0021](0021-post-review-hardening.md) 更新
- 关联：[ADR-0016](0016-self-governance-non-mcp-transition.md)、[ADR-0017](0017-built-in-preset-library.md)、[ADR-0018](0018-preset-expansion-phase-two.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

此前消费方只能手动从 `packs/` 复制技能/规则/角色/团队/记忆模板到 `.agents/`，`sync` 只渲染 MCP 层，OpenCode/CodeBuddy/Qoder 的 agent adapter 仅为骨架。现有工作区 CLI（尤其 `ms_rtc` 的 `agents sync`）同时承担技能安装与多 agent 宿主适配，因此 AgentsKit 需要一等 CLI 能力完成源物化与宿主渲染，同时不破坏单源与 guard 约束。

## 决策

1. **源安装与生成层 sync 分离**：新增 `agents-kit packs install <profile|pack-id...>`，根据内嵌 `packs/index.json` 条目或命名 profile 将所选预设物化到 `<repo>/.agents/`，支持 `--only rules,skills,agents,teams,memorys`、`--dry-run`、`--diff`、`--force`。`sync` 仍只写生成层，绝不写 `.agents/`。
2. **冲突安全与所有权账本**：相同文件幂等；哈希等于上一版 lock 记录的已管理文件可安全更新；不同/来源不明文件默认保留并报冲突（退出 1，fail-closed 且本次不写入任何文件），除非 `--force`。已安装 pack id 去重追加到 `.agents/targets.json` 的 `packs`；`.agents/kit.lock` 增加可选 `packs` 账本（`selected[]` 与逐路径 `{sha256, pack}`）。Dev 模式仍永不修改 `kit.lock`；只安装文件/targets 并打印警告。
3. **Profile 必须引用闭合**：内置 profile 自动包含角色/团队引用的传递技能与团队引用的角色，因此安装任意内置 profile 后无需手工补文件即可通过 skills 门禁。
4. **实现 OpenCode、CodeBuddy、Qoder adapter**：`sync` 默认渲染启用宿主的全部已声明 surface，`check` 校验 adapter 漂移：
   - OpenCode：原生读取 `.agents/skills`，agents 渲染到 `.opencode/agents`，`instructions[]` 归宿主所有并保留，声明 rules 时渲染。
   - CodeBuddy：rules 转 `.codebuddy/rules/**/*.mdc`（`description`/`globs`/`alwaysApply` frontmatter），skills 复制到 `.codebuddy/skills`，agents 渲染到 `.codebuddy/agents`。
   - Qoder：rules 复制到 `.qoder/rules`、skills 复制到 `.qoder/skills`、agents 渲染到 `.qoder/agents`。
   宿主路径可在 `targets.json` 配置；`claude`/`cursor`/`codex` 仍禁用。
5. **可配置投递方式**：宿主支持 `delivery`（`native|copy|symlink`），默认 OpenCode skills=native、其余生成资产=copy。symlink 为显式 opt-in 并配套 guard；agents（权限降级需渲染文件）与 CodeBuddy rules（`.mdc` 转换需生成内容）拒绝 symlink。
6. **统一安全角色权限降级**：`read_only: true` 时去除写/执行工具并附加宿主 `permission` deny 字段（`opencode`: edit/write/bash；`codebuddy`/`qoder`: edit/write/shell/bash），保留角色正文/输出/停止契约。生成角色卡与规则在 frontmatter 后（纯规则在顶部）携带稳定头，不写 kit 版本。
7. **P-mode 兼容**：adapter 源相对 `--source` 解析、输出相对 `--target-root` 解析，子模块源不被修改；父宿主生成层可渲染并做漂移校验。

## 后果

- 消费方可由精选 profile 或单个 pack 初始化 `.agents/`，并通过 `packs install -> sync -> check` 一步完成 OpenCode/CodeBuddy/Qoder 适配。
- 现有 `sync`/`check` 契约保持确定、幂等；`check` 在 `drift` 门禁中报告 `ADAPTER_*` findings，`check`/`sync` JSON 暴露未支持 surface/未知宿主警告。
- 内置 profile 因引用闭合而扩大（minimal 43、frontend 49、backend-security 68）；`standard`/`full` 不变。
- symlink 投递以 POSIX 为主；Windows 可使用默认 copy 模式。
- 后续仍待做：已安装 pack 的 `upgrade`/三方合并、公共 release 上传；多工作区层级已在 ADR-0020 落地，根 AGENTS marker 渲染与宿主契约更新已在 ADR-0021 落地。
