# ADR-0014: `.agents/mcp.local.json` Read Boundary and Leak Scanning

- Status: Accepted (2026-12-21, user-adjudicated one by one)
- Related: [docs/adr/0009-offline-fail-closed-mcp-launcher.md](0009-offline-fail-closed-mcp-launcher.md), [PROTOCOL.md](../../PROTOCOL.md), [.agents/memorys/decisions.md](../../.agents/memorys/decisions.md)

## Context

`.agents/mcp.local.json` holds runtime-only local env/secret overrides. Current docs say it is read only by the launcher at runtime, but `gates/mcp.py:53,302-306` also reads it in `check` to compare collected values against generated `.mcp.json`/opencode content for `MCP_LOCAL_SECRET_LEAK`. The implementation is stronger for leak detection but the documented boundary contradicts it. Removing local-file support would break existing templates/launcher behavior and inconvenience users who cannot inject many env vars externally.

## Decision

Adopt **launcher runtime read + `check` read-only leak scan**, documented explicitly:

1. The launcher reads `.agents/mcp.local.json` at runtime to merge server overrides/env.
2. `check` may read `.agents/mcp.local.json` read-only solely to compare its values against generated MCP files; it must never print/echo collected values in human output, JSON findings, logs or error messages, and never writes the file/content into generated output.
3. `sync`, renderers, `mcp list`, `status`, `doctor` and other commands must not read `.agents/mcp.local.json`.
4. Missing/unreadable/invalid local override files are skipped safely by `check`; the file stays untracked/ignored (`.gitignore`) and is never rendered.
5. Update PROTOCOL/README/MANUAL/ADR wording from "only launcher reads" to this precise boundary; tests assert no local values appear in `check` output and `sync` never reads/renders the file.

Implementation/tests are tracked in the accepted v0.2 hardening batch; protocol/docs wording correction can land with the batch. Current behavior already aligns with `check` scanning.

## Consequences

- Real secret leakage (pasted local values into generated files) remains detectable while keeping a narrow, documented read exception.
- Tools/tests must guard against leaking secret values through output/logs; CI without local file simply skips value comparison.
- No file format/CLI breaking change; only documentation accuracy and targeted tests/audit of read sites.

## Implementation update (2026-12-22)

Implemented: the launcher reads `.agents/mcp.local.json` only at runtime; `check` reads it read-only solely for leak detection and never echoes values; `sync`/renderers/`mcp list`/`status`/`doctor` do not read it; tests cover the read boundary and secret-leak behavior.
