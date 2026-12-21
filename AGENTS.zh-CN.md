# AgentsKit — Agent Hub 与工作指南

[English](AGENTS.md) | 简体中文

本仓库是 **AgentsKit** 自身：Python 3.8+ 标准库 CLI，用于生成和校验各业务仓库的 `.agents/` 治理配置。本文件是 Agent 入口 Hub；规范治理源为 [`.agents/`](.agents/targets.json)。

## 开始前先读

- [PROTOCOL.zh-CN.md](PROTOCOL.zh-CN.md)：协议与数据契约（权威）
- [CONSTRAINTS.zh-CN.md](CONSTRAINTS.zh-CN.md)：硬约束（与 [.agents/rules/common/constraints.md](.agents/rules/common/constraints.md) 保持一致）
- [docs/zh-CN/commit-conventions.md](docs/zh-CN/commit-conventions.md)：强制提交信息规范与调研来源
- [docs/zh-CN/04-architecture.md](docs/zh-CN/04-architecture.md)：模块边界
- [docs/zh-CN/06-dev-workflow.md](docs/zh-CN/06-dev-workflow.md)：开发、覆盖已安装项目与发布流程
- [.agents/rules/common/](.agents/rules/common/commit-message.md)：项目规则（约束、安全、编码风格、提交信息）
- [.agents/memorys/status.md](.agents/memorys/status.md)：当前状态与已知占位
- [packs/README.md](packs/README.md) 与 [docs/zh-CN/09-preset-landscape.md](docs/zh-CN/09-preset-landscape.md)：内置预设目录与调研记录

## Agent 治理导航

- **规则**：[constraints.md](.agents/rules/common/constraints.md)、[security.md](.agents/rules/common/security.md)、[coding-style.md](.agents/rules/common/coding-style.md)、[commit-message.md](.agents/rules/common/commit-message.md)
- **技能**：[self-governance](.agents/skills/self-governance/SKILL.md)、[repo-audit](.agents/skills/repo-audit/SKILL.md)
- **角色**：[code-reviewer.md](.agents/agents/code-reviewer.md)（`read_only: true`）、[maintainer.md](.agents/agents/maintainer.md)
- **记忆**：[status.md](.agents/memorys/status.md)、[conventions.md](.agents/memorys/conventions.md)、[decisions.md](.agents/memorys/decisions.md)、[pitfalls.md](.agents/memorys/pitfalls.md)、[backlog.md](.agents/memorys/backlog.md)
- **配置**：[.agents/targets.json](.agents/targets.json)（schema 3）、[.agents/mcp.json](.agents/mcp.json)（schema 2）
- **MCP 生成层**：[`.mcp.json`](.mcp.json)、[`.opencode/opencode.json`](.opencode/opencode.json)、launcher 文件 `scripts/agents/mcp-launch.{py,sh,cmd}`
- **内置预设**：[`packs/`](packs/README.md) —— 22 个通用规则 + 16 个语言/领域规则包（105 个规则文件）、44 个技能、26 个带输出/停止契约的专家角色、10 个带停止/交接元数据的声明式专家团、5 个记忆模板、[`index.json`](packs/index.json)、5 个引用闭合的 profiles、optional 命名空间策略与 [`EVALUATION.md`](packs/EVALUATION.md)；来源署名见 [packs/NOTICE.md](packs/NOTICE.md)，决策见 [ADR-0017](docs/zh-CN/adr/0017-built-in-preset-library.md)、[ADR-0018](docs/zh-CN/adr/0018-preset-expansion-phase-two.md) 与 [ADR-0019](docs/zh-CN/adr/0019-packs-install-and-multihost-adapters.md)。通过 `agents-kit packs install <profile|pack-id...>` 安装。
- **本地限定**：`.agents/mcp.local.json` 仅运行期使用、被 git 忽略，绝不能提交或渲染。

<!-- BEGIN:agents-skills -->
### 技能索引

