# 参与贡献 AgentsKit

[English](CONTRIBUTING.md) | 简体中文

感谢帮助改进 AgentsKit。本项目是 Python 3.8+ 标准库 CLI；请保持核心离线可用、确定性且无第三方运行时依赖。

## 从哪里开始

- 仓库 Agent 工作约定：[AGENTS.zh-CN.md](AGENTS.zh-CN.md) · 硬约束：[CONSTRAINTS.zh-CN.md](CONSTRAINTS.zh-CN.md)
- 开发循环与覆盖已安装版本：[docs/zh-CN/06-dev-workflow.md](docs/zh-CN/06-dev-workflow.md)
- 文档与 CLI 风格约定：[docs/zh-CN/15-docs-and-cli-style.md](docs/zh-CN/15-docs-and-cli-style.md)
- 协议与契约：[PROTOCOL.zh-CN.md](PROTOCOL.zh-CN.md)
- 提交规范：[docs/zh-CN/commit-conventions.md](docs/zh-CN/commit-conventions.md)
- 安全策略：[SECURITY.zh-CN.md](SECURITY.zh-CN.md) · 行为准则：[CODE_OF_CONDUCT.zh-CN.md](CODE_OF_CONDUCT.zh-CN.md) · 路线图：[ROADMAP.md](ROADMAP.md)

## 开发环境

```bash
git clone https://gitee.com/chengxuewen/AgentsKit.git
cd AgentsKit
python3 -m unittest discover -s tests
PYTHONPATH=. python3 -m agents_kit --repo . check --json
python3 scripts/check-doc-links.py
```

可选本地门禁：`./scripts/install-hooks.sh` 设置 `core.hooksPath=.githooks`（POSIX）；Windows 使用 `scripts\install-hooks.cmd`。汇报前运行 `./scripts/verify.sh`（或 `scripts\verify.cmd`），它会运行治理校验、文档链接/镜像/风格检查与完整测试套件。`AGENTS_KIT_PYTHON` 选择解释器（必须 >= 3.8）。

## 变更流程

1. **公共行为变更先改契约/文档**：更新 [PROTOCOL.zh-CN.md](PROTOCOL.zh-CN.md) 和/或 [docs/zh-CN/adr/](docs/zh-CN/adr/README.md) 下的 ADR，并同步英文与 `zh-CN` 镜像。
2. **保持单一真源**：内置内容只在 `.agents/` 修改一次；绝不手改生成产物（`.mcp.json`、`.opencode/*`、`.codebuddy/*`、`.qoder/*`、AGENTS marker 区域）。用 `PYTHONPATH=. python3 -m agents_kit --repo . packs install --declared` 刷新自举元数据，用 `sync` 渲染。
3. **补测试**：覆盖行为、边界、错误路径和文档/帮助预期。CLI/UI 文案同时加入 `agents_kit/i18n.py` 的 `en` 与 `zh-CN`。
4. **保持 Python 3.8+ 仅标准库与跨平台**：运行时不用 `X | Y`、未加 `from __future__ import annotations` 的泛型注解与 `match`；仅标准库；测试用 `sys.executable`/`os.pathsep`；POSIX `.sh` + Windows `.cmd` 包装共享 Python 核心。
5. **提交信息**遵循 Conventional Commits：`type(scope): subject`（英文小写祈使句、<= 72 字符、无结尾句号），body 说明 what/why 与实际验证命令/结果，footer 仅用支持 token，默认不添加 AI/工具署名。用 `python3 scripts/commit-lint.py --message-file .git/COMMIT_EDITMSG` 校验；不得用 `--no-verify` 绕过 hooks。
6. **不要提交**构建产物（`dist/`、`*.pyz`）、缓存、密钥或 `.agents/mcp.local.json`；未经所有者明确许可不要 push 或发布 release。

## Pull Request 与评审

- 变更小而内聚；重构与行为变化分开。
- 附验证证据（执行的命令与结果）；延后事项记录到 `.agents/memorys/backlog.md`。
- 同一变更内更新双语文档镜像与生成层；`scripts/check-doc-links.py` 必须输出 `RELATIVE_LINKS_OK`、`DOC_PARITY_OK` 与 `DOC_STYLE_OK`。
- 预期经过两轴评审（仓库规范 + 原始需求/spec），修复前逐条对照代码核实。

## 问题与安全反馈

- 提供命令、Python 版本、操作系统、预期与实际行为以及相关非敏感配置（脱敏 token/env 值）。
- 不要在 issue、日志或测试 fixture 粘贴密钥、`.agents/mcp.local.json` 内容或私有仓库数据。
- 安全问题请按 [SECURITY.zh-CN.md](SECURITY.zh-CN.md) 私下报告，不要在公开 issue 暴露利用细节；社区期望见 [CODE_OF_CONDUCT.zh-CN.md](CODE_OF_CONDUCT.zh-CN.md)。
- 本项目以 MIT License 发布；贡献按同一许可接受。
