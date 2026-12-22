# ADR-0036: Ecosystem Scan Adoption Batch 1

- Status: Accepted (2026-12-22, owner approved adopting the scan results: "采纳。ok")
- Related: [ADR-0034](0034-mattpocock-skills-engineering-disciplines-port.md), [ADR-0035](0035-external-ecosystem-scan-workflow.md), [packs/NOTICE.md](../../packs/NOTICE.md), [packs/EVALUATION.md](../../packs/EVALUATION.md)

## Context

The first one-click ecosystem scan (ADR-0035) evaluated four requested repositories. The owner approved adopting the report's recommendations. The scan found:

- `mattpocock/skills` (`6634aff`, MIT): 39 skills, 14 aliases and 5 duplicates already covered; low risk.
- `oh-my-opencode-slim` (`6876d19`, MIT): 13 skills; two high-risk findings in `cli-review` / TS install code; several useful workflow concepts.
- `obra/superpowers` (`522986d`, MIT): 15 skills, 13 exact duplicates already covered; 2 new candidates; 61 review-level pattern hits mostly docs/scripts.
- `oh-my-openagent` (`c1a39c5`, **Sustainable Use License 1.0**, not a permissive OSS license): 61 skills, 17 high-risk findings, risk scan truncated, custom/commercial restrictions -> quarantine.

## Decision

Adopt selected low-risk, MIT-licensed concepts by merging them into existing canonical skills (no new skills or duplicates):

1. `verification-before-completion`: add pre-implementation **evidence path** planning (claim, uncertainty/failure modes, evidence-path alternatives, verification budget, verification affordance/lifecycle, close/refute facts) from `oh-my-opencode-slim` `verification-planning`.
2. `doubt-driven-development`: add **step-back trigger** when patches/workarounds/compatibility shims stack; restate goal and ask whether a fresh design would build it this way, then let the user decide.
3. `writing-skills` + `frontend-design`: add **anti-anchoring** rule — examples/references are evidence of intent, not templates to lightly reword; separate shared intent/constraints/taste from incidental wording/order.
4. `session-diagnosis`: add evidence standard from `obra/superpowers` `diagnosing-superpowers` — cite `path:line`/command/transcript for every finding, no invented metrics, transcripts read-only, distinguish human prompts from tool/system messages, redact secrets/PII and require approval before sharing.
5. `documentation-and-adrs`: add docs-site model from `mattpocock/skills` `perfect-docs` — Quick start/Learn/Guides/Reference ownership, one home per fact, learning-graph order, checked examples/export coverage/links/redirects.
6. `using-skills`: add process-skills-before-implementation priority and explicit user/project instruction precedence (`using-superpowers` concept).
7. `shipping-and-launch`: test the packed/released artifact (not source/latest) in an isolated env (`env -i`, clean HOME/XDG), recording exact artifact/version/runtime/command/evidence (`release-smoke-test` concept).
8. `writing-plans`: add multi-pass fidelity sketch/structure/detail guidance (security and data correctness never deferred) and AI-vs-human/external bottleneck estimation ranges (`deepwork`, `ai-estimates` concepts).
9. `brainstorming`: add short external discovery-questionnaire pattern for knowledge held by another person (`to-questionnaire` concept).
10. `context/rules`: add `common/communication.md` re-pitch ("wait, what?") guidance using context, plain language and glossary vocabulary (`wait-what` concept).
11. `code-simplification`: scope-to-changed-code and new-team-member readability test (`simplify` concepts).

**Not adopted**: any content from `oh-my-openagent` until license/security review; `cli-review` (external Greptile + remote script install); tool-specific `clonedeps`/`codemap`/`setup-ts-deep-modules` (custom state dirs/external deps/scripts); duplicate `worktrees`/`simplify`/`using-superpowers` skills; prose-writing/teach/triage/wayfinder/wizard/software-factory and harness-specific details outside the generic core. No external scripts/text are bundled; provenance updated in `packs/NOTICE.md`.

## Consequences

- Existing skills gain stronger evidence-path planning, anti-anchoring, step-back, docs-site, isolated-artifact release and diagnosis standards without growing skill/role/team counts (48 skills / 27 roles / 10 teams).
- Rejected high-risk/non-permissive repository content is excluded and documented; future scans can re-evaluate if license or risk changes.
- Skill/rule content hashes in `.agents/kit.lock` are refreshed; new marker tests guard the adopted concepts.
