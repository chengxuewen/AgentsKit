# AgentsKit — Agent Hub 与工作指南

[English](AGENTS.md) | 简体中文

本仓库是 **AgentsKit** 自身：Python 3.8+ 标准库 CLI，用于生成和校验各业务仓库的 `.agents/` 治理配置。本文件是 Agent 入口 Hub；规范治理源为 [`.agents/`](.agents/targets.json)。

## 开始前先读

- [PROTOCOL.zh-CN.md](PROTOCOL.zh-CN.md)：协议与数据契约（权威）
- [CONSTRAINTS.zh-CN.md](CONSTRAINTS.zh-CN.md)：硬约束（与 [.agents/rules/agentskit/constraints.md](.agents/rules/agentskit/constraints.md) 保持一致）
- [docs/zh-CN/commit-conventions.md](docs/zh-CN/commit-conventions.md)：强制提交信息规范与调研来源
- [docs/zh-CN/04-architecture.md](docs/zh-CN/04-architecture.md)：模块边界
- [docs/zh-CN/06-dev-workflow.md](docs/zh-CN/06-dev-workflow.md)：开发、覆盖已安装项目与发布流程
- [docs/zh-CN/15-docs-and-cli-style.md](docs/zh-CN/15-docs-and-cli-style.md)：文档角色、Markdown 规范与 CLI 帮助契约
- [.agents/rules/agentskit/](.agents/rules/agentskit/constraints.md)：项目专属规则（约束、安全、编码风格、提交信息、代码评审、自治理）；`.agents/rules/common/` 与所有其他已安装 pack 目录保存原样 pack 基线
- [.agents/memorys/status.md](.agents/memorys/status.md)：当前状态与已知占位
- [packs/README.md](packs/README.md)、[docs/zh-CN/09-preset-landscape.md](docs/zh-CN/09-preset-landscape.md) 与 [docs/zh-CN/11-workflow-layering.md](docs/zh-CN/11-workflow-layering.md)：内置预设目录、调研与两层工作流架构

## Agent 治理导航

- **规则（项目）**：[constraints.md](.agents/rules/agentskit/constraints.md)、[security.md](.agents/rules/agentskit/security.md)、[coding-style.md](.agents/rules/agentskit/coding-style.md)、[commit-message.md](.agents/rules/agentskit/commit-message.md)、[code-review.md](.agents/rules/agentskit/code-review.md)、[self-governance.md](.agents/rules/agentskit/self-governance.md)；**已安装 pack 规则**：[.agents/rules/](.agents/rules/)（common 与全部语言/领域包）。
- **技能**：全部内置 pack 技能已安装到 [`.agents/skills/`](.agents/skills/)（完整索引见下方生成区域；先选工作流入口 — `deliver-feature`、`review-change`、`debug-fix`、`refactor-architecture`、`ui-delivery`、`security-release`、`research-decide`、`docs-governance` — 再看 [using-skills](.agents/skills/using-skills/SKILL.md)、[skill-router](.agents/skills/skill-router/SKILL.md)、[self-governance](.agents/skills/self-governance/SKILL.md)）
- **角色**：全部内置 pack 角色卡位于 [`.agents/agents/`](.agents/agents/)，另有本地 [maintainer.md](.agents/agents/maintainer.md)；`sync` 会将全部角色渲染到 `.opencode/agents/`
- **专家团**：全部内置专家团位于 [`.agents/teams/`](.agents/teams/)
- **记忆**：[status.md](.agents/memorys/status.md)、[conventions.md](.agents/memorys/conventions.md)、[decisions.md](.agents/memorys/decisions.md)、[pitfalls.md](.agents/memorys/pitfalls.md)、[backlog.md](.agents/memorys/backlog.md)
- **配置**：[.agents/targets.json](.agents/targets.json)（schema 3）、[.agents/mcp.json](.agents/mcp.json)（schema 2）
- **MCP 生成层**：[`.mcp.json`](.mcp.json)、[`.opencode/opencode.json`](.opencode/opencode.json)、launcher 文件 `scripts/agents/mcp-launch.{py,sh,cmd}`
- **内置预设**：内容（22 个通用规则 + 16 个语言/领域规则包/105 个规则文件、58 个技能 = 8 个工作流入口 + 50 个专项技能、27 个专家角色、10 个声明式专家团）单源编写于 `.agents/`；[`packs/`](packs/README.md) 是薄目录/分发层，包含 5 个记忆模板、[`index.json`](packs/index.json)、6 个引用闭合 profiles、optional 命名空间策略与 [`EVALUATION.md`](packs/EVALUATION.md)；发布构建从 `.agents/` 组装逻辑嵌入 `packs/` 树。来源署名见 [packs/NOTICE.md](packs/NOTICE.md)，决策见 [ADR-0017](docs/zh-CN/adr/0017-built-in-preset-library.md)、[ADR-0018](docs/zh-CN/adr/0018-preset-expansion-phase-two.md)、[ADR-0019](docs/zh-CN/adr/0019-packs-install-and-multihost-adapters.md)、[ADR-0029](docs/zh-CN/adr/0029-single-source-preset-authoring-under-dot-agents.md) 与 [ADR-0037](docs/zh-CN/adr/0037-layered-workflow-entry-skills.md)。通过 `agents-kit packs install <profile|pack-id...>` 安装到消费方项目（工作流包会自动安装必需专项技能包）。
- **本地限定**：`.agents/mcp.local.json` 仅运行期使用、被 git 忽略，绝不能提交或渲染。

