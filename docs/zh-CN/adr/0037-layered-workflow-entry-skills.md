# ADR-0037：分层工作流入口技能

- 状态：Accepted（2026-12-22，owner 批准分层混合方案）
- 关联：[ADR-0017](0017-built-in-preset-library.md)、[ADR-0018](0018-preset-expansion-phase-two.md)、[ADR-0029](0029-single-source-preset-authoring-under-dot-agents.md)、[ADR-0032](0032-solo-product-delivery-workflow-presets.md)、[docs/11-workflow-layering.md](../../zh-CN/11-workflow-layering.md)

## 背景

内置库已增长到 48 个专项技能，另有角色、专家团、规则与工作流别名。这些知识很有价值，但把所有专项技能都作为平级主入口会带来选择过载、触发描述重叠、根 `AGENTS.md` 技能索引过长以及路由元数据多处维护。另一方面，把专项技能合并成少数大技能会造成巨型提示词、触发范围过宽、无关上下文加载以及维护/测试困难。

owner 批准 **小前台、深后台** 模式：少量场景工作流入口按需编排现有专项技能。自动调用必须显式、可见、可测试，而不是依赖隐式的深层递归技能调用。

## 决策

采用两层技能结构，同时保留所有现有专项技能与别名：

1. **工作流入口技能**（`tier: workflow`）：8 个短小、按意图命名的入口：
   - `deliver-feature`：brainstorming -> spec -> plan -> incremental implementation + TDD -> verify -> release prep
   - `review-change`：双轴评审 -> 反馈核实 -> 简化 -> 重新验证
   - `debug-fix`：red-capable 诊断回路 -> 回归测试/修复 -> 验证
   - `refactor-architecture`：代码库设计 -> 简化/深化 -> 增量切片 -> 验证
   - `ui-delivery`：前端设计 -> 无障碍 -> 浏览器证据 -> 验证 -> 发布准备
   - `security-release`：安全加固 -> 验证 -> 发布预检
   - `research-decide`：引用研究 -> 设计树提问 -> 领域语言 -> ADR 文档
   - `docs-governance`：文档/仓库审计 -> 文档/ADR 更新 -> 治理维护
2. **专项技能**（现有 48 个，默认 `tier: specialist`）：保持可独立调用，承载详细流程。
3. **元数据契约**：工作流 frontmatter 声明 `tier: workflow` 与 `requires: [规范技能名]`；`packs/index.json` 同步 `tier` 与 `requires`（pack id 形式 `skills/<name>`）。工作流只编排专项技能（最多两层），专项技能不声明 `requires`。skills 门禁校验层级、引用、自引用与分层关系。
4. **薄编排契约**：每个工作流定义用户可见计划、阶段流程、加载契约（阶段开始时才加载所需专项技能、明确播报、允许显式跳过/覆盖）、回退到 `skill-router`/`using-skills` 以及停止/升级条件。不把专项技能内容复制进入口技能。
5. **依赖闭包与 profile**：`packs install` 递归展开工作流声明的 `requires`，安装工作流包时自动安装所需专项技能包；包含工作流的 profile 必须包含全部必需专项包（测试强制引用闭包）。所有内置 profile 都包含 8 个入口工作流。
6. **展示与体验**：根技能索引先列工作流入口技能，再列专项技能；`using-skills`、`skill-router`、`skill-guide`、`packs/skills/README.md`、README/MANUAL 与 CLI 帮助说明统一的两层模型及直接调用专项技能的回退方式。
7. **治理**：新能力通常补进专项技能；只有当重复出现的端到端意图跨越多个专项技能时才新增工作流入口。控制工作流数量并测试元数据、依赖闭包、目录一致性与触发/描述唯一性。

## 后果

- 技能总数变为 56（8 个工作流入口 + 48 个专项技能）；角色/专家团/规则数量不变。自举 pack 声明增加 8 个工作流包。
- 用户和模型获得少量具名入口，同时保留完整专项技能库；专项技能名与工作流别名保持兼容。
- 工作流行为确定性、可检查，因为入口技能显式写明阶段顺序、所需专项技能与加载条件，而非依赖隐式嵌套调用。
- profile 与 `packs install` 保证选择工作流时带齐必需专项技能，避免“工作流装了一半”。
- 根 AGENTS marker、目录/index、CLI 帮助、文档与测试需要保持同步；校验会尽早暴露缺失元数据或断裂的依赖闭包。
- 这是增量 MINOR 风格协议扩展（可选 `tier`/`requires` frontmatter 与 index `requires` 元数据）；没有工作流元数据的现有消费项目保持默认专项技能行为。
