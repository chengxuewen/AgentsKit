# Architecture Decision Records

[English](../../adr/README.md) | 简体中文

| ADR | 状态 | 决策 |
|---|---|---|
| [0001](0001-narrow-scope-agents-kit.md) | Accepted | 不立项完整 AgentOutrigger，收敛为 AgentsKit CLI |
| [0002](0002-python-stdlib-cli.md) | Accepted | 使用 Python 3.8+ 标准库实现 CLI，不做 Rust/TUI |
| [0003](0003-keep-dot-agents-source-of-truth.md) | Accepted | 保留 `.agents/` 为唯一真源，不引入 `.outrigger/` |
| [0004](0004-distribution-and-dev-override.md) | Accepted | 发布不可变产物 + dev 显式覆盖 + 禁止 CI dev |
| [0005](0005-localization-default-english.md) | Accepted | 本地化：默认英文，可切换简体中文 |
| [0006](0006-commit-conventions-and-self-governance.md) | Accepted | 提交规范由 hooks 强制 + 仓库自治理 `.agents/` |
| [0007](0007-opencode-mcp-format-compatibility.md) | Accepted（已实现） | 同时支持 OpenCode MCP V1/V2 + `auto`/显式 profile + JSONC fail-closed |
| [0008](0008-safe-mcp-migration-on-sync.md) | Accepted（已实现） | 首次 sync 遇未登记 MCP 条目 fail-closed + 显式导入；仅 `sync --force` 覆盖 |
| [0009](0009-offline-fail-closed-mcp-launcher.md) | Accepted（已由 ADR-0031 修订/实现） | 默认离线 fail-closed launcher preflight；联网/安装行为需显式 opt-in（默认值由 ADR-0031 改为默认 fetch + 离线关闭） |
| [0010](0010-launcher-catalog-snapshot-separation.md) | Accepted（实现延后） | 通用 launcher 核心 + 生成 catalog 快照，由 `sync`/`check` 管理与漂移校验 |
| [0011](0011-cross-platform-launcher-semantic-consistency.md) | Accepted（实现延后） | `check` 将 POSIX/Windows launcher 包装视为语义等价，异平台形态给非失败 warning 提示 `sync` |
| [0012](0012-packaging-resource-embedding.md) | Accepted | 保留顶层 `packs/`/`templates/` 编写源，构建时嵌入包资源，统一资源层 + 一致性测试 |
| [0013](0013-explicit-cli-error-for-unimplemented-flags.md) | Accepted（已实现） | 保留 CLI 参数现均有真实行为与测试（`--nested`、`--staged`、`--worktrees`、`--with-hooks`、`-v/--verbose`）；不再有静默占位 |
| [0014](0014-mcp-local-read-boundary-and-leak-scan.md) | Accepted（已实现） | `.agents/mcp.local.json` launcher 运行期读取 + `check` 只读泄漏扫描；其他命令不读取 |
| [0015](0015-ci-authoritative-quality-gates.md) | Accepted（部分实现） | CI 多 OS/Python 矩阵 + 提交范围 lint + staged 快照 pre-commit 已实现并作为最终权威；轻量标准库本地 hooks 可选；release 上传待实现 |
| [0016](0016-self-governance-non-mcp-transition.md) | Accepted | v0.2 手工 AGENTS markers + 轻量自治理校验；v0.3 完整非 MCP RenderPlan 渲染/drift |
| [0017](0017-built-in-preset-library.md) | Accepted | 精选内置预设库：分层规则、流程/工程/治理技能、专家角色、声明式专家团、记忆模板、来源署名与校验 |
| [0018](0018-preset-expansion-phase-two.md) | Accepted | 预设第二阶段：新增 12 技能、规则/语言包扩充、角色输出/停止契约、团队元数据与 3 团队、index/profiles、可选命名空间与质量门禁 |
| [0019](0019-packs-install-and-multihost-adapters.md) | Accepted | `packs install` 源物化与 lock/冲突策略；`sync`/`check` 默认渲染 OpenCode/CodeBuddy/Qoder 适配、投递方式与只读权限降级 |
| [0020](0020-multi-workspace-manifest.md) | Accepted | 显式 `.agents/workspace.json` 集中 manifest；根拥有聚合生成层；本地优先、祖先只读记忆摘要、fail-closed workspace 命令 |
| [0021](0021-post-review-hardening.md) | Accepted（非 owner 项；LICENSE 已由 ADR-0023 采用 MIT） | 评审后加固：陈旧输出检测/`--prune`、宿主契约（OpenCode v2/CodeBuddy `.md` paths）、symlink/写入边界、workspace 语义一致、pack 账本漂移、二进制/可执行资产、AGENTS marker 生成、严格配置/frontmatter、JSON 错误、缓存校验 |
| [0022](0022-adjudication-walkthrough-and-repo-audit-skills.md) | Accepted（owner 指示） | 新增 `adjudication-walkthrough` 治理技能（核心 45 技能）并在本仓库采用 `doc-audit`/`repo-audit`/`adjudication-walkthrough` |
| [0023](0023-mit-license-adoption.md) | Accepted（所有者裁决） | 采用个人 MIT License（`Copyright (c) 2026 chengxuewen`），更新包元数据/文档/声明 |
| [0024](0024-self-hosting-pack-bootstrap.md) | Accepted（owner 指示；已由 ADR-0028 修订） | 自举预设安装：`packs install --adopt` 记录显式本地覆盖、安装缺失 pack 文件，仓库跟踪 `.agents/kit.lock` |
| [0025](0025-repo-audit-hardening.md) | Accepted（owner 指示） | 仓库审计加固：保守 prune、二进制/可执行 pack 物化、init 规则包物化、status pack 摘要、dry-run 文案 |
| [0026](0026-memory-architecture.md) | Accepted（owner 逐项裁决；已由 ADR-0027 修订） | 分层记忆：冷 Markdown 为规范源、核心零记忆引擎、可选独立 FTS5 sidecar 与 staging 提案、外部 MCP 配方 |
| [0027](0027-minimal-memory-backend-integration.md) | Accepted（owner 指示；修订 ADR-0026；已由 ADR-0045 修订） | 最小记忆后端集成：`targets.json` memory 后端、`init --memory`、派生 MCP 条目 + 极短路由、默认 Basic Memory、配置 + sync 切换、无 memory 子命令树 |
| [0028](0028-self-hosted-pack-freshness-and-declared-refresh.md) | Accepted（owner 指示；修订 ADR-0024；已由 ADR-0029 修订） | 自举 pack 生命周期：`PACK_SOURCE_UPDATED` 新鲜度 warning、`packs install --declared`、只读 `status.lock.packs_health`、`--dry-run --diff` 覆盖上游差异、`rules/agentskit/` 本地项目规则且零覆盖 |
| [0029](0029-single-source-preset-authoring-under-dot-agents.md) | Accepted（owner 指示；修订 ADR-0028） | 单源预设编写：`.agents/` 保存全部规则/技能/角色/专家团内容（含完整内置能力 profile）；`packs/` 为薄目录/profiles/模板/元数据；发布构建从 `.agents/` 组装逻辑嵌入 `packs/` 资产 |
| [0030](0030-audit-remediation-asset-and-path-hardening.md) | Accepted（owner 指示；审计修复） | 资产完整性 + 路径边界加固：技能资产递归/fail-closed 组装/sdist 资产/权限一致、checkout 按索引映射、guard/lock/link 边界、packs 遵循 forbidden_paths、`source_unavailable` 健康度、sidecar stale-lock 回收 |
| [0031](0031-mcp-launcher-default-fetch-with-offline-opt-out.md) | Accepted（owner 裁决 D-01 方案 A；修订 ADR-0009） | MCP launcher 默认允许固定 npm/pixi 内置项拉取，提供 `allow_fetch` 配置 + `AGENTS_KIT_MCP_OFFLINE` 离线关闭、`fetch=allowed/disabled` 可见性与离线预检 |
| [0032](0032-solo-product-delivery-workflow-presets.md) | Accepted（owner 需求驱动的预设完善；扩展 ADR-0018 profiles） | 单人完整产品交付流程：增强 6 个规范技能、记录别名、在 skill-router/feature-delivery-team 路由六阶段，并新增 `product-delivery` profile |
| [0033](0033-anti-ai-template-visual-design-workflow.md) | Accepted（owner 需求驱动的预设完善；扩展 ADR-0032） | 反 AI 同质化视觉设计闭环：frontend-design/web 规则/ui-design-team 的探索/定义/交付、只看截图打分的 `design-reviewer` 角色、人主导审美与删减式打磨 |
| [0034](0034-mattpocock-skills-engineering-disciplines-port.md) | Accepted（owner 需求驱动的调研；来源 commit 6634aff） | 将 mattpocock/skills 工程纪律移植到现有技能，新增 `codebase-design` 与 `prototype`；grilling/调试回路/双轴评审/writing-for-agents；48 技能 |
| [0035](0035-external-ecosystem-scan-workflow.md) | Accepted（owner 需求驱动的定期自我完善功能） | 外部生态扫描：确定性标准库报告脚本 + watchlist + 包装脚本；`ecosystem-scan` skill 工作流；不新增核心 CLI/daemon/网络；外部定期调度 |
| [0036](0036-ecosystem-scan-adoption-batch-1.md) | Accepted（owner 批准采纳扫描结果：“采纳。ok”） | 将低风险 MIT 概念合并进现有技能（证据路径、step-back、反锚定、诊断证据标准、文档站模型、隔离产物发布 smoke、保真度/估算、问卷/re-pitch、简化范围）；拒绝 oh-my-openagent/高风险/工具专属项 |
| [0037](0037-layered-workflow-entry-skills.md) | Accepted（owner 批准分层混合模型） | 分层工作流入口技能：8 个薄 `tier: workflow` 入口按需编排 48 个专项技能；`requires` 元数据 + index 镜像 + pack/profile 闭包；根索引与 CLI 帮助优先工作流；56 技能 |
| [0038](0038-docs-and-cli-help-ia.md) | Accepted（自审后续） | 按 Diátaxis 划分文档角色与简洁 README；详细 CLI/配置/流程参考拆分；CLI 帮助契约（精简子命令全局参数、示例、退出码、占位标注与 `-V`）；文档链接/锚点/镜像/风格门禁 |
| [0039](0039-upgrade-plan-and-3way-contract.md) | Accepted（规划 + 写入/rejects + 已映射/已记录 `lock.files` 模板已实现） | 显式升级契约：运行产物版本断言、只读哈希三方规划、严格 fail-closed 写入（冲突零写入）、显式 `--write-rejects` `.rej` 候选、dev 护栏；已知 `lock.files` 模板目标已映射并由非 dev `packs install` 记录（未知路径 fail-closed；未匹配模板保持不受管理）；可捕获写入失败时事务备份回滚 |
| [0040](0040-workspace-init-and-adopt.md) | Accepted（ADR-0020 后续） | 工作区引导：仅根成员 `workspace init`；默认只读的发现式 `workspace adopt` 仅写入 `.agents/workspace.json`，为嵌套真实 `.agents/` 成员生成确定 id/父级/默认全继承，跳过 symlink 源，不覆盖已有 manifest |
| [0041](0041-workspace-memory-promotion.md) | Accepted（ADR-0020 后续） | 显式 `workspace promote-memory --from --to --files [--mode merge\|copy] [--force] [--write]`：默认规划、幂等 merge/copy、冲突 fail-closed、带 guard 事务写目标成员记忆；默认工作区摘要保持只读 |
| [0042](0042-workspace-upgrade-and-lock-ledger.md) | Accepted（ADR-0020/0039/0041 后续） | `workspace lock` 根 `.agents/workspace.lock` 快照；`workspace check` 成员 lock/pack 漂移与账本 stale/drift 检查；跨已初始化成员原子 `workspace upgrade`（事务回滚、带工作区前缀 `.rej` 候选） |
| [0043](0043-durable-transaction-journal.md) | Accepted（ADR-0039/0042 后续） | `.cache/agents-kit/transaction/` 仓库内持久化事务日志（fsync 备份 + active/committed 清单、首次修改前快照）；`recover [--write] [--json]` 校验规划/恢复/清理与损坏 fail-closed；`check`/workspace check 报告待恢复/无效日志；已捕获回滚与回滚不完整保留 |
| [0044](0044-maintenance-mode-scope-governance.md) | Accepted（Phase 2 范围治理） | workspace/事务日志/ecosystem-scan/upgrade 编排进入维护模式；不滑向 daemon/租约/控制平面；宿主扩展走桥接指引；预设定期裁剪；签名/provenance 与远程 packs 为 owner 决策 |
| [0045](0045-memory-mcp-server-naming.md) | Accepted（owner 指示；修订 ADR-0027） | 带后端描述语义的默认 memory MCP 服务器名 `local-memory-<backend>`（`local-memory-basic-memory`、`local-memory-reme`、`local-memory-sqlite-fts5`）；保留显式 `mcp_server` 覆盖；sync 重命名派生服务器并清理旧版 `memory` |
| [0046](0046-mcp-guidance-and-usage-audit.md) | Accepted（计划裁决；2026-12-29 已实现；host e2e 已接受；rollout 基线已采集，trial 待完成） | MCP 指引 router 第三 marker `agents-mcp`、确定性 eligibility/stamp、独立只读 SQLite 使用审计与隐私/快照契约及隔离宿主 e2e 签核；核心门禁不读取宿主会话、不新增 daemon/网关 |
| [0050](0050-root-document-ownership-and-budget.md) | Accepted（2026-12-29；实现进行中） | 可选 `root_docs` 所有权/自定义 marker/预算与紧凑技能摘要/指针式记忆摘要；缺省配置保持现有输出；不新增引擎/命令树 |
| [0051](0051-role-field-capability-and-loss-policy.md) | Accepted（2026-12-29；实现进行中） | 按宿主角色字段能力元数据与可选 `role_fields.policy`（默认 `warn`/`preserve`/`strict`/`off`）用于丢字段诊断/保留 |
| [0052](0052-optional-structured-memory-lint.md) | Accepted（2026-12-29；实现进行中） | 可选结构化记忆模板（`history-archive`）与 `memory_lint` profile 检查（ID、分块/索引、引用、大小、证据、摘要），不引入引擎/daemon |
| [0053](0053-optional-skill-trigger-and-reference-lint.md) | Accepted（2026-12-29；实现进行中） | 可选 `skill_lint` strict profile 与触发矩阵检查（frontmatter 转义、`@file`/`/skill`/本地链接路径、owner/unrouted 级别） |
| [0054](0054-optional-rule-reference-and-mcp-lock.md) | Accepted（2026-12-29；实现进行中） | 可选 `rule_lint` strict profile：引用/路径检查与宿主感知挂载规则/MCP 路由锁 |
| [0055](0055-optional-governance-lint-and-templates.md) | Accepted（2026-12-29；实现进行中） | 可选 `governance_lint` strict 检查（角色/团队结构、验收、生成文件跟踪）与可复制治理模板 |
| [0056](0056-optional-memory-mcp-command-override.md) | Accepted（2026-12-30；实现进行中） | 生成 memory MCP 条目的可选 `memory.command` argv 覆盖（支持项目级 pixi/launcher；默认不变） |
| [0057](0057-mcp-usage-cli-and-cache-integrity.md) | Accepted（2026-12-30；实现进行中） | `mcp usage` 只读一次性/watch CLI（基于缓存使用报告），缓存/stamp 完整性、私有校验副本、子进程/环境/watch 加固与源码同步错误/警告码；Windows watch fail-closed |
| [0058](0058-proactive-memory-mcp-guidance-and-descriptor.md) | Accepted（2026-12-30；计划裁决） | 主动只读记忆 MCP 指引 + 直接写规范文件（basic-memory 范围）、递归 `.agents/memorys/**/*.md` 镜像、安静/仅本地 basic-memory 环境开关、纯描述符 API 与精确 `basic-memory == 1.1.0` 11 工具白名单、`sync` 后显式 `memory-index` 刷新、FastEmbed 缓存/离线说明 |
新增 ADR 使用 `NNNN-title.md`，包含：状态、背景、决策、后果。
