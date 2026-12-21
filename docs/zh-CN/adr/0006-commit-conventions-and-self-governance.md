# ADR-0006：提交规范与仓库自治理

- 状态：Accepted (2026-12)
- 相关：[docs/zh-CN/commit-conventions.md](../commit-conventions.md)、[AGENTS.zh-CN.md](../../../AGENTS.zh-CN.md)、[.agents/targets.json](../../../.agents/targets.json)

## 背景

AgentsKit 既是治理工具包，也应在自身仓库 dogfooding `.agents/` 模型。初始本地提交把整仓骨架、MCP 生命周期与文档混在一个未推送提交中，只有简短标题，没有 body 与验证记录。贡献者与 AI Agent 需要明确、可执行的提交契约，而不是随意消息。社区规范（Conventional Commits 1.0.0、Angular 提交信息规范、commitlint、gitlint、Kubernetes 提交指南、Pro Git）在结构化 header、简洁祈使句 subject、解释性 body 与清晰 footer 上一致，但工具与具体限制不同。

## 决策

1. 采用 `<type>(<scope>): <subject>`，type 集合为 `feat`、`fix`、`docs`、`refactor`、`test`、`chore`、`build`、`ci`、`perf`、`revert`、`style`；scope 可选且为小写模块名。
2. 要求英文 ASCII 小写祈使句 subject（<= 72 字符、无结尾句号、禁止空泛词）；body 说明 what/why 并记录真实验证（默认必填、可配置）；footer 仅使用支持 token（`BREAKING CHANGE:`/`BREAKING-CHANGE:`、`Refs:`、`Closes:`、`Fixes:` 及可选 trailer）。不强制 AI/工具署名。
3. 通过仅标准库的 `scripts/commit-lint.py`、`.commitlint.json`、`.githooks/commit-msg`、`.githooks/pre-commit` 与 `scripts/install-hooks.sh` 本地强制；在英文/中文 `docs/commit-conventions.md` 记录调研与来源。AI 自动提交遵循相同规则，绝不绕过 hooks。
4. 初始化本仓库自身 `.agents/` 治理树：`targets.json`（schema 3，OpenCode + project 宿主，其余禁用）、`mcp.json`（schema 2：codegraph/serena 启用，playwright/mcap 禁用）、rules、skills、角色卡、真实 memory 文件，并通过 `agents-kit sync`/`check` 生成/校验 MCP 层。
5. `.agents/` 保持唯一真源。早期 v0.1.0 `sync` 仅渲染 MCP 层，AGENTS marker 区域（`agents-skills`、`agents-memory`）曾手工维护；自 ADR-0021 起这些区域由 `sync`/`check` 生成并校验漂移。
6. 仅按新规范重写未推送提交信息，并验证原代码树哈希不变；不得重写已推送历史。

## 后果

- 提交质量可离线、跨平台机器校验；简单提交可通过配置关闭 body 要求，但仓库默认要求 body。
- hooks 为每次提交增加轻量本地检查；策略禁止使用 `--no-verify`。
- 本仓库开始实际使用自身 `.agents/` 布局与 MCP 命令，并把缺口（非 MCP sync/门禁）如实记录在 memory/文档中作为后续工作。
- 新增提交规则/type 时必须同步更新 linter、测试、`.commitlint.json` 与英文/中文提交规范文档。
