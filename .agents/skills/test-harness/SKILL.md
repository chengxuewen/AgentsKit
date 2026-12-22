---
name: test-harness
description: "Use when asked to generate test skeletons from a spec/contract, improve coverage, set up test structure across languages or run targeted tests. Detects the stack, follows AAA/naming conventions and links tests back to requirements."
---

# Test Harness

Tests are executable copies of requirements. Generate and run them systematically.

## Steps

1. **Detect stack and existing setup**: manifests, test dirs, frameworks, commands and coverage config. Reuse project conventions; do not introduce competing frameworks.
2. **Derive cases from requirements**: happy path, boundaries, invalid input, failure/retry paths, compatibility and regressions. Link each test group to the spec/requirement when available.
3. **Generate skeletons**: Arrange-Act-Assert comments/blocks, descriptive names (`test_<module>_<scenario>` or project style), fixtures/fakes at external boundaries, temp dirs for filesystem.
4. **Fill meaningful assertions**: avoid tests that only assert mocks were called or mirror implementation; assert observable behavior/contracts.
5. **Run**: focused tests while iterating, then full relevant suite and coverage; report exact commands/results.
6. **Fill gaps**: identify critical paths without coverage and add only high-value tests; avoid chasing 100% on trivial code.

## Common Conventions

| Stack | Default runners/tools |
|---|---|
| Python | pytest or unittest, coverage.py |
| Rust | `cargo test`, rstest/proptest/mockall where appropriate |
| TS/JS | vitest/jest or project runner, Playwright for E2E |
| Go | `go test -race`, table-driven tests |
| C/C++ | GoogleTest/CTest or project framework |
| Java/Kotlin | JUnit 5, AssertJ/Mockito/Turbine as appropriate |
| C# | xUnit/NUnit + project convention |

## Guardrails

Do not weaken assertions to pass, do not skip tests silently, and keep tests offline/deterministic. For browser flows combine with `browser-testing`; for behavior changes follow `test-driven-development`.
