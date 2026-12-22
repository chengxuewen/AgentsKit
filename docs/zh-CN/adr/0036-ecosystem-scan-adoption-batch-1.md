# ADR-0036：生态扫描采纳批次 1

- 状态：Accepted（2026-12-22，owner 批准采纳扫描结果：“采纳。ok”）
- 关联：[ADR-0034](0034-mattpocock-skills-engineering-disciplines-port.md)、[ADR-0035](0035-external-ecosystem-scan-workflow.md)、[packs/NOTICE.md](../../../packs/NOTICE.md)、[packs/EVALUATION.md](../../../packs/EVALUATION.md)

## 背景

首次一键生态扫描（ADR-0035）评估了指定的 4 个仓库，owner 批准采纳报告建议。扫描发现：

- `mattpocock/skills`（`6634aff`，MIT）：39 个技能，14 个别名与 5 个重复已覆盖；低风险。
- `oh-my-opencode-slim`（`6876d19`，MIT）：13 个技能；`cli-review`/TS 安装代码有 2 个高风险发现；多个有价值的工作流概念。
- `obra/superpowers`（`522986d`，MIT）：15 个技能，13 个精确重复已覆盖；2 个新候选；61 个复核级模式命中多为文档/脚本。
- `oh-my-openagent`（`c1a39c5`，**Sustainable Use License 1.0**，非宽松开源许可）：61 个技能、17 个高风险发现、扫描截断、带自定义/商业限制 -> 隔离。

## 决策

将选定的低风险 MIT 概念合并进现有规范技能（不新增技能或重复技能）：

1. `verification-before-completion`：加入实现前的**证据路径**规划（claim、不确定性/失败模式、证据路径备选、验证预算、验证 affordance/生命周期、关闭/证伪事实），来自 `oh-my-opencode-slim` `verification-planning`。
2. `doubt-driven-development`：加入**step-back 触发**：当补丁/workaround/兼容垫片堆叠时暂停，重述目标并问“若从零设计是否会这样做”，由用户决定。
3. `writing-skills` + `frontend-design`：加入**反锚定**原则——示例/参考是意图证据而非改写模板；区分共享意图/约束/品味与偶然措辞/顺序。
4. `session-diagnosis`：采纳 `obra/superpowers` `diagnosing-superpowers` 的证据标准——每个结论引用 `path:line`/命令/transcript，不编造指标，transcript 只读，区分真实人类 prompt 与工具/系统消息，共享前脱敏并需批准。
5. `documentation-and-adrs`：采纳 `mattpocock/skills` `perfect-docs` 的文档站模型——Quick start/Learn/Guides/Reference 职责、每个事实一个 home、学习图顺序、示例/导出覆盖/链接/重定向检查。
6. `using-skills`：加入“流程技能先于实现技能”的优先级与用户/项目指令覆盖规则（`using-superpowers` 概念）。
7. `shipping-and-launch`：在隔离临时环境（`env -i`、干净 HOME/XDG）测试**打包/发布产物**（非源码/`@latest`），记录精确 artifact/version/runtime/command/证据（`release-smoke-test` 概念）。
8. `writing-plans`：加入多轮保真度 sketch/structure/detail（安全与数据正确性绝不延后）及 AI 与人类/外部瓶颈分离估算区间（`deepwork`、`ai-estimates` 概念）。
9. `brainstorming`：加入面向他人的简短 discovery questionnaire 模式（`to-questionnaire` 概念）。
10. `context/rules`：在 `common/communication.md` 加入“wait, what?” re-pitch 指引（附上下文、平实语言、术语表词汇，`wait-what` 概念）。
11. `code-simplification`：限定改动范围与“新成员更快理解”可读性测试（`simplify` 概念）。

**未采纳**：`oh-my-openagent` 的任何内容（等待 license/安全复核）；`cli-review`（外部 Greptile + 远程脚本安装）；工具专属 `clonedeps`/`codemap`/`setup-ts-deep-modules`（自定义状态目录/外部依赖/脚本）；重复的 `worktrees`/`simplify`/`using-superpowers` 技能；长文写作/teach/triage/wayfinder/wizard/software-factory 与宿主专属细节等超出通用核心的内容。不打包外部脚本/文本；在 `packs/NOTICE.md` 更新来源署名。

## 后果

- 现有技能获得更强的证据路径规划、反锚定、step-back、文档站、隔离产物发布与诊断标准，且技能/角色/专家团计数不变（48/27/10）。
- 高风险/非宽松许可仓库内容被排除并记录；未来扫描可在其 license/风险变化时重新评估。
- `.agents/kit.lock` 刷新技能/规则内容哈希；新增标记测试守护已采纳概念。