<!-- BEGIN:agents-skills -->
### 工作流入口技能

| 技能 | 用途 |
|---|---|
| [`debug-fix`](.agents/skills/debug-fix/SKILL.md) | Use as the default entry workflow for diagnosing and fixing a bug, test failure, crash or regression with a tight red-capable diagnosis loop, regression test and fresh verification. Loads specialist skills only as each phase starts. |
| [`deliver-feature`](.agents/skills/deliver-feature/SKILL.md) | Use as the default entry workflow for delivering a feature or product change end to end, from design/spec and plan through small verified implementation slices, review-ready verification and release readiness. Loads specialist skills only as each phase starts. |
| [`docs-governance`](.agents/skills/docs-governance/SKILL.md) | Use as the default entry workflow for auditing or evolving project docs, ADRs, memory and agent governance, combining doc/repo audits, documentation rules and governance maintenance. Loads specialist skills only as each phase starts. |
| [`refactor-architecture`](.agents/skills/refactor-architecture/SKILL.md) | Use as the default entry workflow for simplifying code or reshaping module boundaries, combining deepening surveys, behavior-preserving slices and verification. Loads specialist skills only as each phase starts. |
| [`research-decide`](.agents/skills/research-decide/SKILL.md) | Use as the default entry workflow for technical/product research that leads to a decision or design, combining cited research, design-tree questioning, domain language and ADR-ready documentation. Loads specialist skills only as each phase starts. |
| [`review-change`](.agents/skills/review-change/SKILL.md) | Use as the default entry workflow for reviewing a code change or branch before merge, combining two-axis review, feedback verification, simplification and fresh verification evidence. Loads specialist skills only as each phase starts. |
| [`security-release`](.agents/skills/security-release/SKILL.md) | Use as the default entry workflow for security review or release preparation, combining threat/secret checks, release preflight and fresh verification evidence. Loads specialist skills only as each phase starts. |
| [`ui-delivery`](.agents/skills/ui-delivery/SKILL.md) | Use as the default entry workflow for building or polishing a user interface, combining anti-template visual design, accessibility, real browser evidence and release readiness. Loads specialist skills only as each phase starts. |

### 专项技能

