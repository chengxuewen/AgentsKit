# ADR-0044：复杂特性维护模式与范围治理

- 状态：Accepted（2026-12-23，Phase 2 范围治理；确认 ADR-0001 窄范围定位）
- 相关：[ADR-0001](0001-narrow-scope-agents-kit.md)、[ADR-0003](0003-keep-dot-agents-source-of-truth.md)、[ADR-0020](0020-multi-workspace-manifest.md)、[ADR-0026](0026-memory-architecture.md)、[ADR-0035](0035-external-ecosystem-scan-workflow.md)、[ADR-0043](0043-durable-transaction-journal.md)、[ROADMAP.md](../../../ROADMAP.md)、[packs/EVALUATION.md](../../../packs/EVALUATION.md)

## 背景

AgentsKit 有意保持为 Python 3.8+ 标准库、仓库内治理 CLI（ADR-0001/ADR-0002/ADR-0003）。到 v0.1.0 时，它也已承载三个超出基础渲染/校验的复杂高杠杆子系统：多工作区聚合与锁/升级编排（`workspace`）、持久化事务日志/恢复，以及外部生态扫描工具。它们有用且有测试，但每个子系统都天然容易滑向 ADR-0001 明确拒绝的 daemon、锁/租约服务、后台调度器、插件运行时或控制平面能力。若没有明确维护边界，后续需求会让这些子系统的扩张速度超过其真实性与可维护性。

## 决策

1. **复杂子系统进入维护模式。** `workspace`、持久化事务日志/`recover`、`upgrade` 事务编排与 `ecosystem-scan` 进入维护模式：欢迎 bug 修复、安全加固、正确性/数据丢失修复、文档真相与测试覆盖改进；新增用户级能力或新状态机需要先有经所有者明确批准的新 ADR 才能实现。
2. **不滑向控制平面。** 不得在这些特性名义下引入 daemon、后台 worker、并发写入租约/锁服务、数据库、插件宿主、通用 MCP gateway、LSP bridge、记忆存储引擎或第二套配置树。并发协调仍为明确非目标，除非后续 owner 批准 ADR 修改单写者假设；远程/共享 packs、独立 pack 版本/来源签名与宿主 bridge/exporter 保持所有者决策，不构成隐式 backlog 承诺。
3. **宿主扩展边界。** 不追求通用原生宿主覆盖（例如 40+ 宿主 adapter）。保留已测试适配器（OpenCode/project MCP/CodeBuddy/Qoder）；其他宿主使用 [docs/zh-CN/14-recipes-and-troubleshooting.md](../14-recipes-and-troubleshooting.md) 中 rulesync/Ruler/导入桥接指引，或另行 owner 批准的 adapter ADR。
4. **预设库定期裁剪。** 每个 minor release 前（或至少每季度）基于 [packs/EVALUATION.md](../../../packs/EVALUATION.md) 与最新 `ecosystem-scan` 报告审查内置预设：删除/合并重复、低价值或过时条目；默认 profile 保持精简，可选/领域内容放入 `packs/optional/`；显著移除记录到 CHANGELOG/memory。数量增长本身不是成功指标。
5. **发布与供应链边界。** 发布产物保持可复现标准库构建，带 `SHA256SUMS`、tag/版本校验、完整验证与基于 CHANGELOG 的 release notes。分离签名/attestation/provenance 体系作为 owner 决策评估：不得给核心 CLI 增加第三方运行时依赖；若采纳，应属于发布自动化文档/产物，而非用户运行必需。
6. **变更控制。** 对本 ADR 的任何例外必须记录为新 ADR（或明确修订）并获得所有者批准，包含范围、维护成本、安全/信任边界影响与测试计划。常规修复与文档不需要新 ADR。

## 后果

- 项目保持清晰可审查的边界：现有复杂特性维持可靠，新增能力需求必须经过显式 owner 决策。
- 评审者可拒绝范围扩张（daemon、租约、通用 adapter、远程 pack registry、签名基础设施），除非它来自 owner 批准的 ADR 而非意外路线漂移。
- Backlog 保持诚实：延后想法记录为评估项，而不是被静默当作承诺。
