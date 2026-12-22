# Coding Style (AgentsKit)

Project-specific coding rules extending the generic [common coding style](../common/coding-style.md).

- Follow existing structure/naming; keep changes local and rollback-friendly. Prefer small stdlib helpers over new frameworks.
- Python 3.8+ compatible: use `from __future__ import annotations` where needed; no `match`, no runtime `X | Y` unions, no runtime `list[str]` annotations; use `typing` collections.
- Standard library only; new third-party dependencies require owner approval. No TUI/WebUI, SQLite, daemon, MCP gateway, LSP bridge or memory storage engine.
- Deterministic output: identical inputs produce byte-identical generated files; JSON is written with stable ordering/indent and LF newlines; generated files omit the kit version.
- Cross-platform: prefer `os.path`/`pathlib`-safe logic over `/bin/...`; use `sys.executable` and `os.pathsep` in tests; keep POSIX `.sh` and Windows `.cmd` wrappers over shared Python cores.
- CLI strings/help go through `agents_kit/i18n.py` (`en` + `zh-CN`); JSON keys/identifiers stay stable English. Keep `--repo` vs P-mode/`AGENTS_KIT_DEV` semantics clear.
- All writes go through `guard.py`/`plan.py`; pre-validate all targets before the first write; never write through symlinks or `forbidden_paths`.
- Tests use standard-library `unittest`, temporary directories/fixtures only, and never touch real consumer repositories. Keep `python3 -m unittest discover -s tests` green and verify relative Markdown links.
- Documentation default is English, with maintained `zh-CN` mirrors and working language switchers; CLI examples must be copyable and not claim unimplemented features.
