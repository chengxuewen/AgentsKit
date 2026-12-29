# Memory Switch CLI Implementation Plan

Status: Planned (not implemented) — the `memory switch` command has not landed; Task 8 is proposed and requires separate approval.

Goal: add an interactive, fail-closed `agents-kit memory switch [BACKEND]` command that changes the memory backend without hand-editing JSON, while keeping explicit non-interactive flags for automation.

Architecture: the CLI collects a validated backend choice and delegates to a new service that reuses `parse_memory_config`, MCP collision checks, guarded transactional `RenderPlan` writes and the existing `sync` pipeline. Cold `.agents/memorys/*.md` content is never rewritten; interactive prompts are a thin TTY-only wrapper over the same flags-backed code path.

Tech stack / constraints: Python 3.8+ standard library only, no new runtime dependencies, localized CLI strings in both `en` and `zh-CN`, English plus zh-CN documentation mirrors, protocol/ADR updated before implementation, commits only when the owner explicitly requests them.

## Decision Ledger

| ID | Decision | Authority | Ruling | Status |
|---|---|---|---|---|
| D-01 | CLI surface | Owner-approved direction | Add top-level `memory` command with a single `switch [BACKEND]` action; no memory storage/query subcommands and no new `mcp` toggle path. | Accepted |
| D-02 | Interactive trigger | Delegated default | Interactive fixed-list menu only when `BACKEND` is omitted, stdin is a TTY and `--json` is absent; explicit `BACKEND` never prompts; non-TTY without `BACKEND` exits 2 with usage. | Accepted |
| D-03 | Menu and cancel semantics | Delegated default | Show five backends in canonical order (`basic-memory`, `reme`, `sqlite-fts5`, `markdown`, `none`) with current marker, descriptions, default MCP server name and install hint; accept number or exact backend id; `q` or EOF cancels; confirmation defaults to no; cancel or decline exits 0 with zero writes. | Accepted |
| D-04 | Config write shape | Delegated default | Write string shorthand `"memory": "<backend>"` while preserving all other `targets.json` fields; object-form custom fields remain advanced manual configuration; `--dry-run` shows the planned diff without writing. | Accepted |
| D-05 | Apply and sync behavior | Delegated default | Preflight backend parsing, MCP name collision, required templates, guard and `.gitignore` checks before any write; apply config changes atomically; then run existing `sync`; if `sync` fails, restore previous config files and return exit 2. | Accepted |
| D-06 | Missing memory templates | Delegated default | Active non-`none` backends require the five `.agents/memorys/*.md` files; if missing, fail closed before writes with the exact `packs install memorys/status memorys/conventions memorys/decisions memorys/pitfalls memorys/backlog skills/memory-curation` hint; never auto-write canonical memory. | Accepted |
| D-07 | `.gitignore` handling | Delegated default | Switching to an MCP backend appends the same `.cache/agents-kit/` block as `init` when absent; `markdown`/`none` do not touch `.gitignore`; unreadable or symlinked `.gitignore` fails closed before writes. | Accepted |
| D-08 | JSON and output contract | Delegated default | `--json` requires explicit `BACKEND`; JSON includes `repo`, `ok`, `dry_run`, `interactive`, `from`, `to`, `mcp_server`, `changed`, `written`, `would_write`, `config_path`, `sync`, `available`, `install_hint`, `errors`, `warnings`; human output is localized and prints backend availability plus install hint when relevant. | Accepted |
| D-09 | Help and docs coverage | Delegated default | Add `-h` coverage at root, `memory`, and `memory switch` levels with examples and exit-code behavior; update CLI/config/memory references EN and zh-CN, README/MANUAL mirrors, CHANGELOG and project memory. | Accepted |
| D-10 | Governance and scope | Owner-approved direction | Record the next free ADR number at landing (mcp-usage-assurance has claimed ADR-0046; this plan takes the next free number, ADR-0047, and syncs references in the same change) amending ADR-0027 to permit this single switch command; no engine, daemon, network, auto-install, workspace mutation, backend-specific custom object editing or host session reload automation. | Accepted |
| D-11 | Current `local-serena` failure | Owner ruled: fix (option A) | Added project-owned `pixi.toml` (workspace, `serena` environment, Python 3.12, `serena-agent == 2.1.0`, task `mcp-serena = "serena start-mcp-server --context=ide --project-from-cwd"`), ignored `.pixi/`, and verified the real launcher initialize handshake returns Serena 2.1.0; readiness probing/documentation hardening remains Task 8. | Implemented 2026-12-28 |
| D-12 | `remote-desktop` MCP ownership | Investigation fact | Not defined in `.agents/mcp.json`, `packs/mcp/servers.json`, `.mcp.json`, `.opencode/opencode.json` or the generated AgentsKit layer; it is injected by the current Orca/OpenCode host session and is outside `memory switch`, `mcp enable/disable` and drift checks. | Accepted (documented) |
| D-13 | Missing `local-playwright` MCP | Owner requested presence; catalog default unchanged | Enabled in this repository via `agents-kit mcp enable local-playwright` + `sync`; verified the launcher initialize handshake returns the Playwright MCP server. New projects still keep the catalog default `enabled: false`; `memory switch` never auto-enables it. | Implemented in repo 2026-12-28 |

