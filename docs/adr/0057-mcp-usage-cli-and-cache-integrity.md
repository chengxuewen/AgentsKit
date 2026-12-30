# ADR-0057: `mcp usage` CLI, Watch Mode, and Report Cache Integrity

- Status: Accepted (2026-12-30, plan-adjudicated one by one; implementation in progress)
- Related: [ADR-0046](0046-mcp-guidance-and-usage-audit.md), [ADR-0005](0005-localization-default-english.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

ADR-0046 defines the standalone read-only usage report but intentionally leaves
invocation to the user/scripts and forbids core imports of SQLite or the report.
Users need a `mcp usage` view for actual tool-call activity without adding a
daemon, metrics store, or host-database access to `check`/`sync`/`init`. The
cached report lives in a writable git-ignored path, so executing it blindly would
make cache tampering a code-execution path.

## Decision

1. **CLI surface and ownership.** Add `agents-kit mcp usage` under the existing
   `mcp` action set (no new top-level command tree). It exposes one-shot status
   (default window `7d`) and opt-in POSIX-only `--watch` snapshot polling
   (default interval 30s, integer 5..86400, main-screen ANSI redraw, `STALE`
   last-frame retention for transient failures, fail-closed fatal errors,
   Ctrl-C exit 130 + child reaping + cursor restore). `--json` is one-shot only;
   watch rejects non-TTY/`TERM` unset-empty-`dumb`/`CI`/Windows and never
   auto-degrades. `-h/--help` is handled by a raw-argv pre-scan before validation.
2. **Read-only report boundary.** The CLI always invokes the materialized report
   as a subprocess with internal `--json`; it never imports sqlite3/report code
   or reads host session data itself. `check`/`sync`/`init`/workspace gates never
   execute the report. Schema 1 JSON and the report's fixed privacy/error
   envelope remain authoritative; `--db`, P-mode (`--source` -> `--source-dir`,
   `--target-root`, `--targets`), `--server`, `--all-projects`, `--since`,
   `--now`, and strict `--lang en|zh-CN` map to report flags. Human output is
   rendered by the CLI from schema-1 JSON; EN/zh-CN catalogs cover table,
   header/STALE labels, and errors.
3. **Cache and stamp trust.** Before every invocation (including each watch
   tick), only `<target_root>/.cache/agents-kit/tools/mcp-usage-report.py` is
   accepted; symlink ancestors, non-regular files, canonical escapes, stamp
   symlink escapes, and hash mismatches fail closed with fixed exit-2 codes and
   a sync hint. The cache is opened `O_NOFOLLOW`, hashed on the same fd, compared
   with immutable bundled template bytes (ignoring `AGENTS_KIT_ASSETS`), and
   copied into a private per-invocation 0700 directory; the verified copy is
   executed.
4. **Subprocess hardening and timeout.** Execution uses `[sys.executable, -I,
   verified_copy, --repo <absolute>, ...]`, `shell=False`, `cwd=target_root`,
   exact env allowlist (discovery/language/five report bounds keys and private
   temp vars only; no `PYTHON*`, `PATH`, `AGENTS_KIT_ASSETS`, proxies or generic
   secrets), stdout cap 16 MiB, stderr/stdin `DEVNULL`, argv validation, and
   single-flight watch. Effective timeout comes from the same validated
   `AGENTS_KIT_MCP_REPORT_TIMEOUT_SECONDS` (default 60s); CLI hard deadline adds
   15s grace and normalizes kills to transient `TIMEOUT`; private temp dirs are
   removed after exit/timeout/signals. POSIX process groups and explicit Windows
   `System32\taskkill.exe /T /F` cleanup are used; Windows one-shot remains
   supported while Windows watch fails with `USAGE_WATCH_UNSUPPORTED_PLATFORM`.
5. **Error and code-sync contract.** Report errors keep schema-1 envelopes under
   `--json` (including argparse/validation failures; generic dispatch legacy
   envelopes are bypassed); human errors are localized by code. Error sets and
   warning sets are source-synced from the report script (fatal ∪ transient
   exact AST extraction; warning set exact extraction including
   `AMBIGUOUS_TOOL_NAME`); unknown errors are fatal, unknown warnings pass
   through safely. Forwarder-layer failures (e.g. missing AgentsKit dev helper)
   are pre-dispatch fixed stderr/exit 1 even under `--json`.

## Consequences

- `agents-kit mcp usage` is read-only, works without a daemon or host DB in
  deterministic fixture tests (`--db`), and gives EN/zh-CN help/errors.
- Cache/stamp tampering, argument injection, environment leakage, output floods,
  and orphaned host-DB snapshots are bounded by explicit tests; report script and
  template remain byte-identical and unchanged.
- Watch is POSIX-only in this slice; Windows watch support and terminal
  resize/width details remain deferred. Additional report flags beyond `--db`
  and P-mode remain deferred.
