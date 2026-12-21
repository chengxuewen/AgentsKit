# 08 · 风险与决策

[English](../08-risks-decisions.md) | 简体中文

## 风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| Gitee 在部分内网/主机不可达 | 无法安装/升级 | 离线 wheel、`~/.cache/agents-kit` 缓存、可选 vendor；pre-commit 不自动联网 |
| Python 3.8 兼容回归 | 老 Ubuntu 主机运行失败 | CI 测试 3.8 + 3.12；禁止新语法；标准库 only |
| 目标格式漂移（OpenCode v1/v2、CodeBuddy、Qoder） | 渲染失效 | 只押注实际使用的宿主；adapter 独立可禁用；未来跨代理用 rulesync/ruler |
| 迁移期间双真源 | 漂移/回退 | 先只读对照、一次一仓、保留旧入口壳、验收后删旧脚本 |
| dev 覆盖误入 CI | 构建不可复现 | `AGENTS_KIT_FORBID_DEV=1`；dev 不写 lock；stderr 标识 |
| Basic Memory AGPL-3.0 | 法务/分发风险 | 不纳入 AgentsKit；若试点只做可选只读 MCP，不修改/分发其代码 |
| 多 worktree 记忆冲突 | 合并冲突/状态过期 | 先做生成层 `--worktrees` 检查；共享记忆只做小实验，不建锁/租约 |
| 模板升级覆盖项目自定义 | 丢失项目规则/技能 | lock 哈希三方合并 + 冲突报告；项目自定义保留 |
| 角色渲染跳过写工具限制 | 只读角色越权 | 迁移 ModuKit `agents-render.py` 权限 deny 能力并保留测试 |

## 开放问题

1. `.agents/knowledge`/记忆是否继续随分支提交（可审计证据）还是引入共享存储？当前默认保持现状。
2. 是否将 `mcp-launch.sh` 纳入 kit 生成，还是只校验配置、启动器保留各仓？
3. 是否需要个人全局技能安装（Superpowers 式）作为独立命令，还是只做项目级？
4. Gitee Release 产物与内部镜像/缓存目录如何运维？是否需要 Gitee CI 自动发布？
5. 首个试点仓库选 OpenDIADS 还是 PolyOrch？以哪个仓的现有输出作为 golden 基线？
6. 许可证选择（内部使用 vs MIT 等）待所有者确认。

## 决策记录索引

| ADR | 决策 |
|---|---|
| [ADR-0001](adr/0001-narrow-scope-agents-kit.md) | 不立项完整 AgentOutrigger，收敛为 AgentsKit CLI |
| [ADR-0002](adr/0002-python-stdlib-cli.md) | 使用 Python 3.8+ 标准库实现 CLI，不做 Rust/TUI |
| [ADR-0003](adr/0003-keep-dot-agents-source-of-truth.md) | 保留 `.agents/` 为唯一真源，不引入 `.outrigger/` |
| [ADR-0004](adr/0004-distribution-and-dev-override.md) | 发布不可变产物 + dev 显式覆盖 + 禁止 CI dev |
| [ADR-0005](adr/0005-localization-default-english.md) | 本地化：默认英文，可切换简体中文 |
| [ADR-0006](adr/0006-commit-conventions-and-self-governance.md) | 提交规范由 hooks 强制 + 仓库自治理 `.agents/` |
