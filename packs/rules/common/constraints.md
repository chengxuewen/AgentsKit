# Constraints (seed rule)

> Seed template in AgentsKit `packs/rules/common`; projects may override or extend.

1. Verify immediately after every change; on failure stop, re-read and restore — never stack a fix on an unverified failure.
2. Never weaken or bypass a gate/test to make a change pass.
3. Never hand-edit a generated layer; edit `.agents/` source and run `agents-kit sync`.
4. Do not commit, push or publish without explicit owner authorization.
5. Every conclusion carries evidence (reproducible command or file:line); label unverified inferences as speculation.
