# 08 · 风险与决策

[English](../08-risks-decisions.md) | 简体中文

## 风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| Gitee 在部分内网/主机不可达 | 无法安装/升级 | 离线 wheel、`~/.cache/agents-kit` 缓存、可选 vendor；pre-commit 不自动联网 |
| Python 3.8 兼容回归 | 老 Ubuntu 主机运行失败 | CI 测试 3.8 + 3.12；禁止新语法；标准库 only |
| 目标格式漂移（OpenCode v1/v2、CodeBuddy、Qoder） | 渲染失效 | 只押注实际使用的宿主；adapter 独立可禁用；未来跨代理用 rulesync/ruler |
| 迁移期间双真源 | 漂移/回退 | 先只读对照、一次一仓、保留旧入口壳、验收后删旧脚本 |
| dev 覆盖误入 CI | 构建不可复现 | `AGENTS_KIT_FORBID_DEV=1`；dev 不写 lock；stderr 标识 |
| Basic Memory AGPL-3.0 | 法务/分发风险 | AGPL 义务由 Basic Memory 本身承担；它通过 `targets.json.memory` 作为默认外部 MCP 工具（隔离缓存工作区、只读 MCP 工具、用户自行安装；不捆绑、不 vendor、不 import/链接、不修改、不再分发、不自动安装）；独立进程使用不传染 MIT 核心（ADR-0026/ADR-0027） |
| 热记忆陈旧或投毒 | 错误决策或 prompt injection | 冷 Markdown 永远优先；缓存可丢弃/重建；检索记忆视为不可信数据；晋升需显式 review/check/sync；排除 secret/symlink/二进制（ADR-0026） |
| 多 worktree 记忆冲突 | 合并冲突/状态过期 | 使用显式 `.agents/workspace.json` 治理或在各 worktree 单独运行 `check`；计划中的生成层 `--worktrees` 检查为保留项（当前退出 2）；共享记忆只做小实验，不建锁/租约 |
| 模板升级覆盖项目自定义 | 丢失项目规则/技能 | lock 哈希三方合并 + 冲突报告；项目自定义保留 |
| 角色渲染跳过写工具限制 | 只读角色越权 | 迁移 ModuKit `agents-render.py` 权限 deny 能力并保留测试 |
| 英中文档翻译漂移 | 指引冲突 | 语言切换链接；文档检查清单；同一 PR 同步修改两份镜像 |

## 开放问题

1. ~~`.agents/knowledge`/记忆是否继续随分支提交（可审计证据）还是引入共享存储？~~ 已由 [ADR-0026](adr/0026-memory-architecture.md) 解决：冷 Markdown 继续作为 Git 跟踪的规范源；热缓存/外部引擎可选且可丢弃。
2. ~~是否将 `mcp-launch.sh` 纳入 kit 生成，还是只校验配置、启动器保留各仓？~~ 部分解决：`init` 生成内嵌 catalog 的 launcher 核心/包装，ADR-0009/ADR-0031 定义 fetch/离线行为；通用 launcher + 独立 catalog 快照（ADR-0010）与跨平台包装等价 warning（ADR-0011）仍延后。
3. 是否需要个人全局技能安装（Superpowers 式）作为独立命令，还是只做项目级？
4. Gitee Release 产物与内部镜像/缓存目录如何运维？是否需要 Gitee CI 自动发布？
5. 首个试点仓库选 OpenDIADS 还是 PolyOrch？以哪个仓的现有输出作为 golden 基线？
6. ~~许可证选择（内部使用 vs MIT 等）待所有者确认。~~ 已解决：由 [ADR-0023](adr/0023-mit-license-adoption.md) 采用个人 MIT License。
7. 后续除 `en`/`zh-CN` 外还需要哪些语言？

## 决策记录索引

