---
paths:
  - "**/*.sh"
  - "**/*.bash"
  - "**/*.zsh"
---
# Shell Testing

> This file extends [common/testing.md](../common/testing.md) with shell-specific content.

## Tools

- **bats-core** for structured tests; **shunit2** as an alternative; **shellcheck** for static lint.
- Use temporary directories/fixtures per test; assert exit codes, stdout/stderr and filesystem effects.
- Mock external commands with functions/fake binaries on a controlled `PATH`; avoid depending on network/services.

## Example

```bash
#!/usr/bin/env bats
setup() { TMP="$(mktemp -d)"; }
teardown() { rm -rf "$TMP"; }

@test "returns error when argument missing" {
  run ./tool.sh
  [ "$status" -eq 2 ]
  [[ "$output" == *"usage"* ]]
}
```

## Verification

Run `bash -n`, `shellcheck`, and the test suite on non-interactive shells; test paths with spaces and failing commands under `set -e`/pipefail. Never weaken tests to hide flaky cleanup.
