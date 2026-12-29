# Status

- Project: **AgentsKit** v0.1.0 (`agents-kit` / Python package `agents_kit`), Python 3.8+ standard-library CLI and governance toolkit.
- Current state: local `main` (private-use scope; no public PyPI/uvx/pipx/release publication, no attestation/SBOM/signing workflow). Self-governance tree, generated layer and pack ledger are synced and healthy. The `0.2.0` remediation plan and long-range roadmap live in [expert-panel remediation plan](../../docs/plans/2026-12-29-expert-panel-remediation.md) and [long-range plan](../../docs/plans/2026-12-29-long-range-plan.md); owner adjudications D-01..D-09 and L1..L7 are recorded there.
- Implemented snapshot:
  - CLI: global `--repo`/`--kit-bin`/`--lang`/`--version`/`-v,--verbose`; `init --mcp --with-hooks --with-root-docs --memory`, `adopt`, `packs list/info/install`, `workspace init/adopt/lock/upgrade/promote-memory/list/validate/check/sync`, `recover`, `sync` (`--worktrees`), `check` (`--nested`, `--staged`, `--worktrees`), `status`, `doctor`, `mcp list/status/enable/disable`, `dev install-cache`, and `upgrade` dry-run/fail-closed apply/opt-in `--write-rejects`.
  - MCP: schema 2 catalog (4 built-ins), `.agents/mcp.json` schema 2 selection/overrides/custom entries, legacy schema 1 read/migration, default fetch with explicit offline opt-out (`allow_fetch`/`AGENTS_KIT_MCP_OFFLINE`), generated thin launchers, and root `agents-mcp` guidance router/usage report (ADR-0031, ADR-0046).
  - Host adapters: OpenCode (native skills + v2 `permissions` agents), project/MCP, CodeBuddy (`.md` rules with block-list `paths`, skills/agents), Qoder (rules/skills/agents); `claude`/`cursor`/`codex` remain disabled/unimplemented interfaces until an owner-approved adapter ADR.
  - Governance: `.agents/` single source for built-in content and local project rules/role/memory; `packs/` is a thin catalog/profiles/templates/metadata layer; `sync` generates MCP files, adapter outputs, root AGENTS markers and cache assets; `check` covers MCP/skills/rules/memory/drift plus nested/staged/worktree modes; durable transaction journal + `recover` covers guarded writes/deletes (ADR-0043).
  - Current content counts: 17 rule packs / 105 rule files, 58 skills (8 workflow entries + 50 specialist skills), 27 expert roles (plus local maintainer role), 10 teams, 5 memory templates; self-host ledger records 112 declared packs / 200 files with zero overrides.
  - Memory: cold `.agents/memorys/*.md` canonical; optional external backends `basic-memory`/`reme` and offline `sqlite-fts5` sidecar materialized only in git-ignored cache; `markdown`/`none` avoid MCP; no memory engine in core (ADR-0026, ADR-0027, ADR-0045).
- Verification anchors (run locally; do not store volatile test counts here):
  - `python3 scripts/run_tests.py --jobs 6`
  - `python3 scripts/check-doc-links.py` (`RELATIVE_LINKS_OK`, `DOC_PARITY_OK`, `DOC_STYLE_OK`)
  - `PYTHONPATH=. python3 -m agents_kit --repo . check --json`
  - `python3 scripts/commit-lint.py --message-file <message-file>`
- Current rollout and private-use notes:
  - MCP usage rollout remains pending until the trial window ends (`2027-01-12T02:00:00Z`) and at least 10 project sessions are recorded; otherwise the result is `inconclusive` and no server is disabled. Host e2e evidence must stay honest (`exit0_only`/`router_unverified` until positive instruction evidence and named owner/date sign-off exist).
  - Deferred/not planned: remote/shared packs and per-pack versions, ADR-0010/0011 implementations, MCP remote HTTP headers/OAuth/CIMD unless re-opened by ADR, long-tail host adapters, extra locales, personal global skill install, public package/release publication and signing/SBOM/attestation workflows.
  - Authoritative decisions live in [docs/adr/README.md](../../docs/adr/README.md); remaining backlog is tracked in [backlog.md](backlog.md) and the active plans.