| ADR | 决策 |
|---|---|
| [ADR-0001](adr/0001-narrow-scope-agents-kit.md) | 不立项完整 AgentOutrigger，收敛为 AgentsKit CLI |
| [ADR-0002](adr/0002-python-stdlib-cli.md) | 使用 Python 3.8+ 标准库实现 CLI，不做 Rust/TUI |
| [ADR-0003](adr/0003-keep-dot-agents-source-of-truth.md) | 保留 `.agents/` 为唯一真源，不引入 `.outrigger/` |
| [ADR-0004](adr/0004-distribution-and-dev-override.md) | 发布不可变产物 + dev 显式覆盖 + 禁止 CI dev |
| [ADR-0005](adr/0005-localization-default-english.md) | 本地化：默认英文，可切换简体中文 |
| [ADR-0006](adr/0006-commit-conventions-and-self-governance.md) | 提交规范由 hooks 强制 + 仓库自治理 `.agents/` |
| [ADR-0007](adr/0007-opencode-mcp-format-compatibility.md) | 同时支持 OpenCode MCP V1/V2 + `auto`/显式 profile + JSONC fail-closed |
| [ADR-0008](adr/0008-safe-mcp-migration-on-sync.md) | 首次 sync 遇未登记 MCP 条目 fail-closed + 显式导入；仅 `sync --force` 覆盖 |
| [ADR-0009](adr/0009-offline-fail-closed-mcp-launcher.md) | 默认离线 fail-closed launcher preflight；联网/安装行为需显式 opt-in |
| [ADR-0010](adr/0010-launcher-catalog-snapshot-separation.md) | 通用 launcher 核心 + 生成 catalog 快照，由 `sync`/`check` 管理与漂移校验 |
| [ADR-0011](adr/0011-cross-platform-launcher-semantic-consistency.md) | `check` 将 POSIX/Windows launcher 包装视为语义等价，异平台形态给非失败 warning 提示 `sync` |
| [ADR-0012](adr/0012-packaging-resource-embedding.md) | 保留顶层 `packs/`/`templates/` 编写源，构建时嵌入包资源，统一资源层 + 一致性测试 |
| [ADR-0013](adr/0013-explicit-cli-error-for-unimplemented-flags.md) | 保留 CLI 参数现均有真实行为与测试（`--nested`、`--staged`、`--worktrees`、`--with-hooks`、`-v/--verbose`）；不再有静默占位 |
| [ADR-0014](adr/0014-mcp-local-read-boundary-and-leak-scan.md) | `.agents/mcp.local.json` launcher 运行期读取 + `check` 只读泄漏扫描；其他命令不读取 |
| [ADR-0015](adr/0015-ci-authoritative-quality-gates.md) | CI 多 OS/Python 矩阵 + 提交范围 lint + staged 快照 pre-commit 已实现并作为最终权威；轻量标准库本地 hooks 可选；release 上传待实现 |
| [ADR-0016](adr/0016-self-governance-non-mcp-transition.md) | v0.2 手工 AGENTS markers + 轻量自治理校验；v0.3 完整非 MCP RenderPlan 渲染/drift |
| [ADR-0017](adr/0017-built-in-preset-library.md) | 精选内置预设库（规则/技能/专家/专家团/记忆模板），含来源署名与校验 |
| [ADR-0018](adr/0018-preset-expansion-phase-two.md) | 预设第二阶段：扩充核心技能/规则/角色/团队，增加元数据/profiles/可选命名空间与质量门禁 |
| [ADR-0019](adr/0019-packs-install-and-multihost-adapters.md) | `packs install` 源物化 + OpenCode/CodeBuddy/Qoder 适配器、投递方式与只读权限降级 |
| [ADR-0020](adr/0020-multi-workspace-manifest.md) | 显式多工作区 manifest、根聚合生成层、只读祖先记忆摘要与 fail-closed workspace 命令 |
| [ADR-0021](adr/0021-post-review-hardening.md) | 评审后加固：陈旧输出检测/`--prune`、OpenCode v2/CodeBuddy `.md` 宿主契约、symlink/写入边界、workspace 语义一致、pack 账本漂移、二进制/可执行资产、根 marker 生成、严格配置/frontmatter、JSON 错误、强制缓存校验 |
| [ADR-0022](adr/0022-adjudication-walkthrough-and-repo-audit-skills.md) | 新增 `adjudication-walkthrough` 治理技能（核心 45 技能）并在本仓库采用 `doc-audit`/`repo-audit`/`adjudication-walkthrough` |
| [ADR-0023](adr/0023-mit-license-adoption.md) | 采用个人 MIT License（`Copyright (c) 2026 chengxuewen`），更新包元数据/文档/声明 |
| [ADR-0024](adr/0024-self-hosting-pack-bootstrap.md) | 自举预设安装：`packs install --adopt` 显式本地覆盖账本 + 仓库 `.agents/kit.lock` |
| [ADR-0025](adr/0025-repo-audit-hardening.md) | 仓库审计加固：保守 prune、二进制/可执行 pack 物化、init 规则包物化、status pack 摘要、dry-run 文案 |
| [ADR-0026](adr/0026-memory-architecture.md) | 分层记忆架构：冷 Markdown 规范源、核心零记忆引擎、可选独立 FTS5 sidecar 与 staging 提案、外部 MCP 配方 |
| [ADR-0027](adr/0027-minimal-memory-backend-integration.md) | 最小记忆后端集成：`targets.json` memory 字段 + `init --memory` + `sync`/`check`、极短路由、默认 Basic Memory、可切换后端、无 memory 子命令树 |
| [ADR-0028](adr/0028-self-hosted-pack-freshness-and-declared-refresh.md) | 自举 pack 生命周期：新鲜度 warning、按声明刷新、`packs_health` 状态、覆盖上游差异、本地项目规则与原样 pack 副本 |
| [ADR-0029](adr/0029-single-source-preset-authoring-under-dot-agents.md) | `.agents/` 单源编写：`packs/` 不再重复内容，仅保留薄目录/模板；发布构建嵌入完整逻辑 `packs/` 树 |
| [ADR-0030](adr/0030-audit-remediation-asset-and-path-hardening.md) | 审计修复：精确 fail-closed 资产组装/sdist/权限、checkout 按索引映射、guard/lock containment、packs forbidden_paths、source_unavailable 健康度、sidecar stale-lock 回收 |
| [ADR-0031](adr/0031-mcp-launcher-default-fetch-with-offline-opt-out.md) | MCP launcher 默认允许固定 npm/pixi 内置项拉取；`allow_fetch` 配置 + `AGENTS_KIT_MCP_OFFLINE` 离线关闭；fetch 可见性与离线预检 |
| [ADR-0032](adr/0032-solo-product-delivery-workflow-presets.md) | 单人完整产品交付流程：增强 6 个规范技能、映射别名、在 skill-router/feature-delivery-team 路由六阶段，新增 `product-delivery` profile |
| [ADR-0033](adr/0033-anti-ai-template-visual-design-workflow.md) | 反 AI 同质化视觉设计闭环：探索/定义/交付、只看截图打分的 `design-reviewer` 角色、人主导审美与删减式打磨 |
| [ADR-0034](adr/0034-mattpocock-skills-engineering-disciplines-port.md) | 移植 mattpocock/skills 工程纪律到现有技能，新增 `codebase-design` 与 `prototype`；grilling、紧凑调试回路、双轴评审、writing-for-agents |
| [ADR-0035](adr/0035-external-ecosystem-scan-workflow.md) | 外部生态扫描：确定性报告脚本 + watchlist + 包装脚本、`ecosystem-scan` skill 工作流、外部定期调度，不新增核心网络/CLI/daemon |
| [ADR-0036](adr/0036-ecosystem-scan-adoption-batch-1.md) | 生态扫描采纳批次 1：将低风险 MIT 概念合并进现有技能，拒绝高风险/非宽松许可/工具专属项 |
| [ADR-0037](adr/0037-layered-workflow-entry-skills.md) | 分层工作流入口技能：8 个薄工作流入口 + 48 个专项技能、requires/依赖闭包、根索引与 CLI 帮助优先工作流 |
| [ADR-0038](adr/0038-docs-and-cli-help-ia.md) | 文档信息架构（Diátaxis/简洁 README/参考拆分）与 CLI 帮助契约（示例、占位标注、精简参数、`-V`、文档/风格门禁） |
| [ADR-0039](adr/0039-upgrade-plan-and-3way-contract.md) | 显式升级契约：运行产物版本断言、哈希三方规划、严格 fail-closed 写入（冲突零写入）、显式 `--write-rejects` `.rej`、已映射 `lock.files` 模板目标（未知路径 fail-closed）；非 dev `packs install` 记录匹配模板；事务备份回滚 |
| [ADR-0040](adr/0040-workspace-init-and-adopt.md) | 工作区引导：仅根成员 `workspace init`；默认只读的 `workspace adopt` 发现嵌套真实 `.agents/` 成员、确定 id/父级、默认全继承、不覆盖也不写子成员树 |
| [ADR-0041](adr/0041-workspace-memory-promotion.md) | 显式工作区记忆 promote：默认规划的 `workspace promote-memory`、幂等 merge/copy 与冲突 fail-closed、带 guard 事务仅写目标记忆；默认摘要保持只读 |
| [ADR-0042](adr/0042-workspace-upgrade-and-lock-ledger.md) | 工作区锁账本与混版本/漂移风险：根 `.agents/workspace.lock` 快照、`workspace check` 成员账本校验、显式原子 `workspace upgrade`（阻塞成员 fail-closed、共享事务回滚、`.rej` 候选） |
| [ADR-0043](adr/0043-durable-transaction-journal.md) | 持久化崩溃恢复：写入前建立仓库内 fsync 事务日志与 active/committed 清单，`recover [--write]` 校验恢复/清理，`check` 只读报告待恢复/无效日志，损坏日志 fail-closed |
