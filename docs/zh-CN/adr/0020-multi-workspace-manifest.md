# ADR-0020：显式多工作区 manifest 与根聚合渲染

- 状态：Accepted（2026-12-21，用户逐项裁决）；由 [ADR-0021](0021-post-review-hardening.md) 澄清与扩展
- 关联：[ADR-0016](0016-self-governance-non-mcp-transition.md)、[ADR-0019](0019-packs-install-and-multihost-adapters.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

子模块父子仓布局（如 `ms_rtc` + `3rdparty/MediaServo`）此前只能靠单跳 P-mode 参数；更深层嵌套（`MediaServo/deck`）只有只读 `check --nested` 报告。项目需要显式的多级规则/技能/角色/团队/MCP/记忆协作，不复制到各仓库、不写子模块源/宿主生成层，也不靠目录扫描猜关系。

## 决策

1. **集中显式 manifest**：工作区根声明 `<root>/.agents/workspace.json`（schema 1）。`members[]` 包含根条目（`path: "."`、`parent: null`、`inherit: []`）和所有子/孙成员，含 `id`、工作区相对 `path`、`parent` id 与显式 `inherit` 面列表（`mcp`、`rules`、`skills`、`agents`、`teams`）。默认不继承；继承沿父节点解析视图按边传播。非法 id/路径、重复、缺失成员/.agents、未知父级、多根/缺根、循环、路径逃逸与深度 > 16 均校验失败。
2. **成员最低要求与只读子节点**：每个成员必须有 `.agents/`；`.agents/targets.json`/`mcp.json` 可选（治理源节点）。根拥有全部宿主声明和生成层；workspace 命令绝不写子成员 `.agents/` 或子宿主生成层。
3. **优先级**：节点自身解析视图/查询遵循 catalog < 祖先链（根→…）< 节点自身 `.agents/` < 宿主覆盖层；同名项以本地优先并报告 shadow warning。根生成层聚合所有成员治理源，更深/更具体成员覆盖更浅成员；同深度成员对同一相对路径内容不同则报错 `WORKSPACE_CONFLICT`。MCP 归根宿主所有：非根成员 MCP 配置按深度合并，根 `.agents/mcp.json` 最后应用为最高覆盖。
4. **记忆边界**：各节点只写自己的 `.agents/memorys/`；祖先在 `workspace list`/`workspace check --json` 中只读摘要/引用展示，不复制、不自动合并；显式提升留作后续。
5. **CLI**：新增 `agents-kit workspace list|validate|check|sync`，支持 `--repo`、`--json`（list/validate/check/sync）、`--node`（list/check；sync 仅接受根 id）与 sync `--dry-run`/`--diff`。现有单项目 `sync`/`check` 不变且不自动探测 manifest。
6. **fail-closed**：`workspace validate`/`workspace check` 有 error 退出 1；`workspace sync` 遇 manifest/路径/循环/深度/冲突 error 拒绝写入（退出 2）。`workspace check` 额外运行成员级 `skills`/`rules`/`memory` 门禁并校验根生成层 adapter/MCP 漂移。聚合工作区源不支持 symlink 投递。
7. **工作区 finding 代码**：`WORKSPACE_MEMBER_INVALID`、`WORKSPACE_DUPLICATE_ID`、`WORKSPACE_DUPLICATE_PATH`、`WORKSPACE_ROOT_MISSING`、`WORKSPACE_ROOT_MULTIPLE`、`WORKSPACE_ROOT_PATH`、`WORKSPACE_ROOT_INHERIT`、`WORKSPACE_PARENT_MISSING`、`WORKSPACE_CYCLE`、`WORKSPACE_DEPTH_EXCEEDED`、`WORKSPACE_PATH_ESCAPE`、`WORKSPACE_MEMBER_MISSING`、`WORKSPACE_AGENTS_MISSING`、`WORKSPACE_FILE_UNREADABLE`、`WORKSPACE_CONFLICT`、`WORKSPACE_SHADOWED`（warning）、`WORKSPACE_MCP_INVALID`、`WORKSPACE_TARGETS_INVALID`、`WORKSPACE_ROOT_TARGETS_MISSING`，以及既有 gate/MCP/`ADAPTER_*` 代码。

## 后果

- 多级子模块工作区可确定性校验，根壳获得统一聚合的 OpenCode/CodeBuddy/Qoder/MCP 生成层，同时不触碰子模块源。
- `workspace list --json` 展示各节点解析来源与只读祖先记忆摘要；`workspace check --node` 用于成员诊断，完整 check 校验根生成层。
- 不引入第二配置树：manifest 位于 `.agents/`，`.agents/` 仍是唯一真源。
- 后续：显式共享记忆 promote、工作区级 upgrade/lock 账本、必要时更细的 per-node 宿主所有权。
