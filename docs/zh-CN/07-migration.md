# 07 · 现有仓库迁移计划

[English](../07-migration.md) | 简体中文

## 目标仓库与现状

| 仓库 | 现有生成器/入口 | targets 位置 & schema | 迁移注意 |
|---|---|---|---|
| OpenDIADS | `scripts/agents/{agents-cli,hubs-links,mcp-links,skills-links}.py` | `.agents/agents/targets.json`，`targets[]` | 先做只读对照，`check --staged` 现成参考 |
| PolyOrch | `.agents/agents/targets.json`，`scripts/agents/` 一套 | `targets[]` | 有 `.opencode/lsp-*` 包装需保留；LSP 不归 kit 管理 |
| ms_rtc + MediaServo | `3rdparty/MediaServo/scripts/agents/cli.py` + `msrtc.sh agents` | `.agents/targets.json`，`hosts[]` | P-mode 父子仓；保留 pre-commit；worktree 生成层一致性 |
| MSRCS | `repo.sh agents` + `scripts/agent-*.py` | `scripts/agent-targets.json`，`targets[]` | 含 codebuddy 渲染、治理账本、嵌套子项目；嵌套只读报告 |
| OmniLet | `scripts/agent-*.py` + `scripts/mcp-serve.mjs` | `scripts/agent-targets.json`，`hosts[]` | 无根 `.mcp.json`；MCP 启动方式不同，需确认是否生成 `.mcp.json` |
| ModuKit | `scripts/agents/agent-*.py` | `scripts/agents/agent-targets.json`，`targets[]` | 52 skills/84 rules/52 角色卡；codebuddy/qoder 渲染与只读角色 deny 能力需保持 |

## 迁移原则

1. **先只读、后写入**：`adopt --check`、`check` 只读对照现有输出；确认等价后 `adopt --write`。
2. **保留项目入口**：`repo.sh agents`、`msrtc.sh agents`、`.githooks/pre-commit` 改为调用统一 kit，不要求使用者记新命令。
3. **保留 canonical `.agents/`**：不迁移到 `.outrigger/`；只统一 targets 到 `.agents/targets.json` schema 3。
4. **一次一个仓**：先试点，再批量；失败可回滚（git revert 即可，lock/生成文件都在版本控制中）。
5. **LSP/代码索引不迁移**：OpenCode 原生 LSP、`lsp-launch.sh`/`init-lsp-wrap.mjs`、Serena/CodeGraph 维持现状。

## 推荐顺序

1. **AgentsKit 自身**：完成 `init/sync/check` 与 fixture 测试。
2. **OpenDIADS 或 PolyOrch（试点）**：`adopt --check` 对比现有生成结果；`sync --dry-run --diff` 对齐；切换入口。
3. **ms_rtc + MediaServo**：在各 worktree 单独运行 `check` 验证 P-mode 与 pre-commit（计划中的 `--worktrees` 参数为保留项，当前退出 2）；确保 `deck` 缺失 `.mcp.json` 被发现。
4. **MSRCS**：验证 codebuddy 渲染、嵌套子项目只读报告、MCP 校验。
5. **OmniLet**：确认是否启用 `project` 目标；统一 MCP 启动脚本或明确保留差异。
6. **ModuKit**：最后迁移，验证角色卡渲染、qoder、52 个 skills 的索引与 lint。

## 验收标准

- 迁移后 `agents-kit check` 与旧门禁等价或更严格，且无意外生成差异。
- 每个仓库仅保留一份共享实现引用（依赖/缓存/wheel/vendor），旧分叉脚本删除或改为薄入口。
- `pre-commit` 在 `AGENTS_KIT_FORBID_DEV=1` 下通过。
- worktree 场景：各 worktree 的 `check` 能报告生成层不一致（计划中的 `check --worktrees` 参数仍为保留项，当前退出 2）。
- 文档更新：各仓 `AGENTS.md`/入口帮助说明改为新的统一命令。

## 回滚策略

- 迁移前在干净提交上打 tag/记录 commit。
- 若新 kit 输出异常：恢复旧入口调用与 `.agents/` 生成文件；`git checkout` 回滚；修正测试后再试。
