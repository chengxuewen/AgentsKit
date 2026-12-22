# Backlog

Open work after the v0.1.0 self-governance, preset, audit-remediation and CLI-completion batches:

1. **Upgrade apply / pack upgrade**: read-only `upgrade --to VERSION --dry-run [--json]` planning is implemented (ADR-0039, hash-based 3-way actions/conflicts/version updates); remaining: guarded atomic apply writes, `.rej` upstream candidates, generic `lock.files` template upgrade mapping, and pack upgrade semantics beyond the running kit artifact.
2. **Workspace expansion**: `workspace init/adopt`, shared-memory promotion workflow, workspace-level upgrade/lock and upstream AGENTS worker coordination.
3. **Distribution**: sdist packaging is covered by MANIFEST.in/tests; still pending public package index/Gitee Release upload automation and `scripts/dev.py remote` helper.
4. **Adapters/hosts**: Claude/Cursor/Codex contract adapters beyond disabled placeholders; optional/domain third-party packs under `packs/optional/`.
5. **Packs UX**: remote/shared packs; independent pack version metadata; evaluate additional external memory engines (Mem0/Graphiti/Cognee/Letta) and optional semantic/embedding recipes (`packs list`/`packs info` catalog commands are implemented).
6. **Automation**: EN/ZH docs parity, anchor/Markdown style checks (`check-doc-links.py`) and commit-range lint (`commit-lint.py --range` in CI) are implemented; remaining: document signed/merge policies if needed, dedicated packaged-artifact smoke job in CI (currently covered by the full unittest suite) and public release upload automation.
7. **Runtime probes**: richer Playwright browser detection portability, MCP launch smoke tests, clearer Windows `.cmd` wrapper tests where CI covers Windows.
8. **CLI discoverability polish**: optional shell completion, explicit `agents-kit help <command>` alias/command grouping, and richer per-action examples if requested; core `-h` contract (concise options, examples, exit codes, labels, bilingual) is already in place.
