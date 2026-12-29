# ADR-0055：可选治理检查与可复用模板

- 状态：已接受（2026-12-29；PolyOrch 上游反馈试点的实现进行中）
- 相关：[ADR-0019](0019-packs-install-and-multihost-adapters.md)、[ADR-0021](0021-post-review-hardening.md)、[ADR-0054](0054-optional-rule-reference-and-mcp-lock.md)

## 背景

项目常需要对角色/团队源做轻量结构检查，并确认生成的宿主文件已被 git 跟踪且未被忽略。较重的项目专属门禁协议、负向证明纪律、证据检查、配额与角色验收约定应做成可复制模板，而不是把项目门禁运行器塞进 AgentsKit `check`。默认行为必须不变，依赖 git 的检查在不可读本地 git worktree 外必须显式失败。

## 决策

1. 在 `.agents/targets.json` 增加可选顶层 `governance_lint` 配置：
   - `profile`：`off`（默认）或 `strict`。
   - `require_acceptance`：可选布尔值（默认 `false`），要求每个角色正文有非空 `My acceptance:` 行。
   - `generated_tracked`：可选布尔值（默认 `false`），启用生成文件跟踪检查。
   - `generated_paths`：安全相对路径列表，检查存在/跟踪/忽略状态；默认 `["AGENTS.md", ".mcp.json", ".opencode/opencode.json"]`。
2. 新增轻量可选 `governance` gate（注册到 check 与 workspace 成员检查）；strict 时：
   - 报告 `ROLE_FIELD_MISSING`（必需 name/description/mode）、`ROLE_NAME_MISMATCH` 与可选 `ROLE_ACCEPTANCE_MISSING`；
   - 报告 `TEAM_FIELD_MISSING`（必需 name/description/lead/members）与 `TEAM_ROLE_MISSING`（引用未知角色）；
   - `generated_tracked` 为 true 时仅用本地只读 git 查询（`rev-parse`、`ls-files`、`check-ignore`）报告 `GENERATED_TRACKED_MISSING`、`GENERATED_TRACKED_UNTRACKED`、`GENERATED_TRACKED_IGNORED` 与 `GENERATED_TRACKED_UNAVAILABLE`（git 或 worktree 不可用时绝不静默通过）。
3. 提供 `templates/governance-patterns.md`，内含可复制的三态（`ok`/`skip`/`fail`）门禁协议、带观测负向证明的可执行约束、证据/声明检查、角色验收、配额与生成文件跟踪模式。AgentsKit 不在 `check` 内执行项目门禁运行器。
4. 状态 `config.governance_lint` 暴露解析后的策略；不新增命令树、网络或运行时依赖。

## 后果

- 既有项目不受影响；启用配置的项目获得轻量结构检查及对非 git 生成文件跟踪检查的显式处理。
- `check --staged` 检查暂存快照文件，但使用真实 checkout 的 git 仓库做生成文件跟踪查询。
- 项目专属门禁框架仍归项目所有，可直接从模板复制，不会膨胀 AgentsKit 核心。
