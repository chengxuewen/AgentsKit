# 11 · 分层工作流架构

[English](../11-workflow-layering.md) | 简体中文

本文说明 [ADR-0037](adr/0037-layered-workflow-entry-skills.md) 采用的两层技能模型：少量场景工作流前台 + 完整专项技能库后台。

## 为什么分层

内置库有意保留深入、可复用的专业知识。把所有专项技能都平铺为同等主入口会带来不必要的选择成本：

- 用户必须记住很多专项技能名才能找到当前任务入口；
- 触发描述重叠会让自动选择更嘈杂；
- 根 `AGENTS.md` 的长平铺索引淹没了常见路径；
- 路由/别名在多个指南与目录中重复维护。

把所有内容合并成少数巨型技能也不可取：巨型技能会加载无关指令、触发范围过宽、复制维护成本高且难以测试。采用的模型是 **小前台、深后台**：

```text
用户意图
   │
   ▼
工作流入口技能（tier: workflow）       ← 8 个场景入口
   │  显式阶段计划 + 加载契约
   ▼
按需加载专项技能                        ← 现有 48 个原子技能
   │
   ▼
角色 / 专家团 / 规则 / 门禁             ← 执行与安全边界
```

## 入口工作流

| 入口工作流 | 适用场景 | 必需专项技能 |
|---|---|---|
| `deliver-feature` | 从想法到验证交付的功能/产品变更 | `brainstorming`、`spec-driven-development`、`writing-plans`、`incremental-implementation`、`test-driven-development`、`verification-before-completion`、`shipping-and-launch` |
| `review-change` | 合并前 review diff/分支 | `requesting-code-review`、`receiving-code-review`、`code-simplification`、`verification-before-completion` |
| `debug-fix` | Bug、崩溃、失败测试或回归 | `systematic-debugging`、`test-driven-development`、`verification-before-completion` |
| `refactor-architecture` | 简化代码或重塑模块边界 | `codebase-design`、`code-simplification`、`incremental-implementation`、`verification-before-completion` |
| `ui-delivery` | 构建/打磨带无障碍浏览器证据的 UI | `frontend-design`、`accessibility-engineering`、`browser-testing`、`verification-before-completion`、`shipping-and-launch` |
| `security-release` | 安全审查或发布准备 | `security-hardening`、`verification-before-completion`、`shipping-and-launch` |
| `research-decide` | 研究并形成设计/决策 | `research`、`brainstorming`、`domain-modeling`、`documentation-and-adrs` |
| `docs-governance` | 文档/ADR/记忆/Agent 治理 | `documentation-and-adrs`、`doc-audit`、`repo-audit`、`self-governance` |

### 入口技能包含什么

每个入口技能刻意保持轻薄，只包含：

1. **用户可见计划**：先播报工作流与阶段；每个阶段开始时点名专项技能；允许显式跳过/覆盖。
2. **阶段流程**：有序阶段及加载各专项技能的条件。
3. **加载契约**：阶段开始时才读取专项 `SKILL.md` 并完整遵循；不把专项细节复制进入口。
4. **停止/升级**：停止条件、审批门禁，以及不匹配时回退到 `skill-router`/`using-skills`。

这是显式编排契约，而非隐式递归调用。模型/宿主可以检查需要哪些专项技能以及何时加载。

## 元数据契约

工作流技能声明两个可选 frontmatter 字段（现有技能默认是专项技能）：

```yaml
---
name: review-change
tier: workflow
description: "Use as the default entry workflow ..."
requires: [requesting-code-review, receiving-code-review, code-simplification, verification-before-completion]
---
```

| 字段 | 值 / 规则 |
|---|---|
| `tier` | `workflow` 或 `specialist`；省略默认 `specialist` |
| `requires` | 规范技能名；`workflow` 必填（>=1），引用必须存在、不能自引用、工作流只能依赖专项技能（最多两层）；专项技能不得声明 `requires` |

`packs/index.json` 为机器可读选择与 pack 安装镜像工作流元数据：

```json
{
  "id": "skills/review-change",
  "kind": "skill",
  "path": "skills/review-change/SKILL.md",
  "category": "workflow",
  "tags": ["entry", "workflow"],
  "tier": "workflow",
  "requires": [
    "skills/requesting-code-review",
    "skills/receiving-code-review",
    "skills/code-simplification",
    "skills/verification-before-completion"
  ],
  "summary": "..."
}
```

skills 门禁校验 frontmatter；`tests/test_presets.py` 校验 index/frontmatter 一致、描述预算/唯一性和 profile 闭包。

## 安装与 Profiles

`agents-kit packs install` 会递归展开工作流依赖：

```bash
agents-kit packs install skills/review-change
# 安装 review-change + requesting-code-review + receiving-code-review
# + code-simplification + verification-before-completion
```

Profiles 包含入口工作流及全部必需专项技能。可用 profile 获得精选起点：

```bash
agents-kit packs install minimal
agents-kit packs install standard
agents-kit packs install product-delivery
agents-kit packs install frontend
agents-kit packs install backend-security
agents-kit packs install full
```

内置 profiles 是引用闭合的：包含工作流技能时必须包含其 `requires` 中全部技能。消费方仍可单独安装专项技能；直接调用专项技能与旧别名保持有效。

## 用户体验原则

- **记住少量动词，保留深度库**：用户通常选择 8 个工作流之一；如果明确知道需要什么，也可直接点名专项技能。
- **渐进披露**：工作流元数据很小；专项正文只在阶段开始时加载。
- **编排可见**：Agent 播报工作流和加载的专项技能，跳过的阶段说明原因。
- **显式覆盖**：用户可跳过阶段、缩短流程或直接调用专项技能；工作流不困住用户。
- **安全回退**：意图模糊或组合未列出时，`skill-router`/`using-skills` 推荐最小匹配。
- **根索引顺序**：生成的 `AGENTS.md`/`AGENTS.zh-CN.md` marker 先列工作流入口技能，再列专项技能。
- **CLI 可发现性**：`agents-kit -h` 解释分层模型、profiles 与工作流依赖自动安装；`--lang zh-CN -h` 提供本地化版本。

## 维护规则

- 优先扩展现有专项技能，再考虑新增技能。
- 只有当重复出现的端到端意图跨越多个专项技能时才新增工作流入口。
- 工作流正文保持短小（只编排），描述强触发且唯一，入口数量保持克制（当前 8 个）。
- 同步更新 `.agents/`（单源）、`packs/index.json` 摘要/元数据、profiles、文档/镜像、测试与自举账本。
- 不引入隐式多层自动调用；保持两层契约可检查、可测试。
- 入口工作流修改 `requires` 时，同步更新 index 元数据、受影响 profiles、自举 `.agents/targets.json`，重跑 `packs install --declared`、`sync` 与完整验证。
