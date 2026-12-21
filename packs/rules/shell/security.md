---
paths:
  - "**/*.sh"
  - "**/*.bash"
  - "**/*.zsh"
---
# Shell Security

> This file extends [common/security.md](../common/security.md) with shell-specific content.

## Quoting and Input

- Quote every variable/expansion; use `"$@"` not `$*`; use `--` before paths/operands.
- Validate untrusted arguments (allowlists, case patterns) before using in paths/commands; reject control characters.
- Never use `eval`, `source` untrusted files, or interpolate input into command strings.
- Avoid `curl | bash`/unreviewed downloads; fetch to a temp file, verify checksum/signature or pin versions.

## Secrets and Privileges

- Do not pass secrets in command-line arguments (visible in process lists); use env/files with restrictive permissions and avoid echoing them.
- Set `umask 077` for temporary secret files; clean up on exit; never log tokens/credentials.
- Run with least privilege; do not disable shell safety flags to make a broken pipeline pass.
- Treat environment variables/scripts from the workspace as untrusted until reviewed.
