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

## Docs-Site Model (when a project has a documentation site)

- **Sections own kinds of facts**: `Quick start` gets a reader from install to working code for each mode; `Learn` teaches concepts in learning-graph order (A before B when B depends on A); `Guides` cover one task; `Reference` has one entry per public export. Each fact has one **home**; other pages link to it with a one-line gloss.
- Check code examples against the current source, cover every public export, link export mentions to Reference and entries back to Learn, resolve internal links/anchors and provide redirects/aliases for moved pages. Prefer automated checks where practical.
- Keep prose problem-first and low-load; avoid forward mentions of concepts before their home in reading order; reserve asides/folds for optional depth.

## Rules

- Prefer single source of truth; link instead of duplicating; update English primary and localized mirrors together.
- Verify relative links, code samples and commands; remove or mark stale docs/placeholders honestly.
- Use plain, concise language with concrete examples and dates/versions where facts can age.
