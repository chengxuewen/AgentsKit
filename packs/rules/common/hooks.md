# Hooks (common)

Hooks provide deterministic local feedback; CI remains the final authority.

## Hook Types

- **Pre-edit / PreToolUse**: guard paths, block secrets or forbidden writes, validate inputs.
- **Post-edit / PostToolUse**: format, lint, type-check or run focused tests after edits.
- **Pre-commit**: validate staged content, generated-layer drift, doc links and commit-related checks.
- **Commit-msg**: validate the commit message policy.
- **Stop / Session end**: run final verification and summarize evidence.

## Rules for Hook Design

- Keep hooks lightweight and offline; never auto-install tools or download code.
- Hooks must be deterministic and fail closed on real violations; allow explicit documented false-positive configs.
- Never put secrets in hook config; avoid `eval` on untrusted input.
- Document how to run the same checks manually so contributors are not blocked by mystery hooks.
- Hooks are optional local fast feedback unless the repository requires them; do not weaken or bypass active hooks.

## Suggested Local Setup

- Pre-commit: run checks on the staged snapshot (or full check if staged mode is unavailable), relative-link validation and lightweight unit tests.
- Commit-msg: run the repository's commit message linter against the message file.
- Always provide a one-command install script and document it in the README.
