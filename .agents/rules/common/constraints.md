# Constraints (common)

Always-on safety rules for any project using `.agents/`. Projects may add stricter rules; they must not weaken these.

1. **Verify immediately after every change.** On failure, stop, re-read the current state and restore before trying another fix; never stack an unverified fix on an unverified failure.
2. **Never weaken or bypass a gate, test or hook** to make a change pass. Fix the source or the validator instead.
3. **`.agents/` is the single source of truth** for rules, skills, roles, teams and memory. Do not create `.outrigger/` or a parallel config tree.
4. **Never hand-edit a generated layer.** Edit `.agents/` or templates and run the project's sync command; generated files come from source.
5. **Do not commit, push or publish without explicit owner authorization.** Never use `--no-verify` to skip hooks.
6. **Evidence over claims.** Every conclusion or completion claim carries a reproducible command or file:line reference; label unverified inference as speculation.
7. **Confirm before non-trivial or irreversible work.** Present options and wait for explicit approval before multi-step plans, architecture changes, dependency additions, migrations, destructive commands or external side effects.
8. **No real secrets in tracked files.** Keep local overrides in untracked files such as `.agents/mcp.local.json`; never render them into generated files.
9. **Preserve unrelated work.** Do not rewrite, delete or reformat code you did not need to change; respect existing user modifications.
10. **Stop on ambiguity.** If requirements conflict or a decision changes the design, ask instead of guessing.
