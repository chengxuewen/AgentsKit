# ADR-0050：根文档所有权与预算控制

- 状态：已接受（2026-12-29；PolyOrch 上游反馈试点的实现进行中）
- 相关：[ADR-0021](0021-post-review-hardening.md)、[ADR-0027](0027-minimal-memory-backend-integration.md)、[ADR-0046](0046-mcp-guidance-and-usage-audit.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

AgentsKit 会向现有根文档渲染 `agents-skills`/`agents-memory`/`agents-mcp` marker 区域，并在记忆或 eligible MCP 活跃时创建最小 `AGENTS.md`。完整技能表和完整记忆摘录可能无限增长；一次 PolyOrch 消费者运行生成了 27,338 字节的 `AGENTS.md`，超过该项目 16,384 字节的常驻上下文预算。拥有自有紧凑 hub 生成器的项目也需要保留部分 marker 的项目所有权，避免 AgentsKit 改写或做漂移检查。现有项目除非主动启用，否则生成输出必须保持逐字节一致。

## 决策

1. 在 `.agents/targets.json` 增加可选顶层 `root_docs` 配置（全部字段可选；缺省字段保持当前行为）：
   - `markers`：把逻辑角色 `skills`/`memory`/`mcp` 映射到 marker 名称的对象；默认为 `agents-skills`/`agents-memory`/`agents-mcp`；名称必须匹配 `[A-Za-z0-9][A-Za-z0-9_.-]*`，跨角色唯一，并在校验失败时 fail-closed。
   - `managed`：`["skills","memory","mcp"]` 的有序唯一子集，默认全部三个；角色未被管理的 marker 不由 AgentsKit 渲染、追加、替换、做配对检查或做漂移检查。`managed: []` 表示该项目关闭根文档管理。
   - `skills_summary`：`"full"`（默认）或 `"compact"`；compact 在生成的技能表中将技能描述截断为 80 字符加 `...`，同时保留链接及工作流/专项分组。
   - `max_bytes`：每个生成/kit 受管根文档的可选正整数字节预算；当现有受管根文档超限时，`check` 报告 `ROOT_DOC_BUDGET_EXCEEDED`。
2. 将 `memory.digest` 扩展 `"compact"`（除 `off`/`tiny`/`full` 之外）：仅渲染标题和规范记忆文件链接，不含记忆摘录。省略 `memory` 保持旧版 `full`；活跃 backend 默认保持 `tiny`。
3. Marker 生命周期、自定义 marker 配对检查、最小文档渲染、漂移检查以及 workspace sync/check 共用同一份 `root_docs` 规格。畸形或重复的受管 marker 仍 fail-closed；未受管的项目 marker 被 AgentsKit 忽略。
4. 不新增 CLI 命令树、记忆引擎、daemon 或网络行为。

## 后果

- 省略 `root_docs` 且使用既有 digest 值的项目保持根文档生成结果与检查逐字节一致。
- 项目可主动启用项目自有 marker、项目 marker 名称、紧凑技能摘要/指针式记忆摘要与字节预算；只有配置后 `check` 才报告新的预算诊断。
- PolyOrch 现有 marker 绕行方案可在后续试点收尾证明上游选项已覆盖后再迁移；本决策不隐含自动迁移。
- 状态输出 `config.root_docs` 暴露解析后的有效配置。
