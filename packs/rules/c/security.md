---
paths:
  - "**/*.c"
  - "**/*.h"
  - "**/CMakeLists.txt"
  - "**/Makefile"
  - "**/Makefile.*"
---
# C Security

> This file extends [common/security.md](../common/security.md) with C-specific content.

## Memory and Bounds Safety

- Validate all lengths/counts before allocation/copy; guard integer overflow in size calculations.
- Check for NULL, out-of-bounds, use-after-free, double-free and uninitialized memory.
- Avoid unsafe string/format functions; never pass untrusted strings as format strings (`printf(user_input)`).
- Zero/free secrets carefully (compiler may optimize; use explicit secure-wipe helpers where needed).

## Build Hardening

Enable compiler/loader hardening where platform supports: warnings-as-errors, stack protector, fortify source, PIE/ASLR, RELRO; run ASan/UBSan in tests.

## Input and Process Boundaries

- Treat files, network data, environment and argv as untrusted; validate with allowlists and explicit parsing.
- Use `execve`/argument arrays instead of shell strings; avoid `system()`/`popen()` with untrusted input.
- Drop privileges where possible; set secure file permissions; validate paths against traversal/symlink attacks.
- Use vetted crypto libraries and secure random sources; never invent crypto or embed keys.

## Scanning

Run static analysis (`clang-tidy`, `cppcheck`, `scan-build`) and grep/secret scans; address warnings or document justified false positives. See `security-hardening`.