## Assumptions and Open Questions

- Assumption: the owner accepts `memory` as a new top-level command family with only `switch` for now; this amends the "no memory subcommand tree" wording in ADR-0027.
- Assumption: switching resets object-form `memory` configuration to shorthand defaults; users needing custom `workspace`, `digest` or `mcp_server` continue to edit the object manually.
- Open question: none blocking; any request for non-default object fields through flags is deferred to a later owner-approved ADR.

## Task 1: Protocol and ADR first

Blocked by: None
Files: create `docs/adr/0047-memory-switch-cli.md` and `docs/zh-CN/adr/0047-memory-switch-cli.md` (mcp-usage-assurance claimed ADR-0046; this plan uses ADR-0047; update sibling references in the same change); modify `PROTOCOL.md`, `PROTOCOL.zh-CN.md`, `docs/adr/README.md`, `docs/zh-CN/adr/README.md`, `.agents/memorys/decisions.md`

1. Write the next-free ADR (see D-10; coordinate with the sibling mcp-usage-assurance plan) recording D-01 through D-10, its amendment to ADR-0027 and non-goals.
2. Update PROTOCOL §2.7 minimal CLI surface and command list in both languages to include `memory switch [BACKEND]`.
3. Add ADR index rows and a decisions summary entry.
4. Verify: `python3 scripts/check-doc-links.py` (expect `RELATIVE_LINKS_OK`, `DOC_PARITY_OK`, `DOC_STYLE_OK`).

## Task 2: Help contract and i18n strings

Blocked by: Task 1
Files: modify `agents_kit/i18n.py`, `agents_kit/cli/parser.py`; test `tests/test_cli.py` or a new `tests/test_memory_switch.py`

1. Write failing help tests asserting `-h` lists `memory`, `memory -h` lists `switch`, and `memory switch -h` includes backend argument, TTY/non-TTY behavior, `--dry-run`, `--json`, examples and docs link in `en` and `zh-CN`.
2. Run: `python3 -m unittest tests.test_memory_switch` (expect failure).
3. Add localized i18n keys for command/action help, epilog, prompt text, summaries, errors and hints in both catalogs.
4. Add the `memory` parser with `switch` action, optional positional `BACKEND`, `--dry-run`, `--json` and `_add_common`.
5. Run: `python3 -m unittest tests.test_memory_switch tests.test_cli` (expect pass).

## Task 3: Non-interactive switch core

Blocked by: Task 2
Files: create `agents_kit/services/memory.py`; modify `agents_kit/services/__init__.py` if needed and `agents_kit/cli/dispatch.py`; test `tests/test_memory_switch.py`

