# ADR-0034：移植 mattpocock/skills 工程纪律

- 状态：Accepted（2026-12-22，owner 需求驱动的调研与预设完善）
- 分析来源：[mattpocock/skills](https://github.com/mattpocock/skills)（MIT），commit `6634aff3416b6cd9cc6ac825ab68349096ff35eb`
- 关联：[ADR-0017](0017-built-in-preset-library.md)、[ADR-0018](0018-preset-expansion-phase-two.md)、[ADR-0029](0029-single-source-preset-authoring-under-dot-agents.md)、[ADR-0032](0032-solo-product-delivery-workflow-presets.md)、[ADR-0033](0033-anti-ai-template-visual-design-workflow.md)、[docs/zh-CN/09-preset-landscape.md](../09-preset-landscape.md)

## 背景

`mattpocock/skills` 将可重复的工程纪律浓缩为小型可组合技能。审查其 promoted `engineering/` 与 `productivity/` 技能后发现，AgentsKit 已有相关技能在以下高价值机制上较弱或缺失：

- Grilling 设计树访谈：按轮次询问 **frontier**（前置决策已定的问题），每题附推荐答案，并明确“事实由 Agent 查阅、决策由人负责”。
- 严格的领域术语表格式（`GLOSSARY.md` / `GLOSSARY-MAP.md`、`_Avoid_`、只收领域概念、即时更新）与三条件 ADR 门槛。
- Spec/票据作为持久契约：用户故事、先约定测试 seam、不含易过期路径的实现/测试决策、带阻塞边与 frontier 的 tracer-bullet 垂直切片、宽重构的 expand-contract 排序。
- 调试的紧凑反馈回路门禁：在提出假设前先有一个已经观察到变红的 red-capable 命令，最小化复现、3-5 个可证伪假设、单变量插桩/标记日志、正确回归 seam 与清理。
- TDD 的预约定 seam 与反模式（实现耦合、同义反复、mock drift、水平切片），只在系统边界 mock。
- 双轴代码评审：Standards（仓库标准 + Fowler smell baseline）与 Spec（原始需求）由并行 fresh-context 子 Agent 分开审查并并排汇报。
- 深模块设计词汇（module/interface/depth/seam/adapter/leverage/locality）、删除测试、design-it-twice 与 deepening 调研。
- 一次性原型：回答一个设计问题的可运行代码（单文件可分享 HTML 逻辑演示或多变体切换 UI）。
- Agent 文档杠杆：context pointer、上下文负载 vs 认知负载、信息层级、完成标准、leading word、正向措辞与裁剪。
- 带日期的 handoff、PR 体（可视化变更摘要 + before/after 证据 + merge danger）以及把机械错误转为自动检查、判断类问题转为标准的 retro。

## 决策

1. **就地增强现有规范技能**，不新增同名重复技能：`brainstorming`（grilling 设计树）、`domain-modeling`（术语表/ADR 门槛）、`spec-driven-development`（用户故事/seam/测试决策）、`writing-plans` 与 `incremental-implementation`/`executing-plans`（tracer bullet、阻塞边/frontier、expand-contract）、`subagent-driven-development`（fresh context/context pointers）、`systematic-debugging`（red-capable 回路/假设/插桩/回归 seam/清理）、`test-driven-development`（预约定 seam/反模式/mock 边界）、`requesting-code-review`（双轴评审 + smell baseline）、`code-simplification`（deepening 调研/删除测试）、`research`（后台主源报告）、`handoff`、`finishing-a-development-branch`（PR 体）、`lesson-review`（retro 环境候选）、`writing-skills`/`context-engineering`（writing-for-agents 杠杆/阶段边界）、`skill-router`/`skill-guide` 别名校准。
2. **新增 2 个聚焦的 model-invoked 技能**：`codebase-design`（深模块词汇、deepening 调研、design-it-twice）与 `prototype`（逻辑 HTML 演示 vs 可切换 UI 变体、一次性规则、primary source 捕获）。同步扩展 `standard`、`full`、`product-delivery`、`frontend`、`backend-security` profiles。
3. **保持 AgentsKit 自身协议与约束**：不增加运行时依赖、不复制脚本，不引入 issue tracker/triage/wayfinder/wizard/teach/software-factory/插件实现（这些需要外部 tracker/harness 集成或超出通用 kit 范围）。在 `packs/NOTICE.md` 记录启发；不逐字打包上游文件。
4. **更新自举与验证**：将两个技能加入 `.agents/targets.json`/账本、catalog/index/profiles、中英文档、memory 与测试，新增纪律标记测试。计数变为 48 技能、27 角色、10 专家团、102 个声明 pack / 190 个物化文件。

## 后果

- 核心预设吸收 Matt Pocock 最强的流程杠杆（grilling、紧凑调试回路、双轴评审、深模块、原型、writing-for-agents），同时保留现有技能名与一义一源。
- 技能描述适度增长（仍低于描述预算），两个新增 model-invoked 技能带来少量常驻上下文成本；通过精简描述与技能内渐进披露缓解。
- 不改变网络/CLI 行为；消费方通过常规 `packs install`/刷新获得增强。以外部 tracker 为中心的工作流仍不纳入，可作为项目/可选技能提供。
