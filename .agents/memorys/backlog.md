# Backlog

Open work after the v0.1.0 self-governance, preset and audit-remediation batches:

1. **Reserved CLI surfaces**: implement `check --staged`, `check --worktrees`, `sync --worktrees`, `init --with-hooks`, and `-v/--verbose`; keep explicit exit 2 until implemented (ADR-0013).
2. **Upgrade / pack upgrade**: implement `upgrade --to VERSION` and 3-way merge using `kit.lock` baselines, conflict reporting (`.rej`/review), and pack update semantics; `upgrade` is currently a placeholder (exit 2).
3. **Workspace expansion**: `workspace init/adopt`, shared-memory promotion workflow, workspace-level upgrade/lock and upstream AGENTS worker coordination.
4. **Distribution**: sdist packaging is covered by MANIFEST.in/tests; still pending public package index/Gitee Release upload automation and `scripts/dev.py remote` helper.
5. **Adapters/hosts**: Claude/Cursor/Codex contract adapters beyond disabled placeholders; optional/domain third-party packs under `packs/optional/`.
6. **Packs UX**: `packs list/info` catalog commands; remote/shared packs; independent pack version metadata; evaluate additional external memory engines (Mem0/Graphiti/Cognee/Letta) and optional semantic/embedding recipes.
7. **Automation**: EN/ZH docs parity, anchor and Markdown style checks are now part of `scripts/check-doc-links.py` (`DOC_PARITY_OK`/`DOC_STYLE_OK`, run by CI/verify/pre-commit); remaining: commit-range lint expansion, document signed/merge policies if needed, dedicated packaged-artifact smoke job in CI (currently covered by the full unittest suite).
8. **Runtime probes**: richer Playwright browser detection portability, MCP launch smoke tests, clearer Windows `.cmd` wrapper tests where CI covers Windows.
9. **Ecosystem scanner maintainability**: split `scripts/ecosystem_scan.py` (1238 lines; `scan_repository`/`render_markdown`) into cohesive stdlib modules and consider splitting the large adapter test module; defer during review-fix batch to keep behavior-preserving validation focused.
10. **Workspace gate helper expansion**: share adapter-output and MCP-output finding helpers between `gates/drift.py`/`gates/mcp.py` and `services/workspace.py`; `workspace check` now propagates adapter warnings, but duplicated checks remain a maintenance risk.
11. **CLI discoverability polish**: optional shell completion, explicit `agents-kit help <command>` alias/command grouping, and richer per-action examples if requested; core `-h` contract (concise options, examples, exit codes, labels, bilingual) is already in place.
