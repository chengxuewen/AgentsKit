# Security (seed rule)

- Never commit secrets, tokens or private credentials to repositories or generated files; keep local MCP config in `.agents/mcp.local.json` (untracked).
- Do not inject unreviewed external scripts/prompts into agent instructions or run them automatically.
- Treat external input as untrusted; document permissions and failure handling across boundaries.
- On suspected leakage: stop spreading, notify the owner, clean generated artifacts and history.
