# ADR-0025：仓库审计加固（安全 prune、二进制 packs、初始化规则物化、status 摘要）

- 状态：Accepted（2026-12-21，owner 指示，跟进 `/repo-audit full`）
- 关联：[ADR-0019](0019-packs-install-and-multihost-adapters.md)、[ADR-0021](0021-post-review-hardening.md)、[ADR-0024](0024-self-hosting-pack-bootstrap.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

全仓审计发现若干边界问题：`sync --prune` 会把无标记的用户自有宿主技能目录与外部 symlink 判为陈旧并删除；`packs install` 仍仅支持文本，而 adapter/workspace 已支持二进制资产与可执行位；`init --languages` 只声明 `rules/<lang>` 而不物化文件（无账本时 `check` 仍通过）；`status --json` 未展示 pack 账本统计；`packs install --adopt --dry-run` 使用已完成时态的覆盖文案。

## 决策

1. **保守陈旧清理**：移除“任何无标记且含 SKILL.md 的宿主技能目录即 stale”的旧回退；仅带 marker 的复制目录、带 header 的文件与指向 `.agents` 的受管软链属于 stale。无标记的用户宿主技能/外部 symlink 会被 `sync --prune` 保留。
2. **二进制/可执行 pack 物化**：`packs install` 以 bytes 读取 pack 资源并通过 `resources.file_mode` 经 `PlannedFile(mode=...)` 保留权限位；可解码的 UTF-8 bytes 仍输出统一文本 diff。目标校验与账本哈希均基于 bytes。
3. **init 物化声明的规则包**：`init` 现在会物化 `targets.packs` 中所有可安装的初始 pack（默认 `rules/common` + `--languages rules/<lang>`），保留 bytes/mode，并在任何写入前拒绝未知语言包。`rules/common` 存在使语言规则链接（`../common/*.md`）可解析，`init -> sync -> check` 直接干净通过。
4. **status pack 摘要**：`status --json` 的 lock 摘要新增 `packs_selected`、`packs_file_count`、`packs_overridden`。
5. **dry-run 文案**：`packs install --adopt --dry-run` 输出 `would keep local override (not recorded)`。

## 后果

- `sync --prune` 不再删除用户自有未标记宿主技能或外部 symlink；kit 拥有的陈旧条目仍需显式 `--prune`。
- `init` 会写入 `.agents/rules/common/**` 与所选语言规则包（仍不写 `kit.lock`、skills/memory 模板或 MCP 生成层；`packs install`/`sync` 仍分离）；文档已更新。
- 未来/可选二进制或脚本 pack 可字节安全物化并在文件系统资源存在时保留可执行位（zip 内嵌资源默认 0o644）。
- 无 CLI schema 破坏；现有测试针对 init 物化调整，并新增覆盖五项修复的回归测试。
