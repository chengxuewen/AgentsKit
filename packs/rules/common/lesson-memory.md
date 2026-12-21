# Lesson Memory and Self-Correction

When something fails, surprises you or the user corrects an approach, capture the lesson in `.agents/memorys/` instead of relying on conversation memory.

## Triggers

- Build/compile/test failure after an edit
- Same class of error appears twice, or debugging took more than a few attempts / long session
- User points out a missed issue or corrects a preference
- Discovery of an existing community/project solution or a non-obvious pitfall
- Dependency/tooling incompatibility or a broken generated artifact

## Where to Write

| File | Content | Format |
|---|---|---|
| `.agents/memorys/pitfalls.md` | Problem, root cause, fix, verification, prevention | `## PIT-<n>: <title> (<date>)` |
| `.agents/memorys/decisions.md` | Architecture/process decisions and trade-offs | ADR-style decision entry |
| `.agents/memorys/conventions.md` | Durable naming/verification/preference rules | short rule + check command |
| project rules | Mechanical prevention (command/check/block condition) | rule with executable check |

## Quality Bar

A good lesson is **specific, actionable, verifiable and deduplicated**:
- Include the exact symptom and root cause, not "be careful".
- Include a command or concrete check and a pass/fail criterion.
- State what not to repeat and when to stop/ask.
- Search existing memory first; update/merge instead of duplicating.

Prefer a CI/pre-commit gate only for repeated or high-cost failures; record them first, then automate.
