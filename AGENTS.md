# AgentsKit — Agent Working Guide

English | [简体中文](AGENTS.zh-CN.md)

This repository is **AgentsKit** itself: a Python 3.8+ stdlib CLI that renders and validates `.agents/` governance configs for consumer repositories.

## Read First

- [PROTOCOL.md](PROTOCOL.md): protocol and data contracts (authoritative)
- [docs/04-architecture.md](docs/04-architecture.md): module boundaries
- [docs/06-dev-workflow.md](docs/06-dev-workflow.md): development, installed-version override, release
- [CONSTRAINTS.md](CONSTRAINTS.md): hard constraints

## Conventions

- Edit only `agents_kit/`, `packs/`, `templates/`, `scripts/`, `tests/`, docs; never commit build artifacts (`dist/`, `*.pyz`).
- Run: `python3 -m agents_kit ...`; tests: `python3 -m unittest discover -s tests`.
- Stay Python 3.8 compatible: no `match`, no runtime `X | Y` unions, no runtime `list[str]` annotations; use `typing` or `from __future__ import annotations` where needed.
- Standard library only; new third-party dependencies require owner approval.
- Do not introduce TUI/WebUI, SQLite, daemon, MCP gateway, LSP bridge or memory storage engine.
- Do not introduce `.outrigger/` or a second config system into consumer repos; `.agents/` is the single source of truth.
- Change protocol first (`PROTOCOL.md` + ADR), then implementation and tests.
- Documentation default language is English; update both English and `zh-CN` mirrors for user-facing docs. Keep CLI strings in the `agents_kit/i18n.py` catalog with `en` and `zh-CN`.

## Boundaries

- Do not commit, push or publish releases unless the owner explicitly asks.
- Do not modify consumer repositories; verify with read-only `--repo check/status`, perform write tests in temporary copies/worktrees first.
- Never store real secrets, intranet tokens or `.agents/mcp.local.json` in this repo.

## Verification Checklist

- `python3 -m agents_kit --version`
- `python3 -m agents_kit status --json`
- `python3 -m agents_kit --lang zh-CN status --json`
- `python3 -m unittest discover -s tests`
- Relative Markdown links valid (script/grep check).
