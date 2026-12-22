# ADR-0018：预设扩展第二阶段（元数据、可选命名空间与质量门禁）

- 状态：Accepted (2026-12-21，用户逐项裁决；已实现；profile 选择由 ADR-0032 扩展)
- 相关：[packs/README.md](../../../packs/README.md)、[packs/EVALUATION.md](../../../packs/EVALUATION.md)、[packs/optional/README.md](../../../packs/optional/README.md)、[docs/zh-CN/09-preset-landscape.md](../09-preset-landscape.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)、[ADR-0017](0017-built-in-preset-library.md)、[ADR-0016](0016-self-governance-non-mcp-transition.md)

## 背景

ADR-0017 建立精选核心预设库（82 个规则文件、32 个技能、24 个角色、7 个专家团）后，第二轮针对社区项目（Superpowers、Anthropic skills、addyosmani/agent-skills、mattpocock/skills、Compound Engineering、wshobson/agents、agency-agents、Trail of Bits、Claude Agent Teams/subagent 指南）和本地工作区的调研又发现内容与基础设施缺口：缺少规格/领域/对抗审查/无障碍/可观测性/ADR/迁移/发布/MCP/交接/复盘/调研技能；缺少沟通/工具路由/跨平台/容器/可观测性/无障碍/数据库规则以及 C/Shell/SQL/Web 无障碍包；角色卡缺结构化输出/停止/障碍契约；专家团缺停止/轮次/交接/交付物元数据及部分常见团队模式；预设也缺机器可读目录/profile、可选包策略与元数据质量门禁。以下 8 项决策均已由所有者逐项裁决。

## 决策

1. **核心与可选边界**：默认核心保持精选通用；新增 `packs/optional/` 策略与命名空间承载 UI/安全深度/Office/OpenSpec/工具/领域包；可选内容在审核并显式选择/提升前不进入默认 index/profile/物化。
2. **技能**：新增 12 个核心技能——`spec-driven-development`、`domain-modeling`、`doubt-driven-development`、`accessibility-engineering`、`observability-and-instrumentation`、`documentation-and-adrs`、`deprecation-and-migration`、`shipping-and-launch`、`mcp-server-builder`、`handoff`、`session-diagnosis`、`research`（共 44 个核心技能）。不重复造 `skill-creator`/`find-skills`，而是增强 `writing-skills`/`skill-router` 的指引。
3. **规则**：新增 7 个通用规则（`communication`、`tool-routing`、`platform-compatibility`、`containers`、`observability`、`accessibility`、`database-migrations`）、`web/accessibility.md` 以及 C、Shell、SQL 语言/领域包（共 22 个通用规则、16 个语言/领域包、105 个规则文件）。
4. **角色**：全部角色卡补充 `Output format`、`Stop conditions and obstacles`、`When not to use`；新增 `test-engineer`、`sre-reviewer`（共 26 个角色）。只读角色继续禁用 edit/write/shell。
5. **专家团**：所有团队新增 `when_not_to_use`、`max_rounds`、`stop_conditions`、`handoff`、`deliverables` 元数据，并新增 `architecture-review-team`、`migration-team`、`incident-postmortem-team`（共 10 个团队）。文档化 skill/subagent/team 选择原则与 lead 汇总交接。
6. **元数据与选择**：新增 `packs/index.json`（机器可读条目/计数/摘要）与 `packs/profiles/{minimal,standard,frontend,backend-security,full}.json`；CLI pack 命令与非 MCP 物化仍归属 ADR-0016/0012 后续工作。
7. **质量门禁**：扩展 `tests/test_presets.py`：description 字符预算、重复/相似度保护、角色输出/停止契约校验、团队元数据校验、index/profile 一致性、optional 隔离与默认预设禁止脚本/密钥文件检查；在 `packs/EVALUATION.md` 记录离线触发/行为评测方法，不在 CI 引入网络/LLM 调用。
8. **可选包骨架**：新增 `packs/optional/README.md`、`_template/README.md`、`_template/pack.json`，定义来源/许可/安全/质量策略；本阶段不打包任何第三方可选内容。

## 后果

- 默认核心更全面、更可执行（105 规则、44 技能、26 角色、10 团队），同时通过测试强制 description 预算保持元数据紧凑且通用。
- 角色/团队现在给出结构化输出、知道何时停止并说明何时不用；团队在声明式 frontmatter/协议中暴露轮次上限、交接与交付物。
- `index.json`/profiles 让后续预设选择/物化与 CLI 命令更容易实现；测试防止目录/profile 漂移和上下文无感膨胀。
- 可选/第三方扩展拥有清晰、可审核的路径，不污染默认预设、不违反上游许可；提升进核心需要显式审查与 ADR/决策。
- `init`/`sync` 行为保持不变；非 MCP 物化/渲染/drift 仍由 ADR-0016 跟踪，打包由 ADR-0012 跟踪。