1. Write failing service/CLI tests for explicit backends (`basic-memory`, `reme`, `sqlite-fts5`, `markdown`, `none`), invalid backend exit 2 with zero writes, dry-run zero writes, idempotent same-backend no-op, and JSON fields from D-08.
2. Run: `python3 -m unittest tests.test_memory_switch` (expect failure).
3. Implement target loading, `parse_memory_config` validation, string-shorthand update preserving other keys, guarded `RenderPlan` with atomic apply, and human/JSON output.
4. Implement preflight checks for MCP server collision, required memory templates, forbidden paths and `.gitignore` update for MCP backends.
5. Implement automatic `run_sync` after config write and compensating restore of prior config files when `sync` fails.
6. Run: `python3 -m unittest tests.test_memory_switch` (expect pass).

## Task 4: Interactive TTY wizard

Blocked by: Task 3
Files: modify `agents_kit/services/memory.py`, `agents_kit/cli/dispatch.py`; test `tests/test_memory_switch.py`

1. Write failing tests using injected streams and `is_tty` flag: fixed-list rendering with current marker, number and backend-id selection, invalid input reprompt, `q` cancel zero writes, EOF cancel, confirmation decline zero writes, confirmation accept applies and syncs.
2. Write failing CLI test for non-TTY no-argument invocation: exit 2, localized usage, zero writes; and `--json` without backend: exit 2 JSON error envelope.
3. Run: `python3 -m unittest tests.test_memory_switch` (expect failure).
4. Implement the TTY-only menu, confirmation and cancel flow that funnels into the same core function; keep all prompt text localized.
5. Run: `python3 -m unittest tests.test_memory_switch` (expect pass).

## Task 5: Acceptance integration tests

Blocked by: Task 4
Files: modify `tests/test_memory_switch.py`; add or adjust `tests/fixtures/json_contracts/` if the project contract suite requires a golden fixture for the new JSON command

1. Add end-to-end temp-repo tests: switch from `sqlite-fts5` to `basic-memory` regenerates `.mcp.json` and OpenCode with `local-memory-basic-memory`, removes the old server and leaves cold memory byte-identical; switch to `markdown` removes the derived MCP server; switch to `none` clears memory routing/`agents-memory` marker; other kit markers owned by their own plans (for example any `agents-mcp` marker once its plan is implemented) are left to shared `sync` and are NOT asserted by this plan (marker-agnostic independent landing).
2. Add fail-closed tests: colliding `.agents/mcp.json` server, missing memory templates, symlinked/unreadable `.gitignore`, forbidden path, or forced `sync` failure leaves config and generated files unchanged.
3. Add `.gitignore` append/preserve test and dry-run diff test for object-form reset to shorthand.
4. Add `zh-CN` prompt/output test and verify `check --json` is clean after a successful switch.
5. Run: `python3 -m unittest tests.test_memory_switch tests.test_memory_integration tests.test_workspace` (expect pass).

## Task 6: Documentation and generated memory update

Blocked by: Task 5
Files: modify `docs/12-cli-reference.md`, `docs/zh-CN/12-cli-reference.md`, `docs/10-memory-architecture.md`, `docs/zh-CN/10-memory-architecture.md`, `README.md`, `README.zh-CN.md`, `MANUAL.md`, `MANUAL.zh-CN.md`, `CHANGELOG.md`, `.agents/memorys/status.md`

1. Document `memory switch` usage, interactive/non-TTY behavior, examples, exit codes, JSON fields and reset-to-shorthand note in both languages.
2. Add the CHANGELOG entry and update project memory status/decisions.
3. Regenerate or verify generated layers only through project commands; do not hand-edit generated files.
4. Run: `python3 scripts/check-doc-links.py` (expect parity and style OK).

## Task 7: Full verification

Blocked by: Task 6
Files: no new files unless fixes are required

1. Run: `python3 scripts/run_tests.py --jobs 6` (expect all modules pass).
2. Run: `PYTHONPATH=. python3 -m agents_kit --repo . check --json` (expect `ok: true`).
3. Run: `PYTHONPATH=. python3 -m agents_kit --repo . memory switch --help` and `PYTHONPATH=. python3 -m agents_kit --lang zh-CN memory switch --help` (expect localized help).
4. Run: `PYTHONPATH=. python3 -m agents_kit --repo . memory switch sqlite-fts5 --dry-run --json` on a temporary copy or repo read-only dry-run (expect no writes and `mcp_server: local-memory-sqlite-fts5`).
5. Record actual validation output in the final summary; do not claim completion from earlier runs.

