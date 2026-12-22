---
paths:
  - "**/*.sh"
  - "**/*.bash"
  - "**/*.zsh"
---
# Shell Patterns

> This file extends [common/patterns.md](../common/patterns.md) with shell-specific content.

## Argument Parsing and Usage

Use `while getopts` or explicit `case` loops; support `--` and paths with spaces; print usage to stderr and exit non-zero on invalid input.

## Safe Temporary Resources

```bash
tmpdir="$(mktemp -d)"
cleanup() { rm -rf -- "$tmpdir"; }
trap cleanup EXIT INT TERM
```

Treat cleanup as best-effort (`|| true` for commands like `pkill` that may find nothing under `set -e`), and avoid broad patterns.

## Composition and Errors

- Build pipeline stages with explicit pipelines and `pipefail`; check statuses instead of ignoring failures.
- Use timeouts (`timeout -k` where available) for long-running/network commands; retry only transient failures with bounded attempts.
- Wrap complex logic or cross-platform behavior in a shared Python/Node CLI core; keep shell wrappers thin.
- Log actions with timestamps/context to stderr; keep machine output clean on stdout.
