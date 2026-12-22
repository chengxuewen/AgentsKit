# ADR-0032：单人完整产品交付流程预设

- 状态：Accepted（2026-12-22，owner 需求驱动的预设完善；扩展 ADR-0018 profile 选择；前端流程由 ADR-0033 扩展）
- 关联：[ADR-0017](0017-built-in-preset-library.md)、[ADR-0018](0018-preset-expansion-phase-two.md)、[ADR-0029](0029-single-source-preset-authoring-under-dot-agents.md)、[docs/zh-CN/09-preset-landscape.md](../09-preset-landscape.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

单人开发需要从想法到上线的连贯流程：需求/规格 → API 与接口边界 → 前端 UI 工程 → 增量实现 → 浏览器/DevTools 测试 → 打包上线。内置核心已具备等价技能（`spec-driven-development`、`api-interface-design`、`frontend-design`、`incremental-implementation`、`browser-testing`、`shipping-and-launch`），但内容深度不一，常见工作流别名（`api-and-interface-design`、`frontend-ui-engineering`、`browser-testing-with-devtools`）没有清晰映射，也缺少显式的六阶段路由与聚焦单人的 profile。

## 决策

1. **保留规范技能名**，避免破坏 pack id、profiles、`kit.lock` 账本与已安装消费方项目。在 `skill-router`、`rules/common/skill-guide.md` 与目录文档中记录别名到规范名的映射，而不是新增重叠的重复技能。
2. **增强现有 6 个技能**：
   - `spec-driven-development`：把想法整理为 `requirements.md`、`design.md` 与有序 `tasks.md`，含需求/任务追踪与验收标准。
   - `api-interface-design`：实现前先梳理调用方/被调用方、模块/数据边界、不变量与契约，检查兼容性与契约测试。
   - `frontend-design`：前端 UI 工程，采用可复用组件/设计系统、token、布局、状态与真实浏览器验证，而非固定模板。
   - `incremental-implementation`：小块垂直切片，完成后立即验证，失败即停机排查。
   - `browser-testing`：真实浏览器/DevTools 流程，模拟点击/输入，检查控制台/网络，并在失败时保留日志/截图/trace 作为上线前证据。
   - `shipping-and-launch`：上线前核对环境变量、可复现构建、回滚方案/负责人/触发条件与上线后证据。
3. **显式暴露流程**：`skill-router` 与 `rules/common/skill-guide.md` 路由六阶段；`feature-delivery-team` 纳入全部 6 个技能，单人可按同一顺序执行而无需启动所有角色。
4. **新增 `product-delivery` profile**（`packs/profiles/product-delivery.json`），打包 `rules/common`、`rules/web`、6 个主流程技能、质量/安全支持技能与记忆模板。在 `minimal`/`backend-security` 包含 `feature-delivery-team` 时补齐其新引用技能，保持既有 profiles 引用闭合。
5. **校验与文档**：`tests/test_presets.py` 强制 profile 包含、团队组成、别名映射与技能关键内容；catalog/index 摘要、中英文档与 memory 同步更新。内置核心计数保持不变（46 技能、26 角色、10 专家团）。

## 后果

- 单人获得显式可安装 bundle 与可发现的阶段顺序，同时不破坏既有技能 id、不新增重叠技能。
- 专家团与单人路径共享同一技能序列；宿主仍为声明式且无需改动。
- profile 数量由 5 增至 6；使用显式 profile 名的消费方不受影响。
