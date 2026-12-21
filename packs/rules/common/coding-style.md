# Coding Style (seed rule)

- Follow existing project structure and naming; keep changes local and rollback-friendly.
- Avoid unnecessary dependencies; AgentsKit itself uses Python 3.8+ standard library only.
- Deterministic output: identical input produces byte-identical generated results.
- Generated files omit tool version; version lives only in `.agents/kit.lock` and `status`.