| 技能 | 用途 |
|---|---|
| [`self-governance`](.agents/skills/self-governance/SKILL.md) | 安全维护 `.agents/` 源、MCP 生成层、提交规范、hooks 与文档 |
| [`repo-audit`](.agents/skills/repo-audit/SKILL.md) | 只读整仓审计并产出带证据的结论 |
<!-- END:agents-skills -->

<!-- BEGIN:agents-memory -->
### 记忆摘要

- **状态**：v0.1.0；MCP 生命周期、`packs install` 源物化、OpenCode/CodeBuddy/Qoder 适配器、显式多工作区 manifest（`workspace list/validate/check/sync`）、跨平台 launcher、提交 lint/hooks、自治理门禁、CI 工作流/完整 pre-commit 套件、精选预设、`.python-version`/`AGENTS_KIT_PYTHON` 包装、便捷脚本（`verify`/`build-release`/`install-hooks.cmd`）、自包含 pyz/wheel 打包（`resources.py` + 内嵌 `_assets`）与 `dev install-cache` 已实现；根 AGENTS marker 渲染、staged/worktrees 参数、`upgrade` 与公共 release feed 上传仍为占位。
- **决策**：ADR-0001 窄范围（不做完整 AgentOutrigger）、ADR-0002 Python 3.8+ 标准库 CLI、ADR-0003 `.agents/` 唯一真源、ADR-0004 不可变产物/dev 覆盖/FORBID_DEV、ADR-0005 英文默认+zh-CN、ADR-0006 提交规范+自治理、ADR-0007 OpenCode V1/V2 双 MCP 格式 + JSONC fail-closed、ADR-0008 首次 sync 未登记 MCP 条目 fail-closed + 显式导入、ADR-0009 默认离线 fail-closed launcher preflight + 显式联网 opt-in、ADR-0010 通用 launcher 核心 + 生成 catalog 快照分离、ADR-0011 跨平台 launcher 包装语义等价 + 平台 warning、ADR-0012 顶层 pack/template 编写源 + 构建时嵌入包资源 + 资源层/一致性测试、ADR-0013 未实现 CLI 参数显式退出 2 并在帮助中标注、ADR-0014 `.agents/mcp.local.json` launcher 运行期 + `check` 只读泄漏扫描边界、ADR-0015 CI 最终质量权威 + 可选轻量本地 hooks、ADR-0016 v0.2 手工 AGENTS markers + 轻量自治理校验与 v0.3 完整非 MCP RenderPlan 渲染（已裁决，实现/文档待落地）、ADR-0017 精选内置预设库（分层规则/技能/专家/专家团/记忆模板、来源署名与校验，已实现）、ADR-0018 预设第二阶段（扩充技能/规则/角色/团队、角色/团队契约、index/profiles、optional 命名空间与质量门禁，已实现）、ADR-0019 `packs install` 与 OpenCode/CodeBuddy/Qoder adapter 渲染（可配置投递方式与只读权限降级，已实现）、ADR-0020 显式 `.agents/workspace.json` 多工作区 manifest（聚合根生成层、子节点只读/祖先记忆只读摘要与 fail-closed workspace 命令，已实现）。
- **已知坑**：写入前先预校验全部目标；改 MCP 选择后运行 `sync`/`check`；`local-mcap` 需项目 provider 或显式 command；绝不渲染 `.agents/mcp.local.json`；launcher 包装与平台相关；源码运行/构建需完整 checkout（`packs/`+`templates/`，打包产物已内嵌 `_assets`）；不绕过 hooks、不重写已推送历史。
- **待办**：根 AGENTS marker 渲染、staged/worktrees 参数实现、`upgrade`/pack 文件三方合并、共享记忆 promote/工作区级 upgrade/lock、公共 release feed/CI 上传、提交范围 lint 扩展。
> 注意：以上 `agents-skills`/`agents-memory` 区域在 v0.1.0 **为手工维护**，因为 `sync` 渲染 MCP 与宿主适配器但不渲染根 marker 区域；在 marker 渲染实现并测试前，请保持与 `.agents/` 一致。
<!-- END:agents-memory -->

## 提交规范（强制）

