# ADR-0015：CI 为权威质量门禁 + 轻量本地 Hooks

- 状态：Accepted (2026-12-21，用户逐项裁决通过)
- 相关：[docs/zh-CN/adr/0006-commit-conventions-and-self-governance.md](0006-commit-conventions-and-self-governance.md)、[docs/zh-CN/06-dev-workflow.md](../06-dev-workflow.md)、[.agents/memorys/decisions.md](../../../.agents/memorys/decisions.md)

## 背景

本地 `.githooks`（commit-msg 调 `scripts/commit-lint.py`、pre-commit 跑 MCP check/文档链接/commit-lint 测试）已存在并可通过 `scripts/install-hooks.sh` 安装，但 hooks 是可选且可 `--no-verify` 绕过的；目前没有 CI 配置；pre-commit 检查工作树而不是 Git 文档定义的“即将提交快照”。成熟第三方 hook 框架 `pre-commit` 存在，但会给仅标准库项目增加开发依赖。

## 决策

采用 **CI 为最终权威 + 本地 hooks 做快速反馈**：

1. 新增 CI 配置/工作流（Gitee/GitHub 或文档化运行脚本）：多 OS/Python 矩阵（Linux/macOS/Windows；Python 3.8/3.12 如适用）运行完整 unittest、`agents-kit check --json`、相对文档链接检查、脱离 checkout 的打包产物冒烟测试、对提交/PR 范围的 `commit-lint.py` 校验；需要在 CI 拒绝 dev 覆盖时设置 `AGENTS_KIT_FORBID_DEV=1`。
2. 本地 hooks 继续保持纯标准库/shell 轻量实现（不强制引入 `pre-commit` 框架）；`install-hooks.sh` 仍是每 clone 可选便利，必要时补 Windows 安装脚本/说明。
3. `check --staged` 落地后，`.githooks/pre-commit` 必须改为校验暂存快照而非仅工作树；在此之前文档说明其工作树限制。
4. 禁止使用 `--no-verify`；本地 hooks 永不替代 CI 强制。只有未来所有者明确批准才引入 pre-commit 框架。

实现/测试/CI 配置纳入已接受的 v0.2/v0.3 加固批次；暂存校验落地前本地 hooks 保持现状。

## 后果

- 质量门禁无法因未装 hooks 或 `--no-verify` 被静默跳过；跨平台/打包行为在 CI 得到验证。
- 需要维护 CI 配置与矩阵成本；纯离线流程可能无 CI runner（文档提供等价本地命令）。
- 不增加第三方运行时/开发框架依赖；本地反馈继续快速且离线可用。

## 实现更新（2026-12-21）

`.github/workflows/ci.yml` 现提供 Ubuntu/macOS/Windows × Python 3.8/3.12 矩阵，以 `AGENTS_KIT_FORBID_DEV=1` 运行完整测试、`agents-kit check --json`、文档链接与提交信息 lint；`.githooks/pre-commit` 现运行完整 unittest 套件。staged 快照 pre-commit 与打包产物 CI 冒烟仍待实现（`check --staged`、ADR-0012 打包）。

## 实现更新（2026-12-22）

CI 在 `AGENTS_KIT_FORBID_DEV=1` 下运行完整 unittest（包含打包产物一致性/冒烟测试）、`agents-kit check --json`、文档链接/镜像一致性检查与提交范围信息 lint（`scripts/commit-lint.py --range`，PR 使用 base..head，新分支回退到 `HEAD~1..HEAD`/`HEAD`）。`check --staged` 现可将 Git 索引物化到临时目录进行只读门禁，`.githooks/pre-commit` 已改为运行它而非工作树 check；公共 release 上传仍待实现。
