# ADR-0016：自治理非 MCP 表面的过渡策略（手工 + 轻量校验）

- 状态：Accepted (2026-12-21，用户逐项裁决通过)；v0.3 marker 渲染已由 [ADR-0021](0021-post-review-hardening.md) 实现
- 相关：[docs/zh-CN/adr/0006-commit-conventions-and-self-governance.md](0006-commit-conventions-and-self-governance.md)、[AGENTS.zh-CN.md](../../../AGENTS.zh-CN.md)、[.agents/memorys/decisions.md](../../../.agents/memorys/decisions.md)

## 背景

本仓库 `.agents/rules`、`.agents/skills`、`.agents/agents`、`.agents/memorys` 以及 `AGENTS.md`/`AGENTS.zh-CN.md` 的 `agents-skills`/`agents-memory` marker 区域目前为手工维护（已标注），因为 `sync` 只渲染 MCP 层，`drift/skills/rules/memory/nested` gates 仍是骨架。立刻实现完整非 MCP 渲染会分散 v0.2 P0 加固精力且数据模型未定；永久手工又违背产品“单一真源/自动渲染”价值。

## 决策

采用分阶段过渡：

1. **v0.2**：保留 `AGENTS.md`/`AGENTS.zh-CN.md` marker 区域手工维护并明确标注为过渡；增加最小自治理校验/检查：技能 `SKILL.md` frontmatter（`name`、`description`）、memory 文件存在、AGENTS markers 成对且引用链接可解析、`.agents/targets.json` packs 声明与 kit `packs/` 实际一致（修正 `skills/self-governance` 不一致）。
2. **v0.3**：在 RenderPlan/Adapter 管线统一后，实现完整确定性非 MCP 渲染（技能索引、memory digest、AGENTS marker 区域、rules/CONSTRAINTS 引用）与 drift 校验；替换手工过渡说明。
3. 过渡期不新增手工维护的“生成表面”；现在不删除 markers（它们提供有用的 Agent 摘要，且模板/协议已引用）。

实现与测试纳入加固/路线图批次；当前手工 markers 在 v0.2 校验落地、v0.3 渲染替换前保持不变。

## 后果

- 保持 P0 加固优先级，同时通过轻量 gate 防止坏链接/frontmatter/pack 不一致。
- v0.2 期间 `.agents/` 与 AGENTS 摘要可能存在语义漂移（手工重复），文档/memory 必须明确说明直到 v0.3。
- 未来非 MCP 渲染复用与 MCP 相同的 RenderPlan/drift 路径，减少返工。
