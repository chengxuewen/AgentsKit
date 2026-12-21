---
name: documentation-and-adrs
description: "Use when making architectural or process decisions, changing APIs/behavior or improving project documentation. Writes concise ADRs, API/reference docs and inline explanations of why, keeps English/zh mirrors and links in sync and avoids stale or duplicated docs."
---

# Documentation and ADRs

Document the *why* and the contracts; keep docs close to the code and verifiable.

## ADR Workflow

Use for decisions that affect architecture, contracts, dependencies, data, operations or team workflow. Default path `docs/adr/NNNN-title.md` (or project convention):

```markdown
# ADR-NNNN: <decision title>
- Status: Proposed | Accepted | Superseded by ADR-XXXX | Deprecated
- Context: constraints/forces and evidence
- Decision: what was chosen and scope
- Alternatives: options considered and why rejected
- Consequences: trade-offs, migration/rollback, follow-up work
- References: code/docs/issues/benchmarks
```

Keep ADRs immutable once accepted; supersede rather than rewrite history. Update the index and memory summary.

## Documentation Types

- **README/how-to**: setup, commands, examples that actually run; no claims about unimplemented features.
- **API/reference**: signatures, contracts, errors, compatibility, examples.
- **Architecture/module docs**: boundaries, data flow, failure handling, ownership.
- **Inline comments**: explain non-obvious *why*, invariants and workarounds; do not narrate obvious code.

## Rules

- Prefer single source of truth; link instead of duplicating; update English primary and localized mirrors together.
- Verify relative links, code samples and commands; remove or mark stale docs/placeholders honestly.
- Use plain, concise language with concrete examples and dates/versions where facts can age.
