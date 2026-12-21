# ADR-0022：adjudication-walkthrough 技能与仓库审计技能采用

- 状态：Accepted（2026-12-21，owner 指示）
- 关联：[ADR-0017](0017-built-in-preset-library.md)、[ADR-0018](0018-preset-expansion-phase-two.md)、[ADR-0021](0021-post-review-hardening.md)、[PROTOCOL.zh-CN.md](../../../PROTOCOL.zh-CN.md)

## 背景

本仓库需要使用内置 `packs/skills/doc-audit` 与 `packs/skills/repo-audit`，同时预设库缺少一个可复用的技能来固化近期架构决策采用的“逐项 owner 裁决”流程。仓库本地 `repo-audit` 副本也与精选 pack 版本产生漂移。

## 决策

1. 新增 `packs/skills/adjudication-walkthrough/SKILL.md`（治理类），描述逐项裁决：证据、选项/权衡、建议、owner-only 与委托权限区分、记录裁决、协议/ADR 传播与验证。注册到 `packs/index.json`（技能数 45）并加入 `standard`/`full` profiles；`skill-router` 增加多选项设计/治理裁决路由。
2. 在本仓库 `.agents/skills/` 物化 `doc-audit`、`repo-audit`（pack 版本）与 `adjudication-walkthrough`，在 `.agents/targets.json.packs` 声明 `skills/doc-audit` 与 `skills/adjudication-walkthrough`，并在 `code-reviewer` 引用 `doc-audit`，在 `maintainer` 引用 `doc-audit`/`adjudication-walkthrough`。
3. 保留项目专属的 `.agents/rules/common/*` 与本地 `self-governance` 定制；本 ADR 只采用上述共享技能并记录新增预设技能。

## 后果

- 内置核心增至 45 个技能；profiles 保持引用闭合（`standard` 包含全部技能；`full` 等于完整预设集合）。
- 仓库 AGENTS 技能索引由 `sync` 重新生成并包含四个已安装技能。
- 不改变 CLI/协议 schema 或运行时依赖；不涉及 owner-only 许可决策。
