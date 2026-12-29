# ADR-0053：可选技能触发矩阵与引用/格式检查

- 状态：已接受（2026-12-29；PolyOrch 上游反馈试点的实现进行中）
- 相关：[ADR-0017](0017-built-in-preset-library.md)、[ADR-0037](0037-layered-workflow-entry-skills.md)、[ADR-0050](0050-root-document-ownership-and-budget.md)

## 背景

技能激活依赖准确的名称/描述与有效引用。项目可维护触发归属矩阵、严格 frontmatter 格式、`@file`/`/skill` 引用与本地相对链接，而其他项目保留现有较轻的 SkillsGate 行为。宿主使用严格 YAML 解析器，无效转义可能让技能在宽松解析器通过时仍静默不可用。新增检查必须可选，不能破坏既有项目，也不引入技能评测服务。

## 决策

1. 在 `.agents/targets.json` 增加可选顶层 `skill_lint` 配置：
   - `profile`：`off`（默认）或 `strict`（启用新检查）。
   - `triggers_file`：`.agents/skills/` 下的可选安全相对路径（如 `TRIGGERS.md`），用于启用触发归属矩阵；`null`/空禁用矩阵检查。
   - `triggers_severity`：触发归属 findings 的 `warning`（默认）或 `error`。
   - `allow_commands`：无需本地技能目录即可接受的 `/skill` 外部命令名列表。
   - `allow_paths`：技能目录下不存在也接受的相对路径 token 列表。
2. 当 `profile = "strict"` 时，SkillsGate 额外报告：
   - `SKILL_FRONTMATTER_INVALID`：引号转义非法/引号未闭合的 frontmatter 值（宽松解析不得掩盖宿主严格失败）；
   - `SKILL_REFERENCE_MISSING`：悬空 `@file` 引用；
   - `SKILL_COMMAND_REF_MISSING`：反引号 `/skill` 命令既不在本地技能中也未列入 `allow_commands`；
   - `SKILL_LINK_BROKEN` / `SKILL_PATH_MISSING`：技能本地相对 Markdown 链接/反引号路径不存在（跳过占位符、围栏代码、外部链接及 allowlist 路径）；
   - 触发矩阵 findings：`SKILL_TRIGGER_OWNER_UNKNOWN`、`SKILL_TRIGGER_DUPLICATE_OWNER`、`SKILL_TRIGGER_UNROUTED` 按 `triggers_severity`，配置矩阵文件缺失时报 `SKILL_TRIGGERS_FILE_MISSING`。
3. 触发矩阵行遵循 Markdown 表格，第三列用反引号写拥有技能；矩阵里的斜杠命令引用共用 allowlist。现有技能门禁检查与默认 `off` 行为不变。
4. 状态 `config.skill_lint` 暴露解析后的策略；不新增命令树、网络或运行时依赖。

## 后果

- 项目可主动启用更严格的技能卫生检查，不影响既有仓库与默认技能门禁。
- 未被矩阵路由的技能可按 warning（默认）或 error 配置，便于大型专项技能库渐进采用。
- 严格检查会有意报告部分看起来像示例的文本，除非放入代码围栏或 allowlist；项目自行选择 profile。
