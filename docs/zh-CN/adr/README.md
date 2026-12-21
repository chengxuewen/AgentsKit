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
| [0007](0007-opencode-mcp-format-compatibility.md) | Accepted | 同时支持 OpenCode MCP V1/V2 + `auto`/显式 profile + JSONC fail-closed |
| [0008](0008-safe-mcp-migration-on-sync.md) | Accepted | 首次 sync 遇未登记 MCP 条目 fail-closed + 显式导入；仅 `sync --force` 覆盖 |
| [0009](0009-offline-fail-closed-mcp-launcher.md) | Accepted | 默认离线 fail-closed launcher preflight；联网/安装行为需显式 opt-in |
| [0010](0010-launcher-catalog-snapshot-separation.md) | Accepted | 通用 launcher 核心 + 生成 catalog 快照，由 `sync`/`check` 管理与漂移校验 |
| [0011](0011-cross-platform-launcher-semantic-consistency.md) | Accepted | `check` 将 POSIX/Windows launcher 包装视为语义等价，异平台形态给非失败 warning 提示 `sync` |
| [0012](0012-packaging-resource-embedding.md) | Accepted | 保留顶层 `packs/`/`templates/` 编写源，构建时嵌入包资源，统一资源层 + 一致性测试 |
| [0013](0013-explicit-cli-error-for-unimplemented-flags.md) | Accepted | 未实现 CLI 参数（`--staged`/`--worktrees`/`--nested`/`--with-hooks`/`-v` 等）显式报错退出 2 |
| [0014](0014-mcp-local-read-boundary-and-leak-scan.md) | Accepted | `.agents/mcp.local.json` launcher 运行期读取 + `check` 只读泄漏扫描；其他命令不读取 |
| [0015](0015-ci-authoritative-quality-gates.md) | Accepted | CI 多 OS/Python 矩阵 + 提交范围 lint 为最终权威；轻量标准库本地 hooks 可选；staged 校验待实现 |
| [0016](0016-self-governance-non-mcp-transition.md) | Accepted | v0.2 手工 AGENTS markers + 轻量自治理校验；v0.3 完整非 MCP RenderPlan 渲染/drift |
| [0017](0017-built-in-preset-library.md) | Accepted | 精选内置预设库：分层规则、流程/工程/治理技能、专家角色、声明式专家团、记忆模板、来源署名与校验 |
| [0018](0018-preset-expansion-phase-two.md) | Accepted | 预设第二阶段：新增 12 技能、规则/语言包扩充、角色输出/停止契约、团队元数据与 3 团队、index/profiles、可选命名空间与质量门禁 |
| [0019](0019-packs-install-and-multihost-adapters.md) | Accepted | `packs install` 源物化与 lock/冲突策略；`sync`/`check` 默认渲染 OpenCode/CodeBuddy/Qoder 适配、投递方式与只读权限降级 |
| [0020](0020-multi-workspace-manifest.md) | Accepted | 显式 `.agents/workspace.json` 集中 manifest；根拥有聚合生成层；本地优先、祖先只读记忆摘要、fail-closed workspace 命令 |
| [0021](0021-post-review-hardening.md) | Accepted（非 owner 项；LICENSE 已由 ADR-0023 采用 MIT） | 评审后加固：陈旧输出检测/`--prune`、宿主契约（OpenCode v2/CodeBuddy `.md` paths）、symlink/写入边界、workspace 语义一致、pack 账本漂移、二进制/可执行资产、AGENTS marker 生成、严格配置/frontmatter、JSON 错误、缓存校验 |
| [0022](0022-adjudication-walkthrough-and-repo-audit-skills.md) | Accepted（owner 指示） | 新增 `adjudication-walkthrough` 治理技能（核心 45 技能）并在本仓库采用 `doc-audit`/`repo-audit`/`adjudication-walkthrough` |
| [0023](0023-mit-license-adoption.md) | Accepted（所有者裁决） | 采用个人 MIT License（`Copyright (c) 2026 chengxuewen`），更新包元数据/文档/声明 |
| [0024](0024-self-hosting-pack-bootstrap.md) | Accepted（owner 指示） | 自举预设安装：`packs install --adopt` 记录显式本地覆盖、安装缺失 pack 文件，仓库跟踪 `.agents/kit.lock` |
| [0025](0025-repo-audit-hardening.md) | Accepted（owner 指示） | 仓库审计加固：保守 prune、二进制/可执行 pack 物化、init 规则包物化、status pack 摘要、dry-run 文案 |
| [0026](0026-memory-architecture.md) | Accepted（owner 逐项裁决） | 分层记忆：冷 Markdown 为规范源、核心零记忆引擎、可选独立 FTS5 sidecar 与 staging 提案、外部 MCP 配方（首选 ReMe，Basic Memory 仅可选外部工具） |

新增 ADR 使用 `NNNN-title.md`，包含：状态、背景、决策、后果。
