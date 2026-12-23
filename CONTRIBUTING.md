# Contributing to AgentsKit

English | [简体中文](CONTRIBUTING.zh-CN.md)

Thanks for helping improve AgentsKit. The project is a Python 3.8+ standard-library CLI; keep the core offline-capable, deterministic and dependency-free.

## Start here

- Repository agent guide: [AGENTS.md](AGENTS.md) · hard constraints: [CONSTRAINTS.md](CONSTRAINTS.md)
- Development loop and installed-version overrides: [docs/06-dev-workflow.md](docs/06-dev-workflow.md)
- Documentation and CLI style conventions: [docs/15-docs-and-cli-style.md](docs/15-docs-and-cli-style.md)
- Protocol and contracts: [PROTOCOL.md](PROTOCOL.md)
- Commit rules: [docs/commit-conventions.md](docs/commit-conventions.md)
- Security policy: [SECURITY.md](SECURITY.md) · Code of Conduct: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) · Roadmap: [ROADMAP.md](ROADMAP.md)

## Development setup

```bash
git clone https://gitee.com/chengxuewen/AgentsKit.git
cd AgentsKit
python3 -m unittest discover -s tests
PYTHONPATH=. python3 -m agents_kit --repo . check --json
python3 scripts/check-doc-links.py
```

Optional local gates: `./scripts/install-hooks.sh` sets `core.hooksPath=.githooks` (POSIX); on Windows use `scripts\install-hooks.cmd`. Run `./scripts/verify.sh` (or `scripts\verify.cmd`) before reporting; it runs governance checks, doc link/parity/style checks and the full test suite. `AGENTS_KIT_PYTHON` selects the Python interpreter (must be >= 3.8).

## Change workflow

1. **Change contract/docs first** for public behavior: update [PROTOCOL.md](PROTOCOL.md) and/or an ADR under [docs/adr/](docs/adr/README.md), plus English and `zh-CN` mirrors.
2. **Keep one source of truth**: edit built-in content once under `.agents/`; never hand-edit generated outputs (`.mcp.json`, `.opencode/*`, `.codebuddy/*`, `.qoder/*`, AGENTS marker regions). Refresh self-host metadata with `PYTHONPATH=. python3 -m agents_kit --repo . packs install --declared` and render with `sync`.
3. **Add tests** for behavior, edge cases, error paths and documentation/help expectations. CLI/UI strings belong in `agents_kit/i18n.py` in both `en` and `zh-CN`.
4. **Stay Python 3.8+ stdlib-only** and cross-platform: no runtime `X | Y` unions, no bare generic annotations without `from __future__ import annotations`, no `match`, stdlib only; use `sys.executable`/`os.pathsep` in tests and keep POSIX `.sh` + Windows `.cmd` wrappers over shared Python cores.
5. **Commit** with Conventional Commits: `type(scope): subject` (English lowercase imperative, <= 72 chars, no trailing period), body explaining what/why and actual validation commands/results, recognized footers only, no default AI/tool signature trailers. Validate with `python3 scripts/commit-lint.py --message-file .git/COMMIT_EDITMSG`; never bypass hooks with `--no-verify`.
6. **Do not commit** build artifacts (`dist/`, `*.pyz`), caches, secrets or `.agents/mcp.local.json`; do not push or publish releases without explicit owner approval.

## Pull requests and reviews

- Keep changes small and logical; separate refactors from behavior changes.
- Include verification evidence (commands run and results) and note any deferred work in `.agents/memorys/backlog.md`.
- Update both language mirrors and generated layers in the same change; `scripts/check-doc-links.py` must print `RELATIVE_LINKS_OK`, `DOC_PARITY_OK` and `DOC_STYLE_OK`.
- Expect a two-axis review (repository standards + originating requirements/spec), with findings verified against the code before fixes.

## Reporting issues / security

- Include the command, Python version, OS, expected vs actual behavior, and relevant non-secret config (redact tokens/env values).
- Do not paste secrets, `.agents/mcp.local.json` contents or private repository data into issues, logs or test fixtures.
- Report security-sensitive problems privately according to [SECURITY.md](SECURITY.md) rather than opening a public issue with exploit details; community expectations are in [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- This project is released under the MIT License; contributions are accepted under the same license.