- 遵循 [docs/zh-CN/commit-conventions.md](docs/zh-CN/commit-conventions.md)：`<type>(<scope>): <subject>`（scope 可选），允许 type：`feat/fix/docs/refactor/test/chore/build/ci/perf/revert/style`；英文小写祈使句 subject，具体明确、无结尾句号，subject <= 72 字符（header <= 100）。
- body 说明 what/why 并记录实际执行的验证命令/结果（按 `.commitlint.json` 默认必填；每行 <= 100 字符）；footer 仅使用支持 token（`BREAKING CHANGE:`/`Refs:`/`Closes:` 等）；默认不加 AI/工具署名。
- 一个逻辑变更一个提交；不提交构建产物、缓存、密钥或 `.agents/mcp.local.json`。AI 自动提交必须遵循相同规则、运行检查，且绝不能使用 `--no-verify`。
- 每个 clone 安装一次 hooks：`./scripts/install-hooks.sh`（设置 `core.hooksPath=.githooks`）。可用 `python3 scripts/commit-lint.py --message-file .git/COMMIT_EDITMSG` 或 `--stdin` 校验消息。

## 开发约定

- 只改 `agents_kit/`、`packs/`、`templates/`、`scripts/`、`tests/`、`.agents/` 与文档；不要提交构建产物（`dist/`、`*.pyz`）或生成缓存。
- 运行：`PYTHONPATH=. python3 -m agents_kit --repo . ...` 或 `./scripts/agents-kit --repo . ...`；测试：`python3 -m unittest discover -s tests`；MCP 生成层：`PYTHONPATH=. python3 -m agents_kit --repo . sync` 后 `check --json`。
- 保持 Python 3.8 兼容：不使用 `match`、`X | Y` 运行时联合类型、`list[str]` 运行时注解；必要处用 `typing` 或 `from __future__ import annotations`。
- 仅使用标准库；新增第三方依赖需要所有者确认。
- 不引入 TUI/WebUI、SQLite、daemon、MCP 网关、LSP bridge 或记忆存储引擎。
- 不把 `.outrigger/` 或第二套配置体系引入消费仓库；`.agents/` 是唯一真源。
- 修改协议先改 `PROTOCOL.md` 与 ADR，再改实现和测试。
- 文档默认英文；面向用户的修改需同步英文与 `zh-CN` 镜像。CLI 字符串同时加入 `agents_kit/i18n.py` 的 `en` 与 `zh-CN` 目录。
- 跨平台：保持 POSIX `.sh` 与 Windows `.cmd` 包装共享 Python 核心；测试使用 `sys.executable`/`os.pathsep`；不写死 `/bin/...` 或无条件 POSIX 假设。
- `--repo PATH` 选择目标项目（默认 cwd，必须存在）；不同于 P-mode `--source/--target-root/--targets` 与 `AGENTS_KIT_DEV`（实现选择）。`AGENTS_KIT_FORBID_DEV=1` 禁止 `AGENTS_KIT_DEV`/`AGENTS_KIT_BIN`/`--kit-bin`；dev 模式永不写 `.agents/kit.lock`。

## 修改边界

- 不提交、不推送、不发布 Release，除非所有者明确要求。
- 不修改消费业务仓库；需要验证时用 `--repo` 只读 `check/status`，写入先在临时副本/worktree 进行。
- 不在仓库中保存真实密钥、内网令牌或 `.agents/mcp.local.json`。
- 绝不弱化或绕过 gate/测试/hook；根 AGENTS marker 渲染目前是手工占位，不要声称已完成。

## 验证清单

- `./scripts/agents-kit --repo . check --json`（或 `PYTHONPATH=. python3 -m agents_kit --repo . check --json`）
- `python3 -m agents_kit --version`
- `PYTHONPATH=. python3 -m agents_kit status --json`
- `PYTHONPATH=. python3 -m agents_kit --lang zh-CN status --json`
- `python3 -m unittest discover -s tests`
- `python3 scripts/check-doc-links.py`
- 每个提交运行 `python3 scripts/commit-lint.py --message-file <message-file>`
