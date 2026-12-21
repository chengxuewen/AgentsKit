# packs

Built-in AgentsKit template packs: the canonical source for new projects and upgrades. Layout:

```text
packs/
  targets/default.json     default host declarations (schema 3)
  mcp/servers.json         schema 2 built-in MCP pin catalog (4 servers: codegraph/playwright/serena/mcap)
  rules/<pack>/*.md        rule packs (common = cross-language baseline, others by language/domain)
  skills/<name>/SKILL.md   skill packs (frontmatter + body)
  agents/<role>.md         role card templates
  memorys/                 memory file templates
```

Rules:

- Files in packs are kit-managed canonical sources; projects record installed hashes in `.agents/kit.lock` and preserve local modifications on `upgrade`.
- Never store real secrets or local machine paths here.
- Generated files must not embed kit version; only `kit.lock` records version.
- Adding/changing a pack requires tests and a CHANGELOG entry.
- Default pack language is English; locale-specific packs (e.g. `zh-CN`) may be added under explicit locale paths without changing the protocol.