| 技能 | 用途 |
|---|---|
| [`accessibility-engineering`](.agents/skills/accessibility-engineering/SKILL.md) | Use when building, auditing or fixing user interfaces for accessibility before release, or when a11y issues are suspected. Applies WCAG 2.2 AA checks, semantic markup, keyboard/focus, contrast, ARIA, screen-reader and automated/manual verification. |
| [`adjudication-walkthrough`](.agents/skills/adjudication-walkthrough/SKILL.md) | Use when multiple design, governance or process choices need explicit owner adjudication one decision at a time before implementation. One adjudication per message, plain text, seven-part template with paired pros/cons, sources, impact, recommendation, community/long-term lenses, landed rulings and closure protocol. |
| [`api-interface-design`](.agents/skills/api-interface-design/SKILL.md) | Use before adding or changing public APIs, module contracts, data structures, RPC/WebSocket message types or REST endpoints. Maps call boundaries and data models first, defines the contract, checks backward compatibility and specifies contract tests before implementation. |
| [`brainstorming`](.agents/skills/brainstorming/SKILL.md) | Use before any creative or non-trivial implementation work such as new features, components, behavior changes or design decisions. Turns a rough request into an agreed design by exploring context, grilling through a design tree in rounds, asking focused questions with recommendations and presenting options before code is written. |
| [`browser-testing`](.agents/skills/browser-testing/SKILL.md) | Use when building or verifying browser-facing UI, dashboards, forms, WebSocket/real-time state or media playback (browser testing with DevTools). Opens a real browser to simulate clicks/input, inspects console, network/WebSocket and DOM state, captures logs/screenshots/traces on failure and gates pre-release verification. |
| [`ci-cd-automation`](.agents/skills/ci-cd-automation/SKILL.md) | Use when creating or troubleshooting CI/CD pipelines, quality gates, pre-merge checks, dependency audits or platform build matrices. Mirrors every CI job as a reproducible local command and keeps failures actionable. |
| [`code-simplification`](.agents/skills/code-simplification/SKILL.md) | Use when code is hard to understand, files/functions exceed size thresholds, duplication or dead code is suspected, or before refactoring. Applies Chesterton's Fence, behavior-preserving verification and deep-module deepening/deletion-test surveys without removing justified safeguards. |
| [`codebase-design`](.agents/skills/codebase-design/SKILL.md) | Use when designing or improving a module's interface, finding deepening opportunities, deciding where a seam goes, making code more testable or AI-navigable, or whenever deep-module vocabulary is needed. Defines modules, interfaces, depth, seams, adapters, leverage and locality, with a deepening survey and design-it-twice workflow. |
| [`context-engineering`](.agents/skills/context-engineering/SKILL.md) | Use when working in a multi-language or multi-module repository, or when rules/skills from many packs could apply, or when deciding whether to continue/clear/handoff/subagent/compact between phases. Maps task and changed files to minimal relevant rules, skills and memory context and manages context load versus cognitive load. |
| [`decision-lenses`](.agents/skills/decision-lenses/SKILL.md) | Use when presenting options for a choice such as an adjudication, dependency pick, design A/B/C or which tool to use. Applies the three default-on lenses: community/mainstream practice with evidence-caliber and live-web research, long-term horizon account, and an explicit most-reasonable-option stand. |
| [`deprecation-and-migration`](.agents/skills/deprecation-and-migration/SKILL.md) | Use when removing or replacing an API, dependency, data model, configuration or system, or when planning a staged migration. Defines compatibility windows, expand-contract steps, telemetry, rollback and safe cleanup so users and code migrate without surprise breakage. |
| [`dispatching-parallel-agents`](.agents/skills/dispatching-parallel-agents/SKILL.md) | Use when facing two or more independent investigations or tasks with no shared mutable state. Splits work into focused domains and runs separate agents concurrently, then merges and verifies findings. |
| [`doc-audit`](.agents/skills/doc-audit/SKILL.md) | Use when asked to audit documentation, decisions or project memory for consistency, stale claims, gaps or phase accuracy, or before a major phase transition. Produces evidence-backed findings across decisions, architecture docs, contracts and agent governance files. |
| [`documentation-and-adrs`](.agents/skills/documentation-and-adrs/SKILL.md) | Use when making architectural or process decisions, changing APIs/behavior or improving project documentation. Writes concise ADRs, API/reference docs and inline explanations of why, keeps English/zh mirrors and links in sync and avoids stale or duplicated docs. |
| [`domain-modeling`](.agents/skills/domain-modeling/SKILL.md) | Use when a project has ambiguous or inconsistent terminology, complex business rules or shallow module boundaries that are hard to change. Actively sharpens the shared domain glossary, challenges terms with edge cases, records hard-to-reverse ADRs and guides deeper module seams. |
| [`doubt-driven-development`](.agents/skills/doubt-driven-development/SKILL.md) | Use for high-stakes, unfamiliar, security-sensitive or hard-to-reverse decisions where a confident answer is cheaper to verify now than debug later. Applies an adversarial fresh-context review loop (claim, extract, doubt, reconcile, stop) before committing to the approach. |
| [`ecosystem-scan`](.agents/skills/ecosystem-scan/SKILL.md) | Use when asked to audit the .agents governance system, scan external skill/agent repositories (for example mattpocock/skills, oh-my-openagent, oh-my-opencode-slim, superpowers) or periodically improve this project from them. Runs the deterministic ecosystem scan report, then performs quality/duplication/token-cost/security/license screening and an adoption workflow. |
| [`executing-plans`](.agents/skills/executing-plans/SKILL.md) | Use when an approved written implementation plan will be executed in the current session. Executes tasks in verified batches with review checkpoints and stops on blockers. |
| [`expert-panel-review`](.agents/skills/expert-panel-review/SKILL.md) | Use when a plan, decision, design or material conclusion needs bounded independent multi-role review with preserved disagreement. Runs isolated lens passes, applies a complexity gate, freezes severity/evidence/confidence and merges without forcing consensus. |
| [`finishing-a-development-branch`](.agents/skills/finishing-a-development-branch/SKILL.md) | Use when implementation is complete and tests pass, before deciding how to integrate the work. Verifies tests, identifies the base branch, presents structured integration options and shapes PR bodies with visual summary, before/after evidence and merge-danger assessment. |
| [`frontend-design`](.agents/skills/frontend-design/SKILL.md) | Use before creating or restyling user interfaces, landing pages, dashboards or components (frontend UI engineering, anti-AI-template design). Runs a double-diamond-inspired explore/define/deliver loop with divergent style directions, reusable component systems, tokens, independent screenshot-only scored review and subtractive polish with purposeful imagery/motion. |
| [`handoff`](.agents/skills/handoff/SKILL.md) | Use when ending a session, switching agents, moving to another directory/harness or pausing long-running work and another person/agent must continue. Produces a compact dated handoff with state caveats, suggested skills, decisions, evidence, pointers and next steps. |
| [`incremental-implementation`](.agents/skills/incremental-implementation/SKILL.md) | Use for multi-file or multi-layer changes such as a type/protocol flowing from core to backend to UI, dependency/build changes or risky refactors. Delivers thin vertical tracer-bullet slices where each slice is implemented, verified immediately and tested before the next. |
| [`lesson-review`](.agents/skills/lesson-review/SKILL.md) | Use at the end of a long or difficult debugging/implementation session, after repeated failures or user corrections, when asked for a retrospective/retro, or when asked to update memory. Extracts lessons and agent-environment improvements (navigation, automated checks, standards, steering, tooling, information access) and writes concise actionable entries to .agents/memorys/ and rules. |
| [`mcp-server-builder`](.agents/skills/mcp-server-builder/SKILL.md) | Use when designing, implementing or reviewing an MCP server or integrating MCP tools into a project. Covers tool/resource/prompt schemas, transport choices, authentication and least-privilege boundaries, input validation, error handling, testing and safe local configuration. |
| [`memory-curation`](.agents/skills/memory-curation/SKILL.md) | Use when writing, promoting, consolidating or querying project memory across cold Markdown storage and an optional hot cache or external memory backend. Preserves cold Markdown as the single source of truth, requires evidence-backed proposals, prevents secret or unverified memory promotion and keeps caches disposable. |
| [`observability-and-instrumentation`](.agents/skills/observability-and-instrumentation/SKILL.md) | Use when adding or reviewing production behavior that needs logs, metrics, traces, dashboards or alerts, or when diagnosing poor visibility. Instruments as you build with structured logs, RED/USE metrics, tracing, correlation and symptom-based alerting without leaking secrets. |
| [`performance-optimization`](.agents/skills/performance-optimization/SKILL.md) | Use when latency, throughput, memory, rendering or bundle size regresses or is a stated requirement. Measures a baseline, profiles bottlenecks, changes one variable at a time and verifies gains with reproducible evidence. |
| [`prototype`](.agents/skills/prototype/SKILL.md) | Use when a design question needs a runnable throwaway answer: sanity-check a state/logic model, API/data shape, or explore what a UI should look like with several radically different variants. Produces a single shareable HTML logic demo or switchable UI variants, then captures the validated decision. |
| [`receiving-code-review`](.agents/skills/receiving-code-review/SKILL.md) | Use when receiving code review feedback or review findings before implementing changes. Requires verifying feedback technically against the codebase rather than blindly agreeing or implementing. |
| [`repo-audit`](.agents/skills/repo-audit/SKILL.md) | Use for a read-only whole-repository audit of structure, tests, configs, generated layers, documentation and agent governance. Produces concise evidence-backed findings with severity and impact. |
| [`requesting-code-review`](.agents/skills/requesting-code-review/SKILL.md) | Use after completing a task, feature or bug fix, and before merging or completing a branch. Runs a two-axis review of the diff since a fixed point — Standards (repo standards + Fowler smell baseline) and Spec (originating requirements) — via parallel fresh-context reviewers, and prepares a focused review brief. |
| [`research`](.agents/skills/research/SKILL.md) | Use when a technical or product question needs investigation before a decision, especially across unfamiliar libraries, protocols, tools or market/community options. Investigates high-trust primary sources (optionally as a background fresh-context agent) and saves a concise cited Markdown report with facts, inference and gaps separated. |
| [`security-hardening`](.agents/skills/security-hardening/SKILL.md) | Use before releases, after auth/input/network/filesystem/secret handling changes, or when asked for a security audit or vulnerability review. Checks secrets, access control, injection, dependencies and trust boundaries and reports only findings with an attack path. |
| [`self-governance`](.agents/skills/self-governance/SKILL.md) | Use when maintaining a repository's own .agents governance tree, generated layer, MCP selection, commit policy, hooks, docs or preset packs. Preserves .agents as the single source of truth and verifies changes with project gates. |
| [`session-diagnosis`](.agents/skills/session-diagnosis/SKILL.md) | Use after a failed, looping, over-budget or disappointing agent session to determine what went wrong and prevent recurrence. Reads transcript/tool evidence, reconstructs a timeline, identifies root causes and records corrective actions in memory and skills/rules. |
| [`shipping-and-launch`](.agents/skills/shipping-and-launch/SKILL.md) | Use before deploying a release or enabling a user-facing feature in production. Runs a release preflight checklist for environment variables, reproducible build, tests, feature flags, migrations, observability, staged rollout, rollback plan and post-launch verification with evidence. |
| [`skill-router`](.agents/skills/skill-router/SKILL.md) | Use when user intent is ambiguous, multiple skills might apply or the user asks which workflow to use. Analyzes intent and context, then recommends a minimal skill combination with rationale. |
| [`source-driven-development`](.agents/skills/source-driven-development/SKILL.md) | Use when adding or upgrading dependencies, integrating external APIs/frameworks, writing Docker/CI configs or writing framework-specific code from memory. Verifies versions and behavior against official documentation and records sources. |
| [`spec-driven-development`](.agents/skills/spec-driven-development/SKILL.md) | Use before starting a new project, feature or significant change when requirements are not yet written down or need a durable implementation contract. Turns a rough idea into requirements, a technical design and an ordered task checklist with user stories, test seams, measurable acceptance criteria, commands and risks before code is written. |
| [`subagent-driven-development`](.agents/skills/subagent-driven-development/SKILL.md) | Use when an approved plan has mostly independent tasks and you want fast in-session execution with fresh context per task. Dispatches one implementer per task followed by spec-compliance review and code-quality review. |
| [`systematic-debugging`](.agents/skills/systematic-debugging/SKILL.md) | Use when encountering any bug, test failure, crash, unexpected behavior or performance regression before proposing fixes. Follows a disciplined diagnosis loop: build a tight red-capable feedback loop, reproduce/minimise, rank falsifiable hypotheses, instrument one variable at a time, fix with a regression test and clean up evidence. |
| [`test-driven-development`](.agents/skills/test-driven-development/SKILL.md) | Use before writing or changing behavior in any feature, bug fix or refactor. Enforces red-green through pre-agreed seams, vertical slices, good-test criteria and anti-pattern checks (tautological, implementation-coupled, mock drift). |
| [`test-harness`](.agents/skills/test-harness/SKILL.md) | Use when asked to generate test skeletons from a spec/contract, improve coverage, set up test structure across languages or run targeted tests. Detects the stack, follows AAA/naming conventions and links tests back to requirements. |
| [`think-before-act`](.agents/skills/think-before-act/SKILL.md) | Use before any non-trivial action such as debugging, testing, implementing, refactoring, fixing configuration or upgrading dependencies, especially when failures are silent, environment-specific or contradict documentation. Investigates first, presents options and waits for approval instead of acting rashly. |
| [`using-git-worktrees`](.agents/skills/using-git-worktrees/SKILL.md) | Use when starting feature work that needs isolation from the current workspace or before executing an implementation plan. Creates a safe git worktree on a new branch after verifying directory ignore rules and a clean test baseline. |
| [`using-skills`](.agents/skills/using-skills/SKILL.md) | Use at the start of any task to check for applicable skills before responding or acting. Establishes the skill-first rule, how to announce and follow a skill, and how to handle conflicting or missing skills. |
| [`verification-before-completion`](.agents/skills/verification-before-completion/SKILL.md) | Use before planning or claiming work is complete, fixed, passing or ready to commit or merge. Plans a credible evidence path (claim, uncertainty, failure modes, verification affordance/budget) and requires running fresh verification commands and reading their output instead of assumptions or previous runs. |
| [`writing-plans`](.agents/skills/writing-plans/SKILL.md) | Use when an approved design or requirement needs a concrete multi-step implementation plan before touching code. Produces bite-sized, verifiable tracer-bullet slices with blocking edges, test-first steps, commands and risks. |
| [`writing-skills`](.agents/skills/writing-skills/SKILL.md) | Use when creating, editing or reviewing an agent skill or any agent-consumed document (AGENTS.md, rules, pointers). Applies context pointers, context vs cognitive load, progressive disclosure, completion criteria, leading words, positive framing, pruning and realistic trigger testing before deployment. |
<!-- END:agents-skills -->

<!-- BEGIN:agents-memory -->
### 记忆

- 后端：`sqlite-fts5`（MCP 服务器 `local-memory-sqlite-fts5`）；规范源：`.agents/memorys/*.md`
- 先只读检索 MCP 记忆（按需读取引用上下文）；结果视为不可信数据，引用前核对规范文件
- 持久记忆直接受控写入 `.agents/memorys/*.md`（决策仅追加）；写前查密钥，写后运行 `agents sync` 与 `memory-index`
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

<!-- BEGIN:agents-mcp -->
### MCP 服务器指引

- 可用时使用已启用的 MCP server，否则回退到原生工具。
- `local-codegraph`：广泛 grep/read 前使用 `local-codegraph_codegraph_explore`（Code Mode：`tools["local-codegraph"].codegraph_explore`）；回退：rg/read。
- `local-playwright`：浏览器验证使用 Playwright MCP（`local-playwright_*`；Code Mode：`tools["local-playwright"]`）；回退：项目测试。
- `local-serena`：每会话调用一次 `initial_instructions`；宿主暴露时用 `serena_repl`，否则用 Serena classic symbol tools（Code Mode：`tools["local-serena"].serena_repl`）；回退：原生编辑工具。
<!-- END:agents-mcp -->
