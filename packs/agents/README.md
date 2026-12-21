# packs/agents

Role card templates (`.agents/agents/<role>.md`). Suggested frontmatter:

```yaml
---
name: code-reviewer
description: Review a diff for correctness, evidence, and regression risk.
mode: subagent
read_only: true
tools: [read, grep, glob, shell]
skills: [code-review-and-quality]
model: inherit
---
```

AgentsKit maps tools/permissions per host during rendering; read-only roles must deny edit/write/shell and execution MCP tools that could bypass restrictions.
