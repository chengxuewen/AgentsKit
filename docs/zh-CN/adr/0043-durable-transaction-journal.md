# ADR-0043：持久化事务日志与崩溃恢复

- 状态：Accepted（2026-12-23，ADR-0039 与 ADR-0042 的升级/事务后续）
- 相关：[ADR-0039](0039-upgrade-plan-and-3way-contract.md)、[ADR-0042](0042-workspace-upgrade-and-lock-ledger.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)、[docs/zh-CN/12-cli-reference.md](../12-cli-reference.md)、[docs/zh-CN/13-configuration-reference.md](../13-configuration-reference.md)

## 背景

多文件写入、sync、upgrade、workspace upgrade 与其他受 guard 写入使用内存中的 `ApplyTransaction`，其备份位于私有临时目录。已捕获的 IO/guard/中断失败可以回滚，但进程终止或写入之间的崩溃不会留下可供后续进程恢复的持久化记录，`check` 也无法提示操作者中断的写入需要恢复。约束要求仅使用 Python 3.8+ 标准库，且不引入 daemon、数据库、锁服务或网络依赖。

## 决策

1. **仓库内预写日志。** `ApplyTransaction` 将原始快照保存在仓库内持久化日志 `.cache/agents-kit/transaction/`（`journal.json` + `backup-N.bin`），绝不放在 `.agents/`。在首次修改前校验路径，将原始文件/symlink/mode 复制进 `schema: 1` 清单，含 `transaction_id`、`state: "active" | "committed"`、有序 `entries[]`（`path`、`kind: missing|file|symlink|directory`；file 条目附加 `backup`、`mode`、`sha256`、`size`；symlink 条目附加 `link`）与 `created_dirs[]`。备份文件和原子替换的清单在写入前 fsync；调用方（`apply_plan`、单项目 `upgrade`、`workspace upgrade`）在首次修改前 prepare 全部变更的写入/删除/账本路径，新建父目录在创建前记录。日志路径拒绝绝对路径/穿越/盘符/冒号/越界及与日志目录冲突的路径；日志祖先目录不得为 symlink。
2. **提交、回滚与恢复语义。** 已捕获失败立即从日志回滚（文件、symlink、mode、移除新建文件/空目录，内容已匹配时跳过）。成功完成后持久化把清单标记为 `committed` 再移除日志；残留 committed 日志只需清理、绝不恢复文件。若回滚不完整，保留 active 日志与备份并 fail-closed 供重试。存在 active/残留日志时新写入事务拒绝启动，并提示运行 `agents-kit recover --write`。
3. **显式 recover 命令。** 新增 `agents-kit recover [--write] [--json] [--repo PATH]`（默认只读规划）。它先校验清单 schema、安全路径与 active 备份大小/SHA-256；active 日志报告 `present`、`state`、`transaction_id`、带 `path`/`kind`/`action` 的 `entries[]`、`created_dirs[]`、`would_restore[]`、`would_remove_dirs[]`；`--write` 按逆序恢复条目、移除空的新建目录、校验备份哈希并清理日志（`restored[]`、`removed_dirs[]`、`cleaned: true`）。committed 日志仅清理（`would_cleanup`/`cleaned`）。清单损坏、路径不安全、备份 symlink/缺失或备份哈希/大小不匹配时 fail-closed 退出 2，文件与日志保持不动供检查；无清单的孤立日志目录仅在 `--write` 时清理（`orphan_cleaned: true`）。恢复幂等，且 `check`/`sync`/`upgrade` 绝不隐式触发恢复。
4. **只读检测。** `drift` 门禁与 `workspace check` 对 active 或残留 committed 日志报告 `TRANSACTION_JOURNAL_PENDING`（error，路径 `.cache/agents-kit/transaction/journal.json`，成员根带工作区前缀），对损坏/不安全日志报告 `TRANSACTION_JOURNAL_INVALID`；`check` 保持只读，绝不恢复文件。`status`/`doctor` 保持只读且不变。
5. **边界。** `.cache/agents-kit/` 是可丢弃运行期状态，不是第二套配置源；仓库应忽略它（AgentsKit 仓库已忽略 `.cache/agents-kit/`，`init --memory` 会为记忆后端项目添加该忽略行）。不引入 daemon、数据库、后台清扫器、并发写入锁/租约或网络调用；恢复假设同时没有活跃写入者。断电语义通过文件/目录 fsync 尽力保证；经过测试的契约是进程死亡恢复。剩余 backlog：上游 AGENTS worker 协调、已知注册表之外的显式模板跟踪与远程/共享 packs。

## 后果

- 中断的多文件写入可在新进程中确定性检查与恢复；`check` 在下一次写入前提示待恢复日志，恢复前会校验活跃备份完整性。
- 已捕获失败仍正常清理；回滚不完整或进程死亡则留下可恢复、fail-closed 的日志，而非静默半写状态。
- 日志有意保持临时且被 git 忽略；`.agents/` 不保存运行期状态，并发 worker 仍需显式协调，不能共享同一日志。
