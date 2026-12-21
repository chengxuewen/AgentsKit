---
paths:
  - "**/*.sh"
  - "**/*.bash"
  - "**/*.zsh"
---
# Shell Hooks

> This file extends [common/hooks.md](../common/hooks.md) with shell-specific content.

## PostToolUse / Pre-Commit

- **shellcheck**: lint changed `.sh`/`.bash` files (fail on errors; configure intentional exclusions).
- **shfmt / bash -n**: format check and syntax check.
- **bats / shunit2**: run focused script tests; clean temp dirs even on failure.

```bash
bash -n script.sh
shellcheck -x script.sh
shfmt -d script.sh
bats tests/scripts/
```
