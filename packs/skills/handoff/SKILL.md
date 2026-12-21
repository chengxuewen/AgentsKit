---
name: handoff
description: "Use when ending a session, switching agents or pausing long-running work and another person/agent must continue. Produces a concise handoff document with goal, current state, decisions, evidence, open issues, file map and next steps."
---

# Handoff

Compact the current context so another agent or human can continue without rediscovering everything.

## Handoff Contents

1. **Goal and scope**: what we are trying to accomplish, acceptance criteria and non-goals.
2. **Current state**: done / in progress / not started; where code lives; branch/worktree and uncommitted files; generated artifacts status.
3. **Decisions and constraints**: important choices, trade-offs, links to ADRs/memory, approval boundaries.
4. **Verification evidence**: exact commands run and results; what failed or remains unverified.
5. **Open issues and risks**: blockers, hypotheses, next questions, known pitfalls.
6. **Next steps**: ordered, small, actionable tasks with file paths/commands.
7. **Environment**: dependencies/tool versions, how to run/test locally (no secrets or local tokens).

## Rules

- Keep it short (aim <=1 page); link to detailed docs/logs instead of pasting them.
- Never include secrets, credentials, private tokens or local-only override values.
- Store where the project expects (`.agents/memorys/status.md`, `docs/handoff/...` or the requested file) and mention the path in your final message.
- Distinguish verified facts from assumptions; do not claim tests passed if they were not run.
