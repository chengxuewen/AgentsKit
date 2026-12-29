# ADR-0051：角色字段能力元数据与丢失策略

- 状态：已接受（2026-12-29；PolyOrch 上游反馈试点的实现进行中）
- 相关：[ADR-0019](0019-packs-install-and-multihost-adapters.md)、[ADR-0021](0021-post-review-hardening.md)、[ADR-0050](0050-root-document-ownership-and-budget.md)

## 背景

宿主适配器会把角色源文件（`.agents/agents/*.md`）渲染为宿主专用 agent 配置。OpenCode v2 接受固定 frontmatter 字段集（`name`/`description`/`mode`/`model`/`variant`/`hidden`/`color`/`steps`/`disabled`/`permissions`），不承载源 `tools`/`skills` 字段；其他适配器接受 `tools`/`skills`/`permission` 并丢弃未知字段。静默丢字段会隐藏源意图与生成宿主输出之间的差异。现有项目默认必须保持生成角色卡逐字节一致。

## 决策

1. 暴露确定性的按宿主角色字段能力元数据（`role_field_capabilities(host_kind)`）：支持字段以及映射源字段（例如 `read_only` 映射为 OpenCode v2 `permissions` 或 CodeBuddy/Qoder 工具过滤加 `permission`）。
2. 在 `.agents/targets.json` 增加可选 `role_fields` 配置：
   - `policy`：`warn`（默认）、`preserve`、`strict` 或 `off`。
   - `warn`：生成输出保持不变；对宿主未承载的非空源角色字段发出 `ROLE_FIELD_DROPPED` warning finding。
   - `strict`：同一诊断提升为 error，使 `check` 失败。
   - `preserve`：生成 frontmatter 保持不变，并在生成角色卡正文追加确定性的 `Preserved role fields` 区块，写入被丢弃的源字段/值。
   - `off`：不诊断也不保留。
3. 能力元数据与策略通过共享 `render_agent_card_with_diagnostics` 路径作用于所有宿主适配器；诊断指向源角色路径并写明宿主 kind 与丢弃字段。空值不上报。
4. 默认 `warn`/`strict`/`off` 不改变生成输出；不新增命令树或网络行为。角色刻意携带可移植元数据的项目可设置 `off`（AgentsKit 自举 targets 即如此设置，以保持自身零 finding 自检）。

## 后果

- 默认 `warn` 在不使 `check` 失败的前提下暴露隐藏字段丢失；`strict` 可让项目阻止有损转换；`preserve` 可在没有原生字段的宿主上保留可见信息。
- 上游自举 targets 设置 `role_fields.policy = "off"`，因为全部内置角色都携带可移植 `tools`/`skills` 元数据；其他项目自选策略。
- 状态输出 `config.role_fields` 暴露解析后的策略。
