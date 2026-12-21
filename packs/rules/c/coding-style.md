---
paths:
  - "**/*.c"
  - "**/*.h"
  - "**/CMakeLists.txt"
  - "**/Makefile"
  - "**/Makefile.*"
---
# C Coding Style

> This file extends [common/coding-style.md](../common/coding-style.md) with C-specific content.

## Standards

- Target C11/C17 unless the project specifies older compilers; enable strict warnings.
- Use **clang-format** (or project `.clang-format`); keep headers self-contained (include what you use).
- Use include guards or `#pragma once`; keep public headers minimal and expose opaque types where possible.
- Default to `static` for internal functions/globals; limit global mutable state.

## Naming and Types

- Follow existing project prefixes/conventions (e.g. `module_action`).
- Prefer fixed-width types (`uint32_t`, `int64_t`, `size_t`) at boundaries; avoid implicit narrowing/sign conversions.
- Mark read-only pointers `const`; use `bool`/enums instead of magic ints.
- Avoid undefined behavior: no signed overflow, uninitialized reads, out-of-bounds, strict-aliasing violations or invalid shifts.

## Errors, Allocation and Ownership

- Check every allocation/I/O/system call; propagate explicit error codes or `errno` with context.
- Document ownership for returned pointers and buffers; one clear owner/free path per resource.
- Avoid `gets`/`strcpy`/`sprintf`; use bounded alternatives and check truncation.
- Prefer small functions and clear resource cleanup (single exit/`goto cleanup` pattern).

## Verification Commands

```bash
cmake -S . -B build -DCMAKE_C_FLAGS="-Wall -Wextra -Werror"
cmake --build build
```
