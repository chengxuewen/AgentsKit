# Architecture Decision Records

[English](../../adr/README.md) | 简体中文

| ADR | 状态 | 决策 |
|---|---|---|
| [0001](0001-narrow-scope-agents-kit.md) | Accepted | 不立项完整 AgentOutrigger，收敛为 AgentsKit CLI |
| [0002](0002-python-stdlib-cli.md) | Accepted | 使用 Python 3.8+ 标准库实现 CLI，不做 Rust/TUI |
| [0003](0003-keep-dot-agents-source-of-truth.md) | Accepted | 保留 `.agents/` 为唯一真源，不引入 `.outrigger/` |
| [0004](0004-distribution-and-dev-override.md) | Accepted | 发布不可变产物 + dev 显式覆盖 + 禁止 CI dev |
| [0005](0005-localization-default-english.md) | Accepted | 本地化：默认英文，可切换简体中文 |
| [0006](0006-commit-conventions-and-self-governance.md) | Accepted | 提交规范由 hooks 强制 + 仓库自治理 `.agents/` |

新增 ADR 使用 `NNNN-title.md`，包含：状态、背景、决策、后果。
