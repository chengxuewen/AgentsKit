---
paths:
  - "**/*.c"
  - "**/*.h"
  - "**/CMakeLists.txt"
  - "**/Makefile"
  - "**/Makefile.*"
---
# C Hooks

> This file extends [common/hooks.md](../common/hooks.md) with C-specific content.

## PostToolUse / Pre-Commit

- **clang-format**: format changed C sources/headers.
- **clang-tidy**: run static analysis on changed translation units with project flags.
- **Build**: compile with warnings-as-errors (`cmake --build build` or project command).
- **Tests**: run affected unit tests via `ctest`/project runner; sanitizers for memory-sensitive changes.

```bash
clang-format --dry-run --Werror src/*.c include/*.h
clang-tidy src/*.c -- -std=c17
cmake --build build && ctest --test-dir build --output-on-failure
```