## MCP Runtime Findings and Follow-up

- **`local-serena` failure (D-11):** `packs/mcp/servers.json` defines `local-serena` as kind `pixi`, env `serena`, task `mcp-serena`, version `2.1.0`. The launcher runs `pixi run -e serena mcp-serena` with the repository as cwd. Pixi requires a project manifest (`[tool.pixi]` in `pyproject.toml` or a `pixi.toml` with that env/task); this repository originally had neither, so pixi exited before Serena starts. Fixed by adding `pixi.toml` with the `serena` environment, Python 3.12, pinned `serena-agent == 2.1.0`, and task `mcp-serena = "serena start-mcp-server --context=ide --project-from-cwd"`; `.pixi/` is git-ignored and `.serena/` local state is generated by Serena. A launcher JSON-RPC `initialize` smoke now returns `serverInfo.name = Serena`, `version = 2.1.0`. `mcp list` and `doctor` still only detect the pixi executable and can false-positive when a consumer project lacks the manifest; Task 8 covers adding manifest/env/task readiness checks, a clear launcher hint and the recipe documentation.
- **`remote-desktop` (D-12):** host/session-injected MCP server in Orca/OpenCode, not managed by AgentsKit; no repo config change and no change to `memory switch`.
- **`local-playwright` (D-13):** catalog default remains disabled, but this repository enabled it via `mcp enable local-playwright` + `sync`; node and Playwright Chromium are available and the launcher JSON-RPC `initialize` smoke returns the Playwright MCP server. New or other projects still enable it explicitly followed by a host session reload.

## Task 8: MCP runtime diagnostics follow-up (proposed, separate approval)

Blocked by: Owner ruling on D-11 remediation and ADR/scope update if catalog readiness behavior changes
Files: modify `agents_kit/mcp/resolve.py`, `agents_kit/services/mcp.py`, `agents_kit/services/doctor.py`, generated launcher template/tests, `docs/14-recipes-and-troubleshooting.md` and zh-CN mirror, `docs/13-configuration-reference.md` and zh-CN mirror

1. Add failing tests for pixi readiness: manifest missing, `pyproject.toml` without `[tool.pixi]`, manifest present but env or task missing, and complete manifest; expect `mcp list`/`doctor` to report `available: false` with a clear reason without downloading.
2. Implement read-only pixi manifest/env/task probing and a launcher error hint that references the project manifest requirement without auto-running `pixi init`.
3. Document the Serena pixi manifest/task recipe, the `remote-desktop` host-injected explanation and `local-playwright` enabling steps in English and zh-CN troubleshooting/configuration docs.
4. Verify both launcher handshakes (`local-serena`, `local-playwright`) plus `sync`/`check --json` after any probe or documentation change.

## Acceptance Criteria

- `agents-kit memory switch` on a TTY presents the fixed five-backend menu, marks the current backend and writes only after explicit confirmation.
- `agents-kit memory switch <backend>` works non-interactively with no prompt and `--dry-run`/`--json` are script-safe.
- Non-TTY invocation without `BACKEND` fails closed with exit 2 and zero writes; invalid inputs, collisions, missing templates, guard failures and sync failures leave config and generated files unchanged.
- Successful switches update `targets.json`, `.gitignore` when required, derived MCP entries (including cleanup of previous default names such as `local-memory-sqlite-fts5` or legacy `memory`) and AGENTS root markers owned by this plan (`agents-memory` / memory router); other kit markers are owned/tested by their own plans (no forward reference to sibling `agents-mcp` contract); cold `.agents/memorys/*.md` stays byte-identical.
- Root/`memory`/`memory switch` `-h` help, English/zh-CN docs mirrors, PROTOCOL, the next-free ADR and project memory are updated and `check-doc-links.py` passes.
- Automated tests cover interactive and non-interactive paths, fail-closed cases, JSON contract, localization and full-suite regression.
