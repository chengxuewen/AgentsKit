# Backlog

Open work after the v0.1.0 self-governance, preset, audit-remediation and CLI-completion batches:

1. **Upgrade follow-ups / pack upgrade**: `upgrade` plan/apply/opt-in `.rej` candidates are implemented (ADR-0039, strict fail-closed apply, non-dev write guard) and durable transaction journal/crash recovery is implemented (ADR-0043, `recover [--write]`); remaining: `lock.files` tracking for templates outside the known registry (matching known templates are recorded by `packs install` and mapped entries upgrade), remote/shared pack upgrade semantics and public release upload.
2. **Workspace expansion**: upstream AGENTS worker coordination (`workspace init/adopt` bootstrap implemented in ADR-0040; explicit memory promotion `workspace promote-memory` implemented in ADR-0041; root lock ledger `workspace lock` and atomic `workspace upgrade` implemented in ADR-0042; concurrent-writer coordination/leases remain open, durable transaction journal in ADR-0043 assumes no simultaneous live writer).
3. **Distribution**: sdist packaging is covered by MANIFEST.in/tests; still pending public package index/Gitee Release upload automation and `scripts/dev.py remote` helper.
4. **Adapters/hosts**: Claude/Cursor/Codex contract adapters beyond disabled placeholders; optional/domain third-party packs under `packs/optional/`.
5. **Packs UX**: remote/shared packs; independent pack version metadata; evaluate additional external memory engines (Mem0/Graphiti/Cognee/Letta) and optional semantic/embedding recipes (`packs list`/`packs info` catalog commands are implemented).
6. **Automation**: EN/ZH docs parity, anchor/Markdown style checks (`check-doc-links.py`) and commit-range lint (`commit-lint.py --range` in CI) are implemented; remaining: document signed/merge policies if needed, dedicated packaged-artifact smoke job in CI (currently covered by the full unittest suite) and public release upload automation.
7. **Runtime probes**: richer Playwright browser detection portability, MCP launch smoke tests, clearer Windows `.cmd` wrapper tests where CI covers Windows.
8. **CLI discoverability polish**: optional shell completion, explicit `agents-kit help <command>` alias/command grouping, and richer per-action examples if requested; core `-h` contract (concise options, examples, exit codes, labels, bilingual) is already in place.
