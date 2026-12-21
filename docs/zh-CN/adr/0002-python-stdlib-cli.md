# ADR-0002：使用 Python 3.8+ 标准库实现 CLI，不做 Rust/TUI

[English](../../adr/0002-python-stdlib-cli.md) | 简体中文

- 状态：Accepted（2026-12）
- 相关：[docs/06-dev-workflow.md](../06-dev-workflow.md)

## 背景

- 现有 6 份实现全部是 stdlib Python（显式兼容 3.8）；
- 所有远端主机均有 Python，无需额外运行时；
- 工具本质是文件模板、JSON 校验、git 调用，无性能/并发压力；
- Rust 需要多平台构建产物、内网分发与每次升级的二进制同步；
- 用户明确不做 TUI，只需 CLI。

## 决策

- CLI 使用 Python 3.8+ 标准库；无第三方运行依赖；
- 不做 TUI/WebUI/daemon，不提供 Rust 实现；
- 如未来需要单二进制分发，可在接口稳定后再评估 Rust 重写。

## 后果

- 随仓库/产物即可离线运行，CI/远端无额外依赖；
- 需要守住 Python 3.8 兼容与标准库约束；
- 性能足够（纯文件处理），不引入异步/数据库依赖。
