# ADR-0015: CI Authoritative Quality Gates + Lightweight Local Hooks

- Status: Accepted (2026-12-21, user-adjudicated one by one)
- Related: [docs/adr/0006-commit-conventions-and-self-governance.md](0006-commit-conventions-and-self-governance.md), [docs/06-dev-workflow.md](../06-dev-workflow.md), [.agents/memorys/decisions.md](../../.agents/memorys/decisions.md)

## Context

Local `.githooks` (commit-msg via `scripts/commit-lint.py`, pre-commit running MCP check, doc links, commit-lint tests) exist and can be installed with `scripts/install-hooks.sh`, but hooks are optional and bypassable with `--no-verify`, no CI workflow/config exists yet, and pre-commit inspects the working tree rather than the staged snapshot (Git's documented snapshot semantics). A mature third-party hook framework (`pre-commit`) exists but would add a development dependency to a standard-library-only project.

## Decision

Adopt **CI as the final authority with lightweight local hooks as fast feedback**:

1. Add CI workflow/config (Gitee/GitHub or documented runner script) that runs on a multi-OS/Python matrix (Linux/macOS/Windows; Python 3.8/3.12 as applicable): full unittest suite, `agents-kit check --json`, relative doc-link check, packaged artifact smoke test outside checkout, and `commit-lint.py` validation across the commit/PR range; CI sets `AGENTS_KIT_FORBID_DEV=1` where dev overrides must be refused.
2. Keep local hooks stdlib/shell-based (no mandatory `pre-commit` framework dependency); `install-hooks.sh` stays optional per-clone convenience, with Windows installation guidance/script if needed.
3. Once `check --staged` lands, `.githooks/pre-commit` must validate the staged snapshot (not just the working tree); until then document its working-tree limitation.
4. Do not use `--no-verify`; local hooks never replace CI enforcement. Introduce a pre-commit framework only if a future explicit owner decision requires it.

Implementation and tests/CI config are tracked in the accepted v0.2/v0.3 hardening batches; current local hooks remain until staged validation lands.

## Consequences

- Quality gates cannot be silently skipped by missing local hooks or `--no-verify`; cross-platform/package behavior gets exercised in CI.
- Maintaining CI config and matrix costs, and CI runners may be unavailable in purely offline workflows (document local equivalent commands).
- No third-party runtime/development framework dependency is added; local feedback remains fast and offline-capable.

## Implementation update (2026-12-21)

`.github/workflows/ci.yml` now provides a Ubuntu/macOS/Windows × Python 3.8/3.12 matrix running full tests, `agents-kit check --json`, doc links and commit-message lint with `AGENTS_KIT_FORBID_DEV=1`; `.githooks/pre-commit` now runs the full unittest suite. Staged-snapshot pre-commit and packaged-artifact CI smoke remain pending (`check --staged`, ADR-0012 packaging).

## Implementation update (2026-12-22)

CI runs the full unittest suite (including packaged-artifact parity/smoke tests), `agents-kit check --json`, doc-link/parity checks and commit-range message lint (`scripts/commit-lint.py --range`, using the PR/base range with a `HEAD~1..HEAD`/`HEAD` fallback on new branches) with `AGENTS_KIT_FORBID_DEV=1`. `check --staged` now materializes the Git index into a temporary directory for read-only gates and `.githooks/pre-commit` runs it instead of the working-tree check; public release upload remains pending.
