# ADR-0003：保留 `.agents/` 为唯一真源

[English](../../adr/0003-keep-dot-agents-source-of-truth.md) | 简体中文

- 状态：Accepted（2026-12）
- 相关：[PROTOCOL.md](../../../PROTOCOL.zh-CN.md)

## 背景

各业务仓库（ModuKit、OpenDIADS、PolyOrch、MSRCS、OmniLet、MediaServo/ms_rtc）已经以 `.agents/` 组织 rules/skills/agents/memorys/mcp.json；OpenCode 原生读取 `.agents/skills` 与 `instructions[]`。原提案要求新增 `.outrigger/` 目录体系并迁移。

## 决策

- 继续使用 `.agents/` 作为唯一 canonical source；
- 不引入 `.outrigger/` 或第二套配置树；
- 统一目标声明到 `.agents/targets.json` schema 3（`hosts[]`），迁移期兼容读取旧路径/旧 schema；
- 生成层保持现有文件名与 markers（AGENTS.md、SKILL.md、CONSTRAINTS.md、.mcp.json、.opencode/*）。

## 后果

- 迁移成本低，现有 OpenCode/门禁/文档引用大部分无需改；
- 需要清晰区分 canonical `.agents/` 与 generated layer；
- 历史遗留旧 targets 位置需通过 `adopt` 统一，避免长期双份。
