# Security Policy

English | [简体中文](SECURITY.zh-CN.md)

## Supported Versions

Security fixes are applied to the latest released version (`0.1.x`) and the current `main` branch. Older unreleased snapshots are not separately maintained.

## Reporting a Vulnerability

Please do **not** open a public issue for suspected vulnerabilities or include exploit details, secrets, tokens, private repository data, or `.agents/mcp.local.json` contents in public reports.

Report problems privately to the repository owner/maintainer (`chengxuewen`) through the canonical repository's private message/security channel (Gitee) or, when using the GitHub mirror, the repository's private security advisory channel.

Include:

- affected version/commit and operating system/Python version
- command or workflow that triggers the issue
- minimal reproduction steps and expected vs actual behavior
- impact assessment and any suggested fix, if known
- redacted logs/config excerpts only

You should receive an acknowledgement when the report is reviewed. Please allow time for triage and a coordinated fix before public disclosure.

## Scope

In scope: path traversal or symlink escapes in guarded writes/reads, transaction journal/recovery safety, pack/asset assembly or release artifact integrity, unexpected code execution through generated launchers/hooks/templates, secret leakage into tracked/generated files, and fail-open behavior in `check`/`sync`/`upgrade`/`recover`.

Out of scope: vulnerabilities in external MCP servers or memory frameworks that users install separately (report them to their maintainers), and risks from executing untrusted project code or custom MCP commands that the user explicitly configures.

## Release Integrity

Release artifacts are built from a tagged commit by `scripts/build_release.py` / CI and accompanied by `SHA256SUMS`. Verify checksums before installing local or downloaded artifacts; prefer immutable versioned releases over moving branches.
