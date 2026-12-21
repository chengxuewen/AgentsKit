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
- **技能**：[self-governance](.agents/skills/self-governance/SKILL.md)、[repo-audit](.agents/skills/repo-audit/SKILL.md)、[doc-audit](.agents/skills/doc-audit/SKILL.md)、[adjudication-walkthrough](.agents/skills/adjudication-walkthrough/SKILL.md)
- **角色**：[code-reviewer.md](.agents/agents/code-reviewer.md)（`read_only: true`）、[maintainer.md](.agents/agents/maintainer.md)
- **记忆**：[status.md](.agents/memorys/status.md)、[conventions.md](.agents/memorys/conventions.md)、[decisions.md](.agents/memorys/decisions.md)、[pitfalls.md](.agents/memorys/pitfalls.md)、[backlog.md](.agents/memorys/backlog.md)
- **配置**：[.agents/targets.json](.agents/targets.json)（schema 3）、[.agents/mcp.json](.agents/mcp.json)（schema 2）
- **MCP 生成层**：[`.mcp.json`](.mcp.json)、[`.opencode/opencode.json`](.opencode/opencode.json)、launcher 文件 `scripts/agents/mcp-launch.{py,sh,cmd}`
- **内置预设**：[`packs/`](packs/README.md) —— 22 个通用规则 + 16 个语言/领域规则包（105 个规则文件）、45 个技能、26 个带输出/停止契约的专家角色、10 个带停止/交接元数据的声明式专家团、5 个记忆模板、[`index.json`](packs/index.json)、5 个引用闭合的 profiles、optional 命名空间策略与 [`EVALUATION.md`](packs/EVALUATION.md)；来源署名见 [packs/NOTICE.md](packs/NOTICE.md)，决策见 [ADR-0017](docs/zh-CN/adr/0017-built-in-preset-library.md)、[ADR-0018](docs/zh-CN/adr/0018-preset-expansion-phase-two.md) 与 [ADR-0019](docs/zh-CN/adr/0019-packs-install-and-multihost-adapters.md)。通过 `agents-kit packs install <profile|pack-id...>` 安装。
- **本地限定**：`.agents/mcp.local.json` 仅运行期使用、被 git 忽略，绝不能提交或渲染。

<!-- BEGIN:agents-skills -->
### 技能索引

| 技能 | 用途 |
|---|---|
| [`adjudication-walkthrough`](.agents/skills/adjudication-walkthrough/SKILL.md) | Use when multiple design, governance or process choices need explicit owner adjudication one decision at a time before implementation. Walks each decision with evidence, options, trade-offs, recommendation and a recorded ruling, separating owner-only approvals from delegated defaults. |
| [`doc-audit`](.agents/skills/doc-audit/SKILL.md) | Use when asked to audit documentation, decisions or project memory for consistency, stale claims, gaps or phase accuracy, or before a major phase transition. Produces evidence-backed findings across decisions, architecture docs, contracts and agent governance files. |
| [`memory-curation`](.agents/skills/memory-curation/SKILL.md) | Use when writing, promoting, consolidating or querying project memory across cold Markdown storage and an optional hot cache or external memory backend. Preserves cold Markdown as the single source of truth, requires evidence-backed proposals, prevents secret or unverified memory promotion and keeps caches disposable. |
| [`repo-audit`](.agents/skills/repo-audit/SKILL.md) | Use for a read-only whole-repository audit of structure, tests, configs, generated layers, documentation and agent governance. Produces concise evidence-backed findings with severity and impact. |
| [`self-governance`](.agents/skills/self-governance/SKILL.md) | Maintain AgentsKit's own .agents governance tree, generated MCP layer, commit conventions and hooks safely. |
<!-- END:agents-skills -->

<!-- BEGIN:agents-memory -->
### 记忆摘要

