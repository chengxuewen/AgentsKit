# ADR-0013: Explicit Exit-2 Errors for Unimplemented CLI Flags

- Status: Accepted (2026-12-21, user-adjudicated one by one)
- Related: [docs/adr/0006-commit-conventions-and-self-governance.md](0006-commit-conventions-and-self-governance.md), [CONSTRAINTS.md](../../CONSTRAINTS.md), [.agents/memorys/decisions.md](../../.agents/memorys/decisions.md)

## Context

The CLI parses `check --staged/--worktrees/--nested`, `sync --worktrees`, `init --with-hooks` and `-v/--verbose` (`agents_kit/cli.py:32,72,82,86-88`) but currently performs no behavior for them. Silent no-op flags make users and CI believe validation/rendering occurred when it did not, violating repository constraints against pretending placeholder capabilities work.

## Decision

Adopt **explicit rejection with exit code 2 until implemented**:

1. Keep parsing/reserving the parameter names for forward compatibility, but when any unimplemented flag is passed, print a clear localized error explaining it is not implemented yet and return exit code 2 before executing the command.
2. Mark unimplemented flags in `--help`/documentation as not implemented yet; do not describe workflows as if they are currently functional.
3. `-v/--verbose` either receives a minimal real implementation in the same batch or follows the same explicit rejection rule; no silent no-op allowed.
4. Remove the rejection guard only when the corresponding feature has real behavior and tests.

Implementation and tests are tracked in the accepted v0.2 hardening batch; current silent behavior remains until landed.

## Consequences

- Scripts/CI get deterministic failure plus actionable message instead of false success.
- Existing callers that relied on no-op behavior will fail once; this is intentional and required for honesty/safety.
- Help output temporarily shows reserved flags labeled not implemented; tests assert exit code/message for each placeholder flag.

## Implementation update (2026-12-21)

All reserved flags listed above now fail explicitly with localized exit 2 before side effects. `--nested` is no longer reserved: it runs the read-only nested-project report gate. `--staged` is no longer reserved either: it exports the Git index snapshot to a temporary directory and runs the read-only gates against it (exit 2 outside Git or on an unreadable index). `--worktrees`/`sync --worktrees`/`init --with-hooks`/`-v/--verbose` remain rejected until implemented.

## Implementation update (2026-12-22, remaining flags)

All previously reserved flags now have real behavior and tests: `--staged` (Git index snapshot), `check/sync --worktrees` (all registered Git worktrees), `init --with-hooks` (writes executable `.githooks/pre-commit` unless it already exists) and `-v/--verbose` (stderr diagnostics safe with `--json`). No CLI flag remains a silent placeholder; unknown flags keep normal argparse exit 2 errors.
