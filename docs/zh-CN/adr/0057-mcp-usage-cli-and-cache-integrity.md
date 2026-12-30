# ADR-0057：`mcp usage` CLI、watch 模式与报告缓存完整性

- 状态：已接受（2026-12-30，计划逐项裁决；实现进行中）
- 相关：[ADR-0046](0046-mcp-guidance-and-usage-audit.md)、[ADR-0005](0005-localization-default-english.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

ADR-0046 定义了独立只读使用报告，但有意未提供 CLI 入口，并禁止核心导入 SQLite 或报告脚本。
用户需要查看实际 MCP 工具调用用量的 `mcp usage` 视图，同时不引入 daemon、指标存储，也不让
`check`/`sync`/`init` 读取宿主数据库。缓存的报告位于可写的 git-ignored 路径，直接执行会使
缓存篡改成为代码执行路径。

## 决策

1. **CLI 入口与归属。** 在现有 `mcp` 动作集下新增 `agents-kit mcp usage`（不新增顶层命令树）。
   包含一次性查询（默认窗口 `7d`）与显式启用的仅 POSIX `--watch` 快照轮询（默认间隔 30s，
   整数 5..86400，主屏 ANSI 重绘，瞬时失败保留最后一帧并显示 `STALE`，致命错误 fail-closed，
   Ctrl-C 退出 130、回收子进程并恢复光标）。`--json` 仅支持一次性；watch 拒绝非 TTY、
   `TERM` 未设置/空/`dumb`、`CI` 与 Windows，不自动降级。`-h/--help` 通过 raw-argv 预扫描
   在参数校验前处理。
2. **只读报告边界。** CLI 始终用内部 `--json` 以子进程方式调用物化报告；绝不导入 sqlite3
   或报告脚本，也不直接读取宿主会话数据库。`check`/`sync`/`init`/workspace 门禁绝不执行报告。
   schema 1 JSON 与报告固定隐私/错误信封保持权威；`--db`、P-mode（`--source` 映射为
   `--source-dir`、`--target-root`、`--targets`）、`--server`、`--all-projects`、`--since`、
   `--now` 与严格 `--lang en|zh-CN` 映射到报告参数。人类输出由 CLI 从 schema 1 JSON 渲染；
   EN/zh-CN 目录覆盖表头、header/STALE 标签与错误。
3. **缓存与 stamp 信任边界。** 每次调用前（包括 watch 每轮）只接受
   `<target_root>/.cache/agents-kit/tools/mcp-usage-report.py`；symlink 祖先、非普通文件、
   canonical 越界、stamp symlink 越界与哈希不一致都会以固定 exit-2 错误码和 sync 提示 fail-closed。
   缓存以 `O_NOFOLLOW` 打开、同 fd 计算哈希、与不可变内置模板字节（忽略 `AGENTS_KIT_ASSETS`）
   校验，再复制到每次调用私有的 0700 目录，仅执行校验后的副本。
4. **子进程加固与超时。** 使用 `[sys.executable, -I, 校验副本, --repo <绝对路径>, ...]`、
   `shell=False`、`cwd=target_root`、精确环境变量 allowlist（仅发现/语言/五个报告上限键与私有临时
   目录变量；不含 `PYTHON*`、`PATH`、`AGENTS_KIT_ASSETS`、代理或通用秘密）、stdout 上限 16 MiB、
   stderr/stdin `DEVNULL`、参数校验与 watch 单飞。有效超时取同一经过校验的
   `AGENTS_KIT_MCP_REPORT_TIMEOUT_SECONDS`（默认 60s）；CLI 硬超时额外加 15s 宽限，并将强杀归一化
   为暂时性 `TIMEOUT`；私有临时目录在退出/超时/信号后清理。POSIX 使用进程组，Windows 一次性
   清理使用显式 `System32\taskkill.exe /T /F`；Windows 一次性查询保持可用，watch 以
   `USAGE_WATCH_UNSUPPORTED_PLATFORM` 失败。
5. **错误码与源码同步契约。** 报告错误在 `--json` 下保留 schema 1 信封（含 argparse/校验失败，
   绕过通用 dispatch 旧信封）；人类错误按错误码本地化。错误集与警告集从报告脚本源码同步
   （fatal ∪ transient 用 AST 精确提取；警告集精确提取含 `AMBIGUOUS_TOOL_NAME`）；未知错误
   致命，未知警告安全透传。转发层预分发失败（例如缺少 AgentsKit dev helper）即使带 `--json`
   也固定 stderr + exit 1。

## 影响

- `agents-kit mcp usage` 只读、无需 daemon/宿主数据库即可用 `--db` 合成夹具确定性测试，并提供
  EN/zh-CN 帮助与错误。
- 缓存/stamp 篡改、参数注入、环境泄漏、输出洪泛与宿主数据库快照残留均由显式测试约束；报告脚本
  与模板保持字节一致且不改动。
- 本阶段 watch 仅支持 POSIX；Windows watch 与终端尺寸/截断细节仍 deferred；除 `--db` 与 P-mode
  外的额外报告参数仍 deferred。
