# ADR-0052：可选结构化记忆模板与检查

- 状态：已接受（2026-12-29；PolyOrch 上游反馈试点的实现进行中）
- 相关：[ADR-0026](0026-memory-architecture.md)、[ADR-0027](0027-minimal-memory-backend-integration.md)、[ADR-0050](0050-root-document-ownership-and-budget.md)

## 背景

AgentsKit 的 MemoryGate 只检查五个规范 Markdown 记忆文件存在、可读且非空。较大的项目会维护结构化记忆：唯一 ID（C/D/PIT）、追加式决策分块与生成索引、本地引用解析、大小预算、证据声明，以及根文档摘要新鲜度。这些检查必须可选、离线、仅用 Markdown，且不得引入记忆引擎、daemon、存储依赖或 CLI 子命令树。

## 决策

1. 新增 `packs/memorys/history-archive.md` 模板，并在 `packs/memorys/README.md` 与 `packs/memorys/decisions.md` 记录可选结构化记忆约定；更新 `packs/index.json`/profiles 与预设测试。默认 `init --memory` 行为保持不变。
2. 在 `.agents/targets.json` 增加可选顶层 `memory_lint` 配置：
   - `profile`：`off`（默认）或 `structured`。
   - `allow_ids`：本地引用解析接受的外部 ID 可选列表（默认 `[]`）。
   - `evidence_lint`：可选布尔值（默认 `false`），要求声明句写明命令/测试/证据。
   - `max_status_bytes`（默认 8000）、`max_file_bytes`（默认 262144）、`max_chunk_entries`（默认 64）：正整数值上限。
3. 当 `profile = "structured"` 时，MemoryGate 额外报告：
   - `MEMORY_DUPLICATE_ID`：活跃记忆与决策分块间重复的 `## C<n>`、`## PIT-<n>` 或 `## D<n>:` ID；
   - `MEMORY_CHUNK_RANGE`：`decisions/D<start>-D<end>.md` 分块范围倒置或条目超出文件名范围；
   - `MEMORY_INDEX_STALE`：存在分块或 `decisions/INDEX.md` 时，索引缺失或遗漏分块文件名/决策 ID；
   - `MEMORY_SIZE_EXCEEDED`：超出配置的状态/文件/分块条目数上限；
   - `MEMORY_DANGLING_REFERENCE`：代码区间/围栏外未解析的 `C<n>`/`D<n>`/`PIT-<n>` 引用（allowlist 接受）；
   - `MEMORY_UNEVIDENCED_CLAIM`（仅 `evidence_lint: true`）：声明句缺少反引号/命令/测试证据；
   - `MEMORY_DIGEST_STALE`：根文档受管 memory marker 与当前记忆按已配置 `memory.digest` 模式渲染的内容不一致。
4. 默认 profile `off` 保持所有现有 MemoryGate findings；不新增 CLI 命令树或运行时依赖。状态 `config.memory_lint` 暴露解析后的策略。

## 后果

- 项目可主动启用结构化记忆检查，同时保持 Markdown 规范源与离线行为。
- 现有项目和默认模板不受影响；history archive 模板已进入索引和 standard/full profiles，但不会强制 `init --memory` 安装。
- 分块/索引新鲜度检查要求项目在改动归档决策后重新生成 `decisions/INDEX.md`；未启用结构化检查的项目不受影响。
