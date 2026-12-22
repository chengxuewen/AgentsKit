# 11 · Layered Workflow Architecture

English | [简体中文](zh-CN/11-workflow-layering.md)

This document explains the two-layer skill model adopted in [ADR-0037](adr/0037-layered-workflow-entry-skills.md): a small front door of scenario workflows backed by the complete specialist skill library.

## Why Layers

The built-in library intentionally holds deep, reusable expertise. Exposing all of it as equal primary entry points creates avoidable selection cost:

- users must know which of many specialist names fits their current task;
- overlapping trigger descriptions make automatic selection noisier;
- root `AGENTS.md` hides the common paths in a long flat index;
- routing/aliases get duplicated across guides and catalogs.

Merging everything into a few giant skills is not the answer either: monoliths load irrelevant instructions, have broad triggers, duplicate maintenance and become hard to test. The adopted model is **small front door, deep library**:

```text
User intent
   │
   ▼
Workflow entry skill (tier: workflow)       ← 8 scenario entry points
   │  explicit phase plan + loading contract
   ▼
Specialist skill(s) on demand               ← existing 48 atomic skills
   │
   ▼
Roles / teams / rules / gates               ← execution and safety boundaries
```

## Entry Workflows

| Entry workflow | Use for | Required specialist skills |
|---|---|---|
| `deliver-feature` | Feature/product change from idea to verified delivery | `brainstorming`, `spec-driven-development`, `writing-plans`, `incremental-implementation`, `test-driven-development`, `verification-before-completion`, `shipping-and-launch` |
| `review-change` | Reviewing a diff/branch before merge | `requesting-code-review`, `receiving-code-review`, `code-simplification`, `verification-before-completion` |
| `debug-fix` | Bug, crash, failing test or regression | `systematic-debugging`, `test-driven-development`, `verification-before-completion` |
| `refactor-architecture` | Simplifying code or reshaping boundaries | `codebase-design`, `code-simplification`, `incremental-implementation`, `verification-before-completion` |
| `ui-delivery` | Building/polishing UI with accessible browser evidence | `frontend-design`, `accessibility-engineering`, `browser-testing`, `verification-before-completion`, `shipping-and-launch` |
| `security-release` | Security review or release preparation | `security-hardening`, `verification-before-completion`, `shipping-and-launch` |
| `research-decide` | Research leading to a design/decision | `research`, `brainstorming`, `domain-modeling`, `documentation-and-adrs` |
| `docs-governance` | Docs/ADR/memory/agent-governance work | `documentation-and-adrs`, `doc-audit`, `repo-audit`, `self-governance` |

### What an entry workflow contains

Each entry skill is intentionally thin and contains:

1. **User-visible plan**: announce the workflow and phases; name specialist skills as each phase starts; allow explicit skip/override.
2. **Phase flow**: ordered phases with conditions for loading each specialist skill.
3. **Loading contract**: load the specialist `SKILL.md` when the phase starts, follow it fully, do not copy specialist detail into the entry.
4. **Stop/escalate**: stop conditions, approval gates and fallback to `skill-router`/`using-skills` when the request does not fit.

This is an explicit orchestration contract, not hidden recursive invocation. Models/hosts can inspect which specialist skills are required and when they should be loaded.

## Metadata Contract

Workflow skills declare two optional frontmatter fields (default for existing skills is specialist):

```yaml
---
name: review-change
tier: workflow
description: "Use as the default entry workflow ..."
requires: [requesting-code-review, receiving-code-review, code-simplification, verification-before-completion]
---
```

| Field | Values / rules |
|---|---|
| `tier` | `workflow` or `specialist`; omitted means `specialist` |
| `requires` | canonical skill names; required for `workflow` (>= 1), references must exist, no self-reference, workflow entries require specialist skills only (max two layers); specialist skills must not declare `requires` |

`packs/index.json` mirrors workflow metadata for machine-readable selection and pack installation:

```json
{
  "id": "skills/review-change",
  "kind": "skill",
  "path": "skills/review-change/SKILL.md",
  "category": "workflow",
  "tags": ["entry", "workflow"],
  "tier": "workflow",
  "requires": [
    "skills/requesting-code-review",
    "skills/receiving-code-review",
    "skills/code-simplification",
    "skills/verification-before-completion"
  ],
  "summary": "..."
}
```

The skills gate validates frontmatter; `tests/test_presets.py` validates index/frontmatter agreement, description budgets/uniqueness and profile closure.

## Installation and Profiles

`agents-kit packs install` expands workflow dependencies transitively:

```bash
agents-kit packs install skills/review-change
# installs review-change + requesting-code-review + receiving-code-review
# + code-simplification + verification-before-completion
```

Profiles include the entry workflows and all required specialists. Use a profile for a curated starting point:

```bash
agents-kit packs install minimal
agents-kit packs install standard
agents-kit packs install product-delivery
agents-kit packs install frontend
agents-kit packs install backend-security
agents-kit packs install full
```

Built-in profiles are reference-closed: if a profile contains a workflow skill, it must also contain every skill in that workflow's `requires`. Consumers can still install a specialist skill directly; direct specialist calls and old aliases remain valid.

## User Experience Principles

- **Learn a few verbs, keep the deep library**: users normally choose one of eight workflows or name a direct specialist when they know exactly what they want.
- **Progressive disclosure**: workflow metadata is small; specialist bodies are loaded only when their phase starts.
- **Visible orchestration**: the agent announces the workflow and each specialist it loads, and states skipped phases with a reason.
- **Explicit overrides**: users may skip phases, shorten the workflow or call a specialist directly; workflows never trap the user.
- **Safe fallback**: if intent is ambiguous or spans an unlisted combination, `skill-router`/`using-skills` recommends the minimal fit.
- **Root index order**: generated `AGENTS.md`/`AGENTS.zh-CN.md` markers show workflow entry skills first, then specialist skills.
- **CLI discoverability**: `agents-kit -h` explains the layered model, profiles and automatic workflow dependency installation; `--lang zh-CN -h` provides the localized equivalent.

## Maintenance Rules

- Extend an existing specialist skill before creating a new one.
- Add a new workflow entry only for a recurring end-to-end intent that spans multiple specialists.
- Keep workflow bodies short (orchestration only), descriptions trigger-rich and distinct, and the workflow count small (currently eight).
- Update `.agents/` (single source), `packs/index.json` summaries/metadata, profiles, docs/mirrors, tests and self-host ledger together.
- Do not introduce implicit multi-level auto-invocation; keep the two-layer contract inspectable and testable.
- When an entry workflow changes its `requires`, update index metadata, affected profiles, self-host `.agents/targets.json`, and re-run `packs install --declared`, `sync` and full verification.
