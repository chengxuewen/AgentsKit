# Code Review (AgentsKit)

Project-specific review checklist for AgentsKit changes. The reusable generic role card lives in [`.agents/agents/code-reviewer.md`](../../agents/code-reviewer.md); reusable review workflow lives in the installed skills under `.agents/skills/`.

- Review changes against [PROTOCOL.md](../../../PROTOCOL.md), [CONSTRAINTS.md](../../../CONSTRAINTS.md), the project rules in [.agents/rules/agentskit/](constraints.md), the shared pack baseline in [.agents/rules/common/](../common/), and [docs/commit-conventions.md](../../../docs/commit-conventions.md).
- Focus on correctness, guard/security invariants, deterministic output, Python 3.8/stdlib compatibility, cross-platform behavior and missing or weak tests.
- Verify claims with reproducible commands or file:line evidence; label speculation explicitly.
- Do not edit files or run mutating commands during review; report findings by severity with concrete file references.
- Check that commit messages follow [scripts/commit-lint.py](../../../scripts/commit-lint.py) and that generated files were updated from source rather than hand-edited.