- **状态** ([status.md](.agents/memorys/status.md)): Project: **AgentsKit** v0.1.0 (`agents-kit` / Python package `agents_kit`), Python 3.8+ standard-library CLI and governance toolkit. / Current branch/state: local `main` (no pushed remote history confirmed via `git ls-remote origin`); initial repository commit imported the skeleton, MCP lifecycle, cross-platform launchers and bilingual docs; commit message rewritten to the new convention without changing its tree. / Implemented:
- **约定** ([conventions.md](.agents/memorys/conventions.md)): **Language**: English is the default for docs/UI; maintain `zh-CN` mirrors (`*.zh-CN.md`, `docs/zh-CN/`) with language switchers and valid relative links. JSON keys/identifiers stay stable English. Add CLI strings to `agents_kit/i18n.py` in both `en` and `zh-CN`. / **Runtime**: Python 3.8+ only, standard library only; no third-party runtime dependencies; Python 3.8 syntax rules (no `match`, no runtime `X | Y` unions, no runtime `list[str]` annotations). / **Scope boundaries**: no TUI/WebUI, SQLite/daemon/MCP gateway/LSP bridge/memory storage engine in `agents_kit` or full AgentOutrigger con...
- **决策** ([decisions.md](.agents/memorys/decisions.md)): Accepted architecture decisions live in `docs/adr/` (and mirrors in `docs/zh-CN/adr/`). Summary: / **ADR-0001 — Narrow scope**: do not build the full AgentOutrigger control plane; converge existing `.agents/` toolchains into AgentsKit CLI (rendering/scaffolding/validation first; no memory storage, locks or leases). / **ADR-0002 — Python 3.8+ stdlib CLI**: no Rust rewrite, no third-party runtime deps, no TUI/WebUI; offline-capable.
- **已知坑** ([pitfalls.md](.agents/memorys/pitfalls.md)): **Partial writes**: `apply_plan` must pre-validate every target before the first write. Earlier per-item validation could write `.mcp.json` before failing on a later symlinked/forbidden target; keep prevalidation and add tests when touching `plan.py`. / **Generated launcher is platform-specific**: `.mcp.json`/opencode use `.sh` on POSIX and `cmd /c ...mcp-launch.cmd` on Windows. Switching OS on a shared checkout causes `MCP_DRIFT`/`MCP_LAUNCHER_MISSING` until `sync` is rerun on that OS; init writes all three launcher files (`py`/`sh`/`cmd`). / **MCP enable/disable only edits `.agents/mcp.js...
- **待办** ([backlog.md](.agents/memorys/backlog.md)): Priority candidates after v0.1.0 self-governance setup: / 0. **OpenCode MCP V1/V2 + JSONC (ADR-0007, adjudicated A)**: implement dual render/parse with host `mcp_format: auto|v1|v2` (new default V2), JSONC read and fail-closed rewrite for commented `.jsonc`, fixtures/tests/docs. Unlock condition: P0 decision batch implementation. / 0b. **Safe first-sync migration (ADR-0008, adjudicated A)**: detect unmanaged `.opencode/opencode.json`/`.mcp.json` entries, fail closed exit 2 with names, add explicit `adopt --from-opencode`/`--from-mcp` import, `sync --force` only override, tests/docs. Unlock...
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
- 绝不弱化或绕过 gate/测试/hook；根 AGENTS marker 区域（`agents-skills`/`agents-memory`）由 `sync` 生成，陈旧生成宿主产物需用 `sync --prune` 清理。

## 验证清单

- `./scripts/agents-kit --repo . check --json`（或 `PYTHONPATH=. python3 -m agents_kit --repo . check --json`）
- `python3 -m agents_kit --version`
- `PYTHONPATH=. python3 -m agents_kit status --json`
- `PYTHONPATH=. python3 -m agents_kit --lang zh-CN status --json`
- `python3 -m unittest discover -s tests`
- `python3 scripts/check-doc-links.py`
- 每个提交运行 `python3 scripts/commit-lint.py --message-file <message-file>`
