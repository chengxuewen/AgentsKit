# ADR-0041：显式工作区记忆 promote

- 状态：Accepted（2026-12-23，ADR-0020 工作区记忆 backlog 后续）
- 相关：[ADR-0020](0020-multi-workspace-manifest.md)、[ADR-0026](0026-memory-architecture.md)、[ADR-0040](0040-workspace-init-and-adopt.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)、[docs/zh-CN/12-cli-reference.md](../12-cli-reference.md)、[docs/zh-CN/10-memory-architecture.md](../10-memory-architecture.md)

## 背景

ADR-0020 保持各工作区成员的 `.agents/memorys/` 仅在本地可写，祖先记忆在 `workspace list`/`workspace check --json` 中只读展示，并有意禁止自动跨节点复制/合并。因此在根/祖先与子/兄弟成员之间共享记忆没有显式路径：用户只能手动复制内容，容易覆盖本地笔记或重复追加段落。工作区 backlog 记录了“显式共享记忆 promote”，同时要求保持默认只读摘要与 fail-closed 工作区边界。

## 决策

1. **专用显式命令。** 新增 `agents-kit workspace promote-memory --from MEMBER --to MEMBER --files LIST [--mode merge|copy] [--force] [--write] [--diff] [--json] [--repo PATH]`。它是唯一允许写入目标成员（除根外）记忆文件的 workspace 命令；`workspace list/validate/check/sync` 对祖先记忆保持只读，绝不自动复制/合并。源与目标必须是有效 manifest 中不同的合法成员（祖先→子节点共享、子节点→祖先 promote、兄弟复制/合并均由调用方显式选择）。
2. **安全文件选择与输入校验。** `--files` 必填，接受逗号分隔的简单 `.md` 文件名（带或不带 `.md`），按 `^[A-Za-z0-9][A-Za-z0-9_.-]*\.md$` 校验；路径分隔符/`..`/隐藏文件均拒绝。每个源 `.agents/memorys/<name>` 必须是真实、非 symlink、非空的 UTF-8 文件。执行前工作区校验必须无错误。源成员只读；仅目标成员的 `.agents/memorys/<name>` 会被规划写入。
3. **merge 与 copy 模式。** `--mode merge`（默认）在目标缺失时创建，已包含完全相同的源文本时保持不变（幂等），否则以确定空行分隔追加源文本。`--mode copy` 创建/保留一致目标，不同目标仅在显式 `--force` 时替换，否则报告冲突。任何冲突（含非普通/不可读 UTF-8 目标记忆路径，或 copy 未加 `--force` 覆盖）都会阻止整次操作、零写入并退出 `1`。
4. **默认只读规划，显式事务写入。** 不带 `--write` 时只返回只读规划（`would_write`，`--diff` 输出差异，不改文件系统）。带 `--write` 且无冲突时通过带 guard 的事务 `RenderPlan`（失败备份回滚）应用，遵循目标成员相对路径的 `forbidden_paths`（`.agents/memorys/<name>`）与根 `forbidden_paths`（工作区相对路径）。只写目标记忆文件，不触碰源/目标配置、宿主层、manifest、`.agents/kit.lock` 或生成层。
5. **JSON 与退出码。** JSON 含 `repo`、`from`、`to`、`mode`、`force`、`write`、`ok`、`applied`、`files[]`（`name`、`source_path`、`target_path`、`action`，可选 `reason`；动作 `create`/`update`/`unchanged`/`conflict`）、`counts`、`conflicts[]`、`diff`、`would_write[]`、`written[]`。干净规划/应用（含无变化）退出 `0`，冲突（零写入）退出 `1`，manifest/校验/参数/源文件/guard 错误退出 `2`。人类输出本地化（en/zh-CN），打印逐文件动作、冲突、写入/将写入行与 check 提示。
6. **边界。** promote 不删除/重命名记忆文件，不隐式修改祖先只读摘要，不替代 `memory_propose` staging（仍要求显式审核），也不新增锁、daemon 或后台同步。已有工作区除非显式执行带 `--write` 的命令，否则保持不变。

## 后果

- 用户获得显式、确定且幂等的方式把根/祖先共享记忆传播到子节点，或将子节点记忆向上/横向 promote，同时保留本地所有权与默认只读摘要。
- copy 覆盖必须 `--force`；冲突 fail-closed；写入事务化并受 guard 保护；源成员不被修改。
- 默认 `workspace list/check/sync` 行为与单项目记忆边界保持不变。
- 剩余 backlog：上游 AGENTS worker 协调（工作区级 upgrade/lock 记账已由 ADR-0042 实现；持久化崩溃恢复已由 ADR-0043 实现）。
