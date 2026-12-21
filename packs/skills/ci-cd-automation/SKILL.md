---
name: ci-cd-automation
description: "Use when creating or troubleshooting CI/CD pipelines, quality gates, pre-merge checks, dependency audits or platform build matrices. Mirrors every CI job as a reproducible local command and keeps failures actionable."
---

# CI/CD Automation

The pipeline is the gate; every job must be reproducible locally and fail for real reasons.

## Standard Gate Set

Adapt to the stack:
- format check, lint/static analysis, type check/compile
- unit + integration tests; end-to-end on critical flows
- dependency/advisory/license audit
- schema/contract validation
- coverage threshold
- performance regression when performance is a requirement
- packaging/artifact smoke test and docs/link checks for docs repos

## Local Mirror

Document local commands matching CI commands exactly (task runner scripts, Makefile, justfile, npm scripts). Provide a fast inner-loop command and a full pre-merge command. Divergence between CI and local commands is a debugging tax.

## Pipeline Rules

- Pin toolchain/runtime versions and cache dependencies; run multi-OS/Python/etc. matrix where portability matters.
- Use repository secrets only; never echo secrets or commit workflow credentials.
- Platform-specific native dependencies: separate check-only jobs from full Docker/OS-specific build/test jobs and document why.
- Make failures explicit; upload useful logs/artifacts and annotate platform/environment.
- Keep CI authoritative for merges; local hooks are optional fast feedback.

## Pre-Merge Order

format -> lint -> typecheck/compile -> focused+full tests -> audit -> contract/package checks -> coverage/bench. Do not merge red. When fixing CI, reproduce the exact command locally, fix root cause, and add/keep a regression check.
