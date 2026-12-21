---
name: mcp-server-builder
description: "Use when designing, implementing or reviewing an MCP server or integrating MCP tools into a project. Covers tool/resource/prompt schemas, transport choices, authentication and least-privilege boundaries, input validation, error handling, testing and safe local configuration."
---

# MCP Server Builder

Build small, safe, well-described MCP servers that an agent can use reliably.

## Design First

1. **Capabilities**: list concrete tools/resources/prompts with names, purpose, inputs, outputs and side effects. Prefer few focused tools over one mega-tool; avoid exposing secrets or internal admin surfaces.
2. **Schemas**: define strict JSON schemas/types for inputs/outputs; validate at the server boundary; return actionable errors without leaking stack traces/secrets.
3. **Transport**: choose stdio for local project integration (default) or HTTP/SSE only when required; document startup, environment variables and working directory. For AgentsKit-managed projects, add entries in `.agents/mcp.json` (keep local secrets in `.agents/mcp.local.json`, never commit/render them).
4. **Security**: least privilege, allowlisted paths/commands, parameterized queries/args, no arbitrary shell/eval from untrusted input, bounded timeouts/output sizes, auth for remote transports, rate limits.
5. **Reliability**: idempotency where relevant, cancellation/timeouts, deterministic output, clean shutdown, structured logs without secrets.

## Implementation and Testing

- Keep handlers small and testable; separate protocol/schema from business logic.
- Add unit tests for validation/error paths and an integration/smoke test that starts the server, lists tools, invokes representative success/denied/error calls.
- Test missing dependencies/tools fail clearly; never auto-install packages or fetch code at runtime unless explicitly configured.
- Document install/run commands, required dependencies, permissions and troubleshooting.

## Review Checklist

- [ ] Tool descriptions are clear enough for model selection
- [ ] Inputs validated; outputs bounded; errors sanitized
- [ ] Secrets/local overrides excluded from repo and generated configs
- [ ] Tests cover success, invalid input, auth/permission failure and timeout
- [ ] Usage/transport documented and verified locally
