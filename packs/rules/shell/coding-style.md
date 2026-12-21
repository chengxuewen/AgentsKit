---
paths:
  - "**/*.sh"
  - "**/*.bash"
  - "**/*.zsh"
---
# Shell Coding Style

> This file extends [common/coding-style.md](../common/coding-style.md) with shell-specific content.

## Strictness and Portability

- Start Bash scripts with `#!/usr/bin/env bash` and `set -euo pipefail` (understand exceptions before disabling).
- Use `[[ ... ]]` in Bash, quote all expansions (`"$var"`, `"$@"`), and prefer arrays for argument lists.
- Avoid `eval`; avoid parsing `ls`; use `find`/globs carefully and handle spaces/newlines.
- Use `local` in functions; pass data via arguments/stdin rather than globals.
- Keep POSIX `sh` scripts POSIX-only; put portable logic in Python/Node cores when complexity grows.

## Naming and Structure

- `snake_case` function names, `UPPER_SNAKE_CASE` env/constants; prefix internal functions.
- Small functions; explicit `main "$@"`; usage/help text; meaningful exit codes.
- Use `mktemp -d` + `trap cleanup EXIT` for temporary files; never write secrets to predictable temp paths.

## Verification Commands

```bash
bash -n script.sh
shellcheck script.sh
shfmt -d script.sh
```
