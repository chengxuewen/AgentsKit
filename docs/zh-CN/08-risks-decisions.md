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
| Basic Memory AGPL-3.0 | 法务/分发风险 | AGPL 义务由 Basic Memory 本身承担；它通过 `targets.json.memory` 作为默认外部 MCP 工具（隔离缓存工作区、只读 MCP 工具、用户自行安装；不捆绑、不 vendor、不 import/链接、不修改、不再分发、不自动安装）；独立进程使用不传染 MIT 核心（ADR-0026/ADR-0027） |
| 热记忆陈旧或投毒 | 错误决策或 prompt injection | 冷 Markdown 永远优先；缓存可丢弃/重建；检索记忆视为不可信数据；晋升需显式 review/check/sync；排除 secret/symlink/二进制（ADR-0026） |
| 多 worktree 记忆冲突 | 合并冲突/状态过期 | 使用显式 `.agents/workspace.json` 治理或运行 `check --worktrees` 校验已注册 Git worktree；共享记忆只做小实验，不建锁/租约 |
| 模板升级覆盖项目自定义 | 丢失项目规则/技能 | lock 哈希三方合并 + 冲突报告；项目自定义保留 |
| 角色渲染跳过写工具限制 | 只读角色越权 | 迁移 ModuKit `agents-render.py` 权限 deny 能力并保留测试 |
| 英中文档翻译漂移 | 指引冲突 | 语言切换链接；文档检查清单；同一 PR 同步修改两份镜像 |

## 开放问题

1. ~~`.agents/knowledge`/记忆是否继续随分支提交（可审计证据）还是引入共享存储？~~ 已由 [ADR-0026](adr/0026-memory-architecture.md) 解决：冷 Markdown 继续作为 Git 跟踪的规范源；热缓存/外部引擎可选且可丢弃。
2. ~~是否将 `mcp-launch.sh` 纳入 kit 生成，还是只校验配置、启动器保留各仓？~~ 部分解决：`init` 生成内嵌 catalog 的 launcher 核心/包装，ADR-0009/ADR-0031 定义 fetch/离线行为；通用 launcher + 独立 catalog 快照（ADR-0010）与跨平台包装等价 warning（ADR-0011）仍延后。
3. 是否需要个人全局技能安装（Superpowers 式）作为独立命令，还是只做项目级？
4. Gitee Release 产物与内部镜像/缓存目录如何运维？是否需要 Gitee CI 自动发布？
5. 首个试点仓库选 OpenDIADS 还是 PolyOrch？以哪个仓的现有输出作为 golden 基线？
6. ~~许可证选择（内部使用 vs MIT 等）待所有者确认。~~ 已解决：由 [ADR-0023](adr/0023-mit-license-adoption.md) 采用个人 MIT License。
7. 后续除 `en`/`zh-CN` 外还需要哪些语言？

## 决策记录索引

完整 ADR 索引、状态与修订说明见 [adr/README.md](adr/README.md)（ADR-0001 至 ADR-0044）。
