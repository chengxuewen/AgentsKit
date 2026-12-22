# Commit Message Rules (AgentsKit)

Full specification and source research: [docs/commit-conventions.md](../../../docs/commit-conventions.md) (中文: [docs/zh-CN/commit-conventions.md](../../../docs/zh-CN/commit-conventions.md)).

- Format: `<type>(<scope>): <subject>` (scope optional), single header line, blank line, body, optional footer.
- Allowed types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `build`, `ci`, `perf`, `revert`, `style`.
- Subject: English ASCII, lowercase first word, imperative mood, specific (no vague "update stuff"/"fix bug"/"wip"), no trailing period, <= 72 characters (header <= 100).
- Body: required by default (`require_body: true` in `.commitlint.json`, configurable); explain what/why rather than restating the diff; lines <= 100 characters; include actual validation commands/results when relevant.
- Footers after a blank line: `BREAKING CHANGE:`/`BREAKING-CHANGE:`, `Refs:`, `Closes:`, `Fixes:`, or allowed trailers, each `<Token>: <value>`. No AI/tool signature trailer unless explicitly requested.
- One logical change per commit; do not mix unrelated types; never commit build artifacts, caches, secrets or `.agents/mcp.local.json`. Do not bypass hooks with `--no-verify`.
- AI-assisted commits follow the same rules and must report only validation that actually ran.

Validate with `python3 scripts/commit-lint.py --message-file .git/COMMIT_EDITMSG`, lint a branch/PR range with `python3 scripts/commit-lint.py --range origin/main..HEAD` (CI runs range lint on push/PR), or install hooks once per clone via `./scripts/install-hooks.sh` (sets `core.hooksPath=.githooks`).
