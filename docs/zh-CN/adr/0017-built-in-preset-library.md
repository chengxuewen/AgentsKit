# ADR-0017：内置预设库（规则、技能、专家与专家团）

- 状态：Accepted (2026-12-21，随 v0.1.0 预设扩展落地)
- 相关：[packs/README.md](../../../packs/README.md)、[packs/NOTICE.md](../../../packs/NOTICE.md)、[docs/zh-CN/09-preset-landscape.md](../09-preset-landscape.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)、[ADR-0003](0003-keep-dot-agents-source-of-truth.md)、[ADR-0016](0016-self-governance-non-mcp-transition.md)

## 背景

初始 `packs/` 只有 3 个种子通用规则、1 个技能（`repo-audit`）、没有角色卡和 2 个记忆模板。对本地其他工作区的调研发现一套成熟且共通的 `.agents/` 结构：13 个语言/领域规则包叠加在 10-16 个通用规则之上、20-60 个可复用的工程/治理技能（外加 Xmake/Qt/NocoBase 等可选工具专属包）、工作流规则中的角色引用，以及 WorkBuddy/CodeBuddy 中的若干专家团编排。社区项目（Superpowers v7.1.0 的 15 个流程技能、Anthropic Agent Skills、agency-agents、wshobson/agents、VoltAgent subagents）也收敛到一组高价值实践：带触发词的技能描述、渐进披露、明确流程纪律（设计/规划/TDD/调试/验证/评审）、权限受限的专家角色、lead/member 专家团编排，以及来源/许可证意识。

同时，把找到的全部资产都打包会挤占上下文预算、引入项目专属或未审查内容，并模糊通用预设与仓库本地治理的边界。AgentsKit 需要一套精选、可校验的内置预设库：开箱有用、保持离线/纯标准库，并继续以 `.agents/` 为唯一真源。

## 决策

1. **`packs/` 下的分层内置预设**继续作为唯一编写源：
   - `packs/rules/common/`（15 个语言无关规则）与语言/领域包（`cpp`、`csharp`、`dart`、`golang`、`java`、`kotlin`、`perl`、`php`、`python`、`rust`、`swift`、`typescript`、`web`），语言规则带 `paths:` 元数据并扩展 `common/`。
   - `packs/skills/<name>/SKILL.md`：32 个精选流程、质量、工程、运维、设计与治理技能；每个都有合法 `name`/`description` frontmatter、简洁正文（<约 500 行），不含项目专属密钥/路径。
   - `packs/agents/<role>.md`：24 个专家角色卡，frontmatter 含 `mode`、`read_only`、`tools`、`skills`、`model`；`read_only: true` 角色禁用 edit/write/shell 工具。
   - `packs/teams/<team>.md`：7 个声明式专家团定义，含 `lead`、`members`、共享 `skills`、工作流与退出标准。专家团组合既有角色，是元数据/指令，不是 daemon、gateway 或宿主专用团队 API。
   - `packs/memorys/`：`status`、`conventions`、`decisions`、`pitfalls`、`backlog` 模板（仅 Markdown，无存储引擎）。
   - `packs/targets/default.json` 与 `packs/mcp/servers.json` 继续作为默认宿主声明与 MCP pin 目录。
2. **精选而非堆砌**：内置只保留通用、高复用价值的预设；工具/厂商专属技能族（如 Xmake、Qt、NocoBase、工业参考包）和依赖外部 CLI 的技能不进入默认内置，保留为可选/未来 pack 候选；继续英语默认策略。
3. **来源与署名**：在 `packs/NOTICE.md` 记录来源与社区启发；优先改编概念/流程而非复制未审查的第三方提示词/脚本，并遵守上游许可证。
4. **协议扩展（可选 `.agents/teams/`）**：`.agents/` 可包含 `teams/<team>.md`，frontmatter 契约与团队 pack 相同；adapter 支持后宿主可渲染为编排元数据。非 MCP 物化/渲染/drift 仍由 ADR-0016 跟踪，本 ADR 不声称已实现。
5. **校验**：新增纯标准库测试 `tests/test_presets.py`，校验技能 frontmatter/唯一性、规则包完整性、角色/团队 frontmatter 与引用、只读工具限制、记忆模板和目录文档。新增/修改预设必须同时更新测试与 CHANGELOG。

## 后果

- 新项目和迁移项目拥有完整、连贯的起始预设，覆盖常见语言、流程纪律、专家评审和专家团编排，同时不引入厂商专属噪音。
- `init`/`sync` 现有行为不变：v0.1.0 仍只写 MCP 完整骨架；非 MCP pack 物化仍是路线图工作并如实记录。
- `packs/` 文件数增加，但仍只是轻量 Markdown/JSON，无运行时依赖或脚本；宿主按需加载技能/规则且项目只选择相关 pack，token 成本可控。
- 后续维护 pack 时必须保持技能/角色/团队引用一致，并同步更新 `packs/README.md`、`packs/NOTICE.md`、测试与 CHANGELOG。
