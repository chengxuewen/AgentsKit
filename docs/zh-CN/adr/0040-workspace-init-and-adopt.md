# ADR-0040：工作区 init 与发现式 adopt

- 状态：Accepted（2026-12-23，ADR-0020 的 backlog 后续）
- 相关：[ADR-0020](0020-multi-workspace-manifest.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)、[docs/zh-CN/12-cli-reference.md](../12-cli-reference.md)

## 背景

ADR-0020 引入了显式 `.agents/workspace.json` schema 与 `workspace list/validate/check/sync`，但为既有嵌套/子模块布局创建或采纳 manifest 仍需手写成员 id、路径、父级与继承列表。backlog 记录了缺失的 `workspace init/adopt` 引导路径。发现（discovery）必须保持确定性、工作区内约束与 fail-closed：不得跟随 symlink 成员源、不得覆盖已有 manifest、不得写入子成员树，也不得让单项目命令自动探测工作区模式。

## 决策

1. **`workspace init` 创建仅含根成员的 manifest。** `agents-kit workspace init [--id ROOT_ID] [--dry-run] [--json] [--repo PATH]` 写入 schema 1 `.agents/workspace.json`，仅包含根成员（`path: "."`、`parent: null`、`inherit: []`）。要求已存在的真实根 `.agents/` 目录（非 symlink）；顶层 targets/MCP 配置仍由 `agents-kit init` 创建。拒绝覆盖已有 manifest。根 id 默认取通过校验的仓库目录名或 `root`，也可用匹配 `[A-Za-z0-9][A-Za-z0-9_.-]*` 的显式 `--id`。
2. **`workspace adopt` 发现嵌套 `.agents/` 成员。** `agents-kit workspace adopt [--check|--write] [--id ROOT_ID] [--inherit SURFACES|all|none] [--json] [--repo PATH]` 默认只读（`--check`）；仅当 manifest 不存在时 `--write` 才写入。发现过程遍历非隐藏/非构建目录（跳过 symlink 目录与构建/缓存/pack/模板目录），将包含真实 `.agents/` 目录的目录视为成员，将 symlink `.agents/` 路径记录到 `skipped`，以最近的已发现祖先路径为 parent（否则为根），从叶目录名派生唯一确定 id（冲突时追加 `-2`、`-3`），并在写入前拒绝大小写不敏感的重复成员路径或成员深度 > 16。
3. **继承默认与覆盖。** 对 adopt 生成的子成员，`--inherit` 默认 `all`（`mcp,rules,skills,agents,teams`），使嵌套成员初始共享祖先治理视图；`--inherit none` 写 `[]`；逗号列表只启用指定规范面。根成员始终 `inherit: []`。
4. **已有 manifest 绝不覆盖。** 若 `.agents/workspace.json` 已存在，`workspace adopt` 校验并报告 `manifest_present: true`、`migratable: false`、`valid` 与 findings，不写入；有效退出 `0`，校验有错误退出 `1`，manifest 格式非法或参数非法退出 `2`。已有 manifest 时 `--write` 也是 no-op。
5. **输出、guard 与退出码。** `workspace init` JSON 返回 `repo`、`manifest`、`root_id`、`members`、`dry_run`、`written`；`workspace adopt` JSON 返回 `repo`、`manifest`、`manifest_present`、`migratable`、`valid`、`root_id`、`members`、`findings`、`skipped`、`would_write`、`written`。写入走带 guard 的事务 `RenderPlan`（遵循根 `forbidden_paths`），只触碰 `.agents/workspace.json`；不修改成员 `.agents/`、宿主层、`kit.lock` 或生成层。`workspace init`/`adopt` 成功/报告退出 `0`，已有 manifest 校验有错误退出 `1`，用法/配置/guard 错误退出 `2`。后续 `workspace validate/check/sync` 仍显式执行；单项目 `sync`/`check` 永不自动探测工作区模式。

## 后果

- 既有父/子/孙布局可确定性引导，无需手写 JSON；生成的 manifest 仍是普通显式 schema 1 manifest，可由用户继续编辑。
- 发现过程对 symlink `.agents/`、重复路径与超深布局 fail-closed；已有 manifest 不会被覆盖。
- `workspace init` 为手工维护 manifest 提供最小根起点；`workspace adopt --check` 可安全预览发现结果。
- 边界不变：不做共享记忆 promote、不做工作区级 upgrade/lock 记账、不做首次发现之外的 manifest 合并，也不引入隐藏的第二配置树。
