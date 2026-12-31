# AgentsKit Protocol

English | [简体中文](PROTOCOL.zh-CN.md)

This file defines the stable contract between AgentsKit, consumer repositories, host adapters, and developers/CI. Implementations may evolve, but breaking changes to these contracts require a **MAJOR** version bump and a CHANGELOG entry.

- Protocol schema: `schema 3` (target declarations)
- Tool versioning: SemVer `MAJOR.MINOR.PATCH`
- Minimum runtime: Python 3.8+, standard library only (offline-capable)

---

## 1. Glossary

| Term | Definition |
|---|---|
| Kit | The AgentsKit tool itself (`agents-kit` package/CLI/release artifact) |
| Consumer Project | A business repository using AgentsKit (e.g. ModuKit, ms_rtc, PolyOrch) |
| Canonical Source | The project's `.agents/` single-source tree (rules/skills/agents/memorys/mcp.json/targets.json) |
| Generated Layer | Deterministically rendered host configs and root docs (AGENTS.md, SKILL.md, CONSTRAINTS.md, .mcp.json, .opencode/*, etc.) |
| Host / Adapter | A render target (`opencode`, `project`, `codebuddy`, `qoder`; others disabled/future) |
| Gate | A read-only validator returning non-zero on drift/violations |
| Lockfile | `.agents/kit.lock`: template version, artifact hash and kit-managed file hashes for upgrades/reproducibility |
| Workflow Entry Skill | Optional `tier: workflow` skill that thinly orchestrates named specialist skills through phases (ADR-0037) |
| Specialist Skill | Atomic skill holding detailed procedures; default tier; directly callable |
| Dev Override | Explicit development override of an installed version (`AGENTS_KIT_DEV` / `AGENTS_KIT_BIN` / `--kit-bin`) |

---

## 2. Project Directory Protocol

```text
<project>/
  .agents/
    targets.json          # host declarations + language packs + kit version requirement (schema 3)
    kit.lock              # install/upgrade record (written by kit, never hand-edited)
    rules/                # project/local rule dirs (e.g. agentskit/) + installed pack rules (common/, <lang>/), Markdown
    skills/<name>/SKILL.md
    agents/<role>.md      # role cards (frontmatter: name/description/mode/read_only/tools/skills/model)
    teams/<team>.md       # optional expert team orchestration (name/description/mode/lead/members/skills/model)
    memorys/              # status/conventions/decisions/pitfalls/backlog templates
    mcp.json              # canonical MCP server set (local override template)
    mcp.local.json.example
  tools/agents-kit        # optional thin shim resolving and running the locked version (§7)
  AGENTS.md               # hand-written narrative + generated regions (markers)
  SKILL.md / CONSTRAINTS.md
  .mcp.json / .opencode/opencode.json / .opencode/agents/ ...
```

Project-specific rules may live in local rule directories under `.agents/rules/` that are not listed in `packs/index.json` (for example `.agents/rules/agentskit/`). In consumer projects installed pack directories such as `.agents/rules/common/` should remain pristine upstream copies and refresh via `packs install --declared` (ADR-0028). In the AgentsKit authoring repository `.agents/` is the single source for built-in rules/skills/agents/teams content; `packs/` is a thin catalog/profiles/templates/metadata layer, checkout resource resolution maps logical `packs/{rules,skills,agents,teams}/...` paths to `.agents/...`, and release builds assemble the complete logical embedded `packs/` tree from `.agents/` plus metadata/templates (ADR-0029). Optional `.agents/teams/<team>.md` declarations compose role cards into orchestrated workflows. Team frontmatter uses `name`, `description`, `mode: primary`, `lead`, `members` (role names) and `skills` (existing skill names), plus optional orchestration metadata `when_not_to_use`, `max_rounds`, `stop_conditions`, `handoff` and `deliverables`. Teams are declarative orchestration metadata: hosts may render them once adapters support it, and the kit never launches them as services or agents. Skills may optionally declare `tier: workflow` plus `requires: [specialist skill names]` (ADR-0037): workflow entry skills are thin, user-visible orchestration entries (phase flow + loading contract), specialist skills default to `tier: specialist` and never declare `requires`, and workflow entries require specialist skills only (max two layers). `packs/index.json` mirrors workflow `tier`/`requires` as pack ids (`skills/<name>`); `packs install` expands workflow dependencies transitively and profiles must be reference-closed across them. The generated `agents-skills` marker lists workflow entry skills first, then specialist skills. See [docs/11-workflow-layering.md](docs/11-workflow-layering.md).

### 2.1 `targets.json` (schema 3)

Canonical path: **`.agents/targets.json`**. During migration, legacy locations are readable with a migration warning:

- `.agents/agents/targets.json`
- `scripts/agent-targets.json`
- `scripts/agents/agent-targets.json`
- `.agents/targets.json` (canonical, preferred)

Example:

```json
{
  "schema": 3,
  "kit_version": "0.1.0",
  "source": ".agents",
  "locale": "en",
  "memory": "basic-memory",
  "packs": ["rules/common", "rules/rust", "skills/core"],
  "hosts": [
    {
      "label": "opencode",
      "kind": "opencode",
      "enabled": true,
      "file": ".opencode/opencode.json",
      "surfaces": ["instructions", "mcp", "agents"],
      "agents_source": ".agents/agents",
      "agents_target": ".opencode/agents",
      "skills": [".agents/skills"],
      "notes": "OpenCode reads .agents/skills and instructions[] natively; mcp and agents are rendered by kit."
    },
    {
      "label": "project",
      "kind": "mcp",
      "enabled": true,
      "file": ".mcp.json",
      "surfaces": ["mcp"],
      "mcp_launcher": "scripts/agents/mcp-launch.sh"
    },
    {
      "label": "codebuddy",
      "kind": "codebuddy",
      "enabled": false,
      "agents_source": ".agents/agents",
      "agents_target": ".codebuddy/agents",
      "skills_source": ".agents/skills",
      "skills_target": ".codebuddy/skills",
      "constraints_target": ".codebuddy/rules"
    },
    {
      "label": "qoder",
      "kind": "qoder",
      "enabled": false,
      "notes": "Optional; enable only when the project actually uses it."
    },
    {
      "label": "claude",
      "kind": "claude",
      "enabled": false,
      "reason": "Not actually used; delegate to rulesync/ruler or a dedicated adapter in the future."
    }
  ],
  "forbidden_paths": ["CODEBUDDY.md", ".codebuddy/mcp.json", ".cursor/skills", ".claude/skills"]
}
```

Rules:

- `schema` must be an integer; kit rejects unsupported higher versions with exit code 2.
- `hosts[]` is the authoritative host declaration; unknown `kind` produces a finding in `check` and is skipped with a warning in `sync` (never silently written).
- Host entries may declare adaptation paths (`agents_source`/`agents_target`, `skills_source`/`skills_target`, `rules_source`/`rules_target` or legacy `constraints_target`, and `skills` for native OpenCode paths; explicit OpenCode copy/symlink skills target `.opencode/skills`) plus `delivery: {"skills": "native|copy|symlink", "agents": "...", "rules": "..."}` and OpenCode host policy `mcp_format: "auto|v1|v2"` (default `auto`). Source paths must be relative to the source root (`.agents/...` or repo-relative paths); absolute paths, drive prefixes and `..`/escape paths fail closed with exit 2, and target paths must stay under the target root with no drive-relative/colon prefixes. Defaults are per host kind: OpenCode skills=native and other agent/rules outputs=copy; CodeBuddy/Qoder default copy. `rules` symlink is rejected for CodeBuddy frontmatter conversion and `agents` symlink is rejected because permission downgrade requires rendered files. Config types are strict (`enabled` boolean; `surfaces`/`packs`/`forbidden_paths` string lists; `delivery` accepts only known surfaces/modes); invalid types fail with exit 2.
- Adapters must never write into `forbidden_paths`.
- Rendering must not modify non-managed fields in `targets.json`; `upgrade` updates `kit_version` only during explicit upgrade.
- `locale` is optional (`en` default; `zh-CN` supported). CLI locale resolution is documented in §9.
- `memory` is optional: backend string (`basic-memory`, `reme`, `sqlite-fts5`, `markdown`, `none`) or object `{"backend", "digest": "tiny|off|full", "workspace": "relative/path", "mcp_server": "local-memory-<backend>", "command": ["exe", "arg"]}` (strict types; `workspace` must stay under `.cache/agents-kit/memory/<subdir>/`; default `.cache/agents-kit/memory/<backend>`; MCP backends default `mcp_server` to `local-memory-basic-memory`, `local-memory-reme` or `local-memory-sqlite-fts5`; explicit overrides must not collide with `.agents/mcp.json` or catalog names; optional `command` is a non-empty list of non-empty single-line strings overriding the generated MCP argv and leaving backend env intact). Omitted preserves legacy full memory digest; active backends default `digest: "tiny"`; explicit `none` defaults to `"off"`. See §2.7 and ADR-0027.

### 2.2 Generated Markers

Managed regions in root docs use stable ASCII markers (matching existing repositories):

```markdown
<!-- BEGIN:agents-skills -->
...
<!-- END:agents-skills -->
<!-- BEGIN:agents-memory -->
...
<!-- END:agents-memory -->
<!-- BEGIN:agents-mcp -->
...
<!-- END:agents-mcp -->
```

Rules:

- Content outside markers is hand-written narrative; kit never rewrites it. `sync` / `workspace sync` deterministically render the `agents-skills` (skill index from `.agents/skills/*/SKILL.md`, workflow entry skills first then specialists), `agents-memory` (tiny backend router, cold-only links, empty `off`, or legacy excerpts from `.agents/memorys/*.md` depending on `targets.json.memory`/`digest`) and `agents-mcp` (deterministic eligible enabled MCP router; empty when zero enabled/missing config) regions of existing `AGENTS.md`/`AGENTS.zh-CN.md`; `drift` reports `DRIFT_MARKER_CONTENT` when marker content differs from sources.
- Fully generated files (`.mcp.json`, `SKILL.md`, `CONSTRAINTS.md`, `.opencode/agents/*`, `.codebuddy/*`, `.qoder/*`) carry only a stable header:
  `Generated by agents-kit; do not hand-edit.` Copied skill directories also carry a marker file `.agents-kit-generated` used for stale detection. Binary assets and executable bits are preserved on copy.
- **Generated files must not embed the kit version**, avoiding noisy diffs on patch upgrades; versions live only in `kit.lock` and `status`.
- Rendering must be idempotent: two consecutive `sync` runs produce byte-identical output.
- **MCP guidance and usage audit (ADR-0046).** `agents-mcp` renders deterministic repo/config-state eligible enabled MCP servers (host-exposed name examples + capability/fallback wording; no secrets/command/env/url/provider metadata; unsafe custom names omitted with sanitized warnings). Active (memory or eligible MCP) creates minimal `AGENTS.md` with three pairs; markerless existing docs with active MCP only gain `agents-mcp`; zero enabled/missing MCP config renders exactly empty inner content on kit-managed docs; `sync` and `init --with-root-docs` share one minimal renderer (empty `agents-memory` for none/absent/unconfigured); malformed/duplicate/unpaired markers fail closed with zero writes. Usage audit is an advisory standalone stdlib report (`.cache/agents-kit/tools/mcp-usage-report.py`, template byte-parity) that never runs in `check`/CI and is never imported by core; `check`/`sync`/`init`/workspace gates never read host session databases (standalone SQLite boundary exception). See [ADR-0046](docs/adr/0046-mcp-guidance-and-usage-audit.md) and the plan contract.
- **MCP usage CLI and report cache integrity (ADR-0057).** `agents-kit mcp usage` (under existing `mcp`) is a read-only CLI over the materialized standalone report (one-shot default; POSIX-only `--watch` snapshot polling with ANSI redraw, localized EN/zh-CN output, transient `STALE` retention, fatal fail-closed). It never imports sqlite3/report code or runs in core gates. Before every invocation it verifies cache/stamp path confinement (`<target_root>/.cache/agents-kit/...`, no symlink components, canonical containment), opens the cache `O_NOFOLLOW`, hashes the same fd against immutable bundled template bytes ignoring `AGENTS_KIT_ASSETS`, copies verified bytes to a private 0700 temp dir and executes only that copy with `-I`, `shell=False`, exact env allowlist, stdout 16 MiB cap, stderr/stdin `DEVNULL`, resolved `--repo`, mapped P-mode/`--db`/`--lang` flags, timeout = validated `AGENTS_KIT_MCP_REPORT_TIMEOUT_SECONDS` (default 60s) + 15s grace (kills normalized to transient `TIMEOUT`), process-group cleanup, and private temp cleanup on all exits/signals. `--json` one-shot returns schema-1 success/error envelopes (including argparse/validation failures; generic dispatch legacy envelopes bypassed); human errors are localized by code. Report error/warning code sets are source-synced (`ReportError` AST extraction; warning set includes `AMBIGUOUS_TOOL_NAME`); unknown errors fatal, unknown warnings pass through. `-h/--help` raw-argv pre-scan has first priority. Windows watch fails with `USAGE_WATCH_UNSUPPORTED_PLATFORM`; Windows one-shot remains supported. See [ADR-0057](docs/adr/0057-mcp-usage-cli-and-cache-integrity.md).

### 2.3 `kit.lock`

```json
{
  "schema": 1,
  "kit_version": "0.1.0",
  "artifact": "agents-kit-0.1.0.pyz",
  "sha256": "<64 hex>",
  "files": {
    ".agents/rules/common/security.md": "<sha256>"
  },
  "packs": {
    "selected": ["skills/repo-audit"],
    "files": {
      ".agents/skills/repo-audit/SKILL.md": {
        "sha256": "<64 hex>",
        "pack": "skills/repo-audit"
      }
    }
  }
}
```

Rules:

- Only a released `packs install` or `upgrade` may write `kit.lock`; `init`, `adopt` and `sync` never create or modify it.
- Dev mode never modifies `kit.lock` (including `packs install`; pack files and `targets.json` may still be installed, with a warning).
- `files` records kit-managed generated/template hashes checked by the `drift` gate and used for 3-way upgrades: if current hash == old lock hash, replace safely; if different, keep the project's modification and report a conflict. `upgrade` maps existing `lock.files` entries against deterministic template targets from the running kit (`.agents/mcp.local.json.example`, `.githooks/pre-commit`, `scripts/agents/mcp-launch.py`/`.sh`/`.cmd`): local == target is `unchanged`; local == baseline and target differs is `update`; local modified with unchanged upstream stays `unchanged` and keeps the local edit; unknown paths, missing/symlink/directory/escape/unreadable files, local+upstream divergence and pack-ledger path collisions fail closed as `conflict`; known mapping actions set `source: "template"`. Apply refreshes `lock.files` baselines for mapped updated/unchanged entries. Non-dev `packs install` records/refreshes `lock.files` baselines for existing known template outputs only when they are regular in-repo non-forbidden files matching the running kit target (existing/unknown entries are preserved; customized or absent template files stay unmanaged); `init` still does not write `kit.lock`.
- `packs` records preset source installation bookkeeping: `selected` is the ordered, deduplicated list of installed pack/profile entries; `files` maps each installed `.agents/...` path to its source pack id and original pack-content SHA-256. Entries may include `"overridden": true` for explicit local overrides recorded by `packs install --adopt`; overridden files are preserved by later installs and skipped by pack-hash drift checks until `--force` resets them. It is used by `packs install` to decide safe updates vs conflicts; project-maintained files such as `memorys/*` are not forced to remain byte-identical by the `drift` gate. All lock path keys must be safe repository-relative POSIX paths (no absolute/drive/`..` components); `packs.files` destinations must stay under `.agents/`. In consumer projects installed `.agents/` copies are the project instance and `packs/` is logical upstream source (ADR-0028); in the AgentsKit authoring repository content is single-sourced under `.agents/` (ADR-0029). When current pack content differs from the recorded baseline for an unmodified managed file or a recorded override, `check` warns `PACK_SOURCE_UPDATED` and suggests `packs install --declared` (warnings do not fail `check`). `status --json` adds read-only `lock.packs_health` (`total`, `clean` count, and sorted path lists `stale`, `modified`, `missing`, `overridden`, `override_source_updated`, `source_unavailable`; `overridden` lists all recorded overrides, `override_source_updated` is its upstream-changed subset, and `source_unavailable` lists non-overridden files whose pack source cannot be resolved; `clean + len(stale)+len(modified)+len(missing)+len(overridden)+len(source_unavailable) == total`). Overrides are a last resort: prefer project-owned rule dirs/files over whole-file overrides of pack files. When a pack ledger exists, `check` warns `PACK_DECLARATION_MISSING` if `targets.json.packs` declares ids absent from `packs.selected`.
- `sha256` verifies cached/vendored artifacts. `upgrade` uses the running kit artifact's embedded assets and requires `--to` to match that running base version; dry-run is allowed in dev (`dev_mode: true`), while apply requires a released non-dev artifact and dev mode never writes `kit.lock`.

### 2.4 MCP Catalog, Selection and Launcher (schema 2)

Kit catalog: **`packs/mcp/servers.json`** schema 2 (four built-ins, pinned versions, no secrets):

| Name | Kind / pin | Requires | `default_enabled` |
|---|---|---|---|
| `local-codegraph` | npm `@colbymchenry/codegraph` `1.6.7`, args `serve --mcp` | node | `true` |
| `local-playwright` | npm `@playwright/mcp` `0.0.82` | node, chromium | `false` |
| `local-serena` | pixi env `serena`, task `mcp-serena` `2.1.0` | pixi | `true` |
| `local-mcap` | kind `project`, provider `MediaServo` (`scripts/agents/mcp-mcap.py` or `3rdparty/MediaServo/scripts/agents/mcp-mcap.py`) | python3 + provider | `false` |

Project selection: **`.agents/mcp.json`** schema 2:

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "allow_fetch": false,
  "servers": {
    "local-codegraph": {"enabled": true},
    "local-playwright": {"enabled": false},
    "local-serena": {"enabled": true, "args": ["run"]},
    "local-mcap": {"enabled": false, "provider_path": "scripts/agents/mcp-mcap.py"},
    "custom-stdio": {"enabled": true, "type": "stdio", "command": "my-mcp", "args": ["--serve"]},
    "custom-remote": {"enabled": true, "type": "remote", "url": "https://example.test/mcp"}
  }
}
```

Rules:

- Built-ins may be omitted (catalog `default_enabled` applies) or explicit; custom `stdio`/`remote` entries require `command`/`url` and `enabled`. Optional boolean `allow_fetch` is accepted at top level and per server (default `false`/offline); non-boolean values fail validation (exit 2).
- Override merge priority for fields such as `command`/`args`/`version`/`env`: catalog defaults < project `.agents/mcp.json` < parent P-mode override (`--source`/`--target-root`/`--targets`, when applicable). `env` maps merge per key; other fields are replaced. Fetch policy precedence: `AGENTS_KIT_MCP_OFFLINE` force-off > runtime local server > runtime local global > project server > project global > default `true` (ADR-0031).
- Legacy schema 1 (`mcpServers` full command form) is readable, reported by `status` and `adopt --check`, and migrated by `adopt --write`; schema 2 is canonical. `adopt --from-opencode` / `adopt --from-mcp` import unmanaged existing generated MCP entries into schema 2 `.agents/mcp.json` (plan by default, `--write` applies); catalog built-ins, already-managed entries and `.agents/mcp.local.json` are never imported.
- `.agents/mcp.local.json` is read at launcher runtime for local overrides/secrets (including optional global/per-server `allow_fetch`) and may be read **read-only** by `check` solely to detect leaked values in generated files (values are never echoed); `sync`/renderers/`mcp list`/`status`/`doctor` never read it, and it must never be rendered into tracked/generated files.
- Disabled entries never appear in `.mcp.json` or `.opencode/opencode.json`. OpenCode supports V1 (`mcp.<name>` with `enabled`/`type: local|stdio`) and V2 (`mcp.servers.<name>`, `disabled` instead of `enabled`); host policy `mcp_format: auto|v1|v2` (default `auto`) preserves existing V1 structure and defaults new/no-config projects to V2. Non-`mcp` keys are preserved. JSONC comments/trailing commas are readable; rewriting a `.jsonc` target containing comments/trailing commas fails closed unless it is pure JSON.
- Before writing, `sync` / `workspace sync` compare existing `.mcp.json` `mcpServers` and OpenCode `mcp`/`mcp.servers` names with the effective selection; unmanaged names fail closed with exit 2 and import/force guidance. Only explicit `--force` may overwrite unmanaged entries.
- When `targets.json` enables an MCP memory backend (`basic-memory`, `reme`, `sqlite-fts5`), `sync`/`check` derive an additional memory server entry (name from `memory.mcp_server`, default `local-memory-<backend>` for MCP backends) into the generated MCP outputs without editing `.agents/mcp.json`. A conflicting server with the same name in `.agents/mcp.json` fails closed (exit 2).
- Enabled built-ins dispatch through the thin generated launcher. `init` writes a cross-platform Python core (`scripts/agents/mcp-launch.py`) plus POSIX (`scripts/agents/mcp-launch.sh`) and Windows (`scripts/agents/mcp-launch.cmd`) wrappers; POSIX renders `.sh <server-name>`, Windows renders `cmd /c ...\mcp-launch.cmd <server-name>` (explicit command overrides may render directly). The launcher resolves catalog/project/local config, never acts as a gateway, and reports a clear error when `local-mcap` has no provider and no explicit command. Launchers are offline by default: npm uses project-local setup installs or preflights the local cache offline (`npm exec --offline ...`) then `npx --offline --yes`, pixi uses `pixi run --as-is`, and missing cache/environment exits 2 with a hint and no network request; network fetch/install requires explicit `allow_fetch: true` (`npx --yes`, `pixi run ...`), and `AGENTS_KIT_MCP_OFFLINE=1` forces offline. Launchers prepend repo pixi-env bins (node/npm/npx/pixi discovery), set `POLYORCH_AGENT_ROOT`/`AGENTS_KIT_AGENT_ROOT`, and accept `--probe-mode --probe-root <dir>` only for the memory server with a validated private temp root. `check`/`status`/`doctor` remain offline/read-only; `init`/`sync` never call the network or execute project scripts and write only guarded local config/generated outputs. `mcp list`/`status` entries expose `allow_fetch` and doctor reports `mcp_fetch` mode informationally. The kit never vendors MediaServo provider code.
- Supported platforms are Linux, macOS and Windows on Python 3.8+; all CLI contracts/JSON/exit codes are platform-independent. The project shim template ships in POSIX (`templates/agents-kit.shim.tmpl`) and Windows (`templates/agents-kit.shim.cmd.tmpl`) variants.
- `check` runs the `mcp` gate (config validity, selected built-ins/launcher existence, generated `.mcp.json`/opencode consistency, disabled residue, `local-mcap` provider availability and absence of local secrets in generated files) plus lightweight `skills`/`rules`/`memory`/`drift` gates; `--nested` additionally runs a read-only nested-project report. `check --staged` validates a temporary export of the Git index snapshot without touching the working tree (read-only; exit 2 outside Git or on an unreadable index; P-mode overrides must be repo-relative and stay inside the snapshot; JSON adds `"staged": true`). `check --worktrees` validates every registered Git worktree (exit 2 outside Git or unreadable worktree list; cannot combine with `--staged`; JSON returns `worktrees[]` per-worktree results plus flattened `findings` carrying `worktree`). `sync --worktrees` runs sync for each registered Git worktree sequentially and prints a `worktree:` header per result. `sync --force` overwrites unmanaged existing MCP entries; default fails closed and suggests `adopt --from-opencode`/`--from-mcp --write`. `init --with-hooks` writes executable `.githooks/pre-commit` running `agents-kit --repo "$ROOT" check --staged` (with `AGENTS_KIT_DEV` fallback), refuses to overwrite an existing hook before any writes and prints the `core.hooksPath` hint. `-v/--verbose` writes tool/repo/command diagnostics to stderr without corrupting JSON stdout. `mcp enable/disable` edits only `<repo>/.agents/mcp.json`.

### 2.5 Repository Self-Governance and Commit Contract

AgentsKit itself dogfoods the `.agents/` layout described in §2: `targets.json` schema 3 (`opencode` + `project` enabled, others disabled), `mcp.json` schema 2 (codegraph/serena/playwright enabled; mcap disabled), project-specific rules under `rules/agentskit/*`, all capability pack content authored once under `.agents/` (17 rule packs, 58 skills = 8 workflow entries + 50 specialists, 27 roles, 10 teams; local `agents/maintainer.md`; `memorys/*.md` project state), generated MCP layer plus all rendered OpenCode role cards from `sync`; its pack ledger records 112 declared packs / 200 files with zero overrides and the self-host test enforces clean `packs_health` plus full capability availability without duplicate content under `packs/` (ADR-0029). `AGENTS.md`/`AGENTS.zh-CN.md` contain stable marker regions `<!-- BEGIN:agents-skills -->` / `<!-- BEGIN:agents-memory -->` / `<!-- BEGIN:agents-mcp -->` whose contents are deterministically generated/drift-checked by `sync`/`check` (ADR-0021).

Decisions are recorded in the authoritative [ADR index](docs/adr/README.md) (ADR-0001 onward, including the 2026-12-21 one-by-one adjudication starting at ADR-0007), with remaining work tracked in [`.agents/memorys/backlog.md`](.agents/memorys/backlog.md); this protocol describes current implemented behavior and marks pending items explicitly.

Commit messages are governed by `docs/commit-conventions.md` (zh-CN mirror `docs/zh-CN/commit-conventions.md`), which summarizes Conventional Commits 1.0.0, Angular commit guidelines, commitlint, gitlint, Kubernetes guidelines and Pro Git: format `<type>(<scope>): <subject>` (optional scope; types `feat/fix/docs/refactor/test/chore/build/ci/perf/revert/style`), English lowercase imperative subject <= 72 chars with no trailing period, a body explaining what/why and actual validation (required by default, configurable via `.commitlint.json`), recognized footers (`BREAKING CHANGE:`/`BREAKING-CHANGE:`, `Refs:`, `Closes:`, `Fixes:`, optional trailers), atomic commits, and no mandatory AI/tool trailers. `scripts/commit-lint.py` (stdlib Python 3.8+, `--message-file`, `--stdin`, `--json`, exit 0/1/2) enforces it; `.githooks/commit-msg` invokes the linter, `.githooks/pre-commit` runs `agents-kit check --staged`, doc-link checks and the full stdlib test suite, and `scripts/install-hooks.sh` sets `core.hooksPath=.githooks`. Hooks are never bypassed with `--no-verify`; unpublished commit messages may be rewritten only if their trees remain unchanged, and published history is never rewritten.

---

### 2.6 Multi-Workspace Manifest (`workspace.json`)

An explicit workspace root configures `<root>/.agents/workspace.json` (schema 1):

```json
{
  "schema": 1,
  "members": [
    {"id": "ms_rtc", "path": ".", "parent": null, "inherit": []},
    {"id": "mediaservo", "path": "3rdparty/MediaServo", "parent": "ms_rtc",
     "inherit": ["mcp", "rules", "skills", "agents", "teams"]},
    {"id": "deck", "path": "3rdparty/MediaServo/deck", "parent": "mediaservo",
     "inherit": ["rules", "skills", "agents", "teams"]}
  ]
}
```

Rules:

- `members[]` includes exactly one root entry (`path: "."`, `parent: null`, `inherit: []`) and every child/grandchild; ids and workspace-relative paths are unique; paths must stay inside the root; parent links must reach the root with no cycles and depth <= 16.
- Bootstrap commands (ADR-0040): `workspace init [--id ROOT_ID] [--dry-run] [--json]` requires an existing real root `.agents/` directory and writes a root-only schema 1 manifest, refusing to overwrite an existing manifest; root id defaults to validated repo basename or `root`. `workspace adopt [--check|--write] [--id ROOT_ID] [--inherit SURFACES|all|none] [--json]` is read-only by default (`--check`), discovers non-hidden/non-build nested directories containing a real `.agents/` directory (skips symlink directories and records symlinked `.agents/` in `skipped`), assigns nearest discovered ancestor as parent, derives unique deterministic ids from leaf names (`-2`, `-3` on collision), rejects case-insensitive duplicate paths or depth > 16 before writing, and defaults child `inherit` to all surfaces (`--inherit none` writes `[]`; comma list filters canonical surfaces). `--write` writes only `.agents/workspace.json` for a missing manifest via the guarded transactional plan (root `forbidden_paths` honored); existing manifests are never overwritten — `workspace adopt` validates them and reports `manifest_present: true`, `migratable: false`, `valid`, findings (`written: []`; exit 1 on validation errors, 2 on malformed/config errors). JSON shapes: init `repo`/`manifest`/`root_id`/`members`/`dry_run`/`written`; adopt `repo`/`manifest`/`manifest_present`/`migratable`/`valid`/`root_id`/`members`/`findings`/`skipped`/`would_write`/`written`. Single-project `sync`/`check` never auto-detect workspace manifests.
- Workspace lock/upgrade (ADR-0042): `workspace lock [--write] [--json]` is read-only by default and snapshots member lock state to root `.agents/workspace.lock` schema 1 (`schema`, `kit_version`, `manifest_sha256`, ordered `members[]` with `id`/`path`/`lock_path`/`lock_present`/`lock_sha256`/`kit_version`; missing/non-regular member lock records `lock_present: false`, `lock_sha256: null`, `kit_version: ""`; malformed member lock fails with exit 2); `--write` writes only root `.agents/workspace.lock` via the guarded transactional plan honoring root `forbidden_paths`, returning `repo`, `lock_path`, `write`, `kit_version`, `manifest_sha256`, `members`, `would_write`, `written`. `workspace upgrade [--to VERSION] [--dry-run] [--write-rejects] [--json]` validates the workspace (manifest + aggregate/MCP), asserts `--to` against the running kit like single-project `upgrade`, and plans initialized members (both `targets.json` and `kit.lock`) with the same hash-based 3-way contract; source-only members (neither file) are `skipped`; members with only one of targets/lock are `blocked` and fail closed with exit 1 and zero writes. Aggregate JSON has `schema`, `dry_run`, `repo`, `manifest`, `workspace_lock_path`, `tool_version`, `target_version`, `dev_mode`, `ok`, `members[]` (planned member keeps single-project plan fields plus `id`/`path`/`status`), `skipped[]`, `blocked[]`, `actions[]`, `counts`, `conflicts[]`, `unavailable_packs[]`, `sync_after_apply`; aggregate action/conflict entries add `member`, `member_path`, `member_relative_path` and use workspace-relative `path`. Clean apply (non-dev only; dev exit 2) preflights member plus root forbidden paths and applies all member writes/deletes plus refreshed `.agents/workspace.lock` in one workspace-root `ApplyTransaction` with rollback on any caught failure, returning `mode: "apply"`, `dry_run: false`, `applied`, `written`, `deleted`, `workspace_lock_updated`, plus per-member `applied`/`written`/`deleted`/`lock_updated`/`targets_updated`; reapply is idempotent and never auto-`sync`. `--write-rejects` (cannot combine with `--dry-run`) writes workspace-prefixed `.rej` candidates only for planned conflicts without touching managed files/member locks/targets/workspace.lock and reports `rejects[]`/`rejects_skipped[]` with `member`/`member_path`/workspace-relative paths. `workspace check` validates `workspace.lock` when present: malformed/schema/type -> `WORKSPACE_LOCK_INVALID`; manifest digest/member list change -> `WORKSPACE_LOCK_STALE`; member lock state mismatch -> `WORKSPACE_LOCK_DRIFT` at the member lock path; non-root member lock/pack drift and pack declaration findings use workspace-prefixed paths. Default `workspace list/validate/check/sync` remain read-only for child members and never auto-write `workspace.lock`.
- Each member requires a `.agents/` directory; `.agents/targets.json` and `.agents/mcp.json` are optional (source-only nodes). `inherit` is an explicit subset of `mcp`, `rules`, `skills`, `agents`, `teams`; omitted means no inheritance. Inheritance propagates edge-by-edge through the parent's resolved view.
- Node-local precedence: catalog < ancestor chain < node `.agents/` < host override layer. `workspace list --json` reports each node's resolved surface origins; same-name overrides are reported as `WORKSPACE_SHADOWED` warnings.
- The workspace root owns host declarations and generated layers; child member subtrees (including `.agents/` and child host layers) are never written — workspace sync rejects any planned path inside a non-root member subtree. Root generation aggregates all member rules/skills/agents/teams sources with deeper/more-specific members overriding shallower ones; same-depth members with different content for the same relative path fail with `WORKSPACE_CONFLICT`. MCP merges non-root member `.agents/mcp.json` configs in depth order and applies root `.agents/mcp.json` last as the highest host override. `inherit` governs edge-local node resolved views/queries (including inherited skill names in member checks and MCP origin summaries) rather than excluding member own sources from root aggregation. Workspace source trees must not contain symlinks; duplicate paths are compared case-insensitively; non-ancestor parent paths produce `WORKSPACE_PARENT_NON_ANCESTOR` warning.
- Memory: each node's `.agents/memorys/` is writable only locally; ancestor memory is shown as read-only excerpts/references in `workspace list`/`workspace check --json`, never automatically copied or merged. Explicit promotion (ADR-0041) is only via `workspace promote-memory --from MEMBER --to MEMBER --files LIST [--mode merge|copy] [--force] [--write] [--diff] [--json]`: plan by default; `--write` applies via guarded transactional writes to only the target member's `.agents/memorys/<name>`; `merge` (default) creates missing target or appends exact source text once (idempotent); `copy` creates/keeps identical targets and replaces differing targets only with `--force`; conflicts (including copy overwrite without `--force` or non-regular/unreadable target) block all writes with exit 1; config/validation/arguments/source/guard errors exit 2; source/target must be distinct valid members; files are simple `.md` basenames matching `^[A-Za-z0-9][A-Za-z0-9_.-]*\.md$`, source must be non-empty UTF-8 real file; target member/root `forbidden_paths` are honored; JSON has `repo`, `from`, `to`, `mode`, `force`, `write`, `ok`, `applied`, `files[]`, `counts`, `conflicts[]`, `diff`, `would_write[]`, `written[]`.
- Validation/sync are fail-closed: missing/invalid manifest JSON/schema fails with exit 2; manifest/path/cycle/depth/conflict findings make `workspace validate`/`check` exit 1 and `workspace sync` exit 2 without writing. `workspace list` includes aggregate conflict findings so its `valid` matches `validate`. `workspace check` runs per-member `skills`/`rules`/`memory` gates (inherited skill references resolved edge-locally) and reuses root marker content/pairing, lock/pack ledger, MCP secret/legacy, adapter drift and adapter stale checks, plus non-root member lock/pack and pack-declaration checks with workspace-prefixed paths and optional `workspace.lock` validation; adapter warnings are propagated. `workspace sync` accepts `--prune` to remove stale kit-generated root host outputs; symlink delivery is rejected for aggregated workspace sources.
- Workspace finding codes: `WORKSPACE_MEMBER_INVALID`, `WORKSPACE_DUPLICATE_ID`, `WORKSPACE_DUPLICATE_PATH`, `WORKSPACE_ROOT_MISSING`, `WORKSPACE_ROOT_MULTIPLE`, `WORKSPACE_ROOT_PATH`, `WORKSPACE_ROOT_INHERIT`, `WORKSPACE_PARENT_MISSING`, `WORKSPACE_PARENT_NON_ANCESTOR` (warning), `WORKSPACE_CYCLE`, `WORKSPACE_DEPTH_EXCEEDED`, `WORKSPACE_PATH_ESCAPE`, `WORKSPACE_MEMBER_MISSING`, `WORKSPACE_AGENTS_MISSING`, `WORKSPACE_SYMLINK_SOURCE`, `WORKSPACE_FILE_UNREADABLE`, `WORKSPACE_CONFLICT`, `WORKSPACE_SHADOWED` (warning), `WORKSPACE_MCP_INVALID`, `WORKSPACE_TARGETS_INVALID`, `WORKSPACE_ROOT_TARGETS_MISSING`, `WORKSPACE_LOCK_INVALID`, `WORKSPACE_LOCK_STALE`, `WORKSPACE_LOCK_DRIFT`, plus existing gate/MCP/`ADAPTER_*` codes.

---

### 2.7 Memory Architecture Contract (Optional; ADR-0026 / ADR-0027)

- **Cold canonical layer**: `.agents/memorys/{status,conventions,decisions,pitfalls,backlog}.md` are the single source of truth. They stay Git-tracked/human-editable, are validated by the `memory` gate/`check`, and always win over any hot cache or external engine. Optional read-only knowledge sources (docs/ADRs) may be indexed but not rewritten by memory tooling.
- **Minimal backend selection (ADR-0027)**: `targets.json.memory` chooses `basic-memory` (default when `init --memory` has no value), `reme`, `sqlite-fts5`, `markdown`, or `none`; switching is editing `memory` and running existing `sync`. There is no `agents-kit memory` command tree. `check` validates and `status`/`doctor` report backend availability. Omitted `memory` preserves legacy full digest; active backends default to `digest: "tiny"`, explicit `none` to `"off"`.
- **Core zero memory engine**: `agents_kit` embeds no database, vector store, daemon, storage engine or third-party dependency and never imports or executes a memory engine/sidecar. It only derives configuration, tiny memory routers and generated cache assets. `check` stays read-only and independent of caches/external binaries.
- **Derived MCP entry and tiny router**: `sync` derives the memory MCP server entry (default name `local-memory-<backend>` for MCP backends; explicit `mcp_server` overrides; optional `memory.command` argv overrides the executable/args and preserves backend env) into generated `.mcp.json` / `.opencode/opencode.json` without editing `.agents/mcp.json`; a same-name custom server in `.agents/mcp.json` fails closed. The `agents-memory` marker renders a short router (active backends), cold-only file links (`markdown`), empty content (`off`), or the legacy full digest when `memory` is omitted/`digest: "full"`.
- **Backend behavior**: `basic-memory` uses an external AGPL-3.0 `basic-memory mcp` server with isolated `BASIC_MEMORY_CONFIG_DIR`/`BASIC_MEMORY_HOME` under `.cache/agents-kit/memory/basic-memory/` and `BASIC_MEMORY_READ_ONLY=true`; `sync` mirrors cold `.agents/memorys/*.md` into the cache notes directory so the engine never writes canonical memory. `reme` uses external Apache-2.0 `reme start service.backend=mcp service.transport=stdio workspace_dir=<workspace>` and requires user configuration/import per pinned release. `sqlite-fts5` materializes the standalone stdlib sidecar from `templates/memory-cache.py.tmpl` into `<workspace>/memory-cache.py`; its `serve` command exposes local stdio MCP tools `memory_search`, `memory_get`, `memory_status`, `memory_propose` with lazy FTS5 index rebuild. `markdown` is cold-only; `none` disables memory integration. External frameworks are never bundled, vendored, modified or auto-installed; install hints are printed only.
- **Reference sidecar CLI**: `scripts/agents/memory-cache.py` remains optional standalone repo tooling (Python 3.8+ stdlib `sqlite3`) with commands `index`, `rebuild`, `search`, `context`, `status`, `propose`, `serve`; default cache `<root>/.cache/agents-kit/memory/` (override `--cache-dir`/`AGENTS_KIT_MEMORY_CACHE`; cache/staging paths inside `.agents/` are rejected), content-hash stale detection, atomic temp-DB replacement, FTS5 probe with optional trigram and bounded CJK `LIKE` fallback, secret/symlink/binary/oversized exclusion, no daemon/network/LLM. `serve` lazily rebuilds missing/stale/corrupt caches on search; `context`/`memory_get` only read included Markdown sources and apply the same size/binary/secret filters. Search/context JSON carries `path#heading:line`, `sha256`, `score`, `excerpt`, `stale`; errors use `{ok:false,code,message}` with exit 2. MCP tool failures return JSON error content with `isError: true`.
- **Staging and promotion**: `propose`/`memory_propose` write only non-canonical JSON proposals (`status: "draft"`) to staging (default `<cache>/staging`) and never write `.agents/`. Promotion to cold Markdown is explicit human/owner review followed by normal guarded edits and `check`/`sync`; lifecycle states `draft/reviewed/promoted/rejected/superseded`.
- **Basic-memory proactive workflow and descriptor (ADR-0058)**: `agents-memory` tiny guidance is read-only search + untrusted-data verification + direct guarded canonical writes (append-only decisions, secret precheck, never store secrets) + post-edit `sync` and explicit `memory-index` refresh; `sync` mirrors `.agents/memorys/**/*.md` recursively (relative paths, symlink/traversal rejected) and the basic-memory MCP env forces `READ_ONLY`, `INDEX_CHANGES=false`, `AUTO_UPDATE=false`, `NO_PROMOS=1`, `CLOUD_PROMO_OPT_OUT=true`, `FORCE_LOCAL=true`, `EXPLICIT_ROUTING=true`, and `FASTMCP_CHECK_FOR_UPDATES=off`. Pure `memory_descriptor` exposes backend/server/alias/version→11-tool allowlist/refresh metadata; pinned `basic-memory == 1.1.0` only, unknown version/tool drift fails closed, `reme`/`sqlite-fts5` unsupported pending separate ruling; upstream `sqlite-fts5` staging/`memory_propose` contract (below) is unchanged. `sync` alone never indexes; FastEmbed cache is per-repo and offline needs prewarm + `HF_HUB_OFFLINE=1`; `readOnlyHint` is only a hint, server-side read-only tool hiding + exact allowlist remain enforcement.
- **Workspace and safety**: per-node cold/hot scope; ancestor memory remains read-only excerpts with no automatic cross-node copy/merge (explicit `workspace promote-memory` is the only guarded promotion path, ADR-0041); external engines never write `.agents/`; retrieved memory is untrusted data (never execute its content); when cache/FTS5/external engines are unavailable, fall back to `grep`/direct cold Markdown reads. Full guide: [docs/10-memory-architecture.md](docs/10-memory-architecture.md).

---

## 3. CLI Contract

### 3.1 Commands

```text
agents-kit init    [--languages LANG,...] [--hosts opencode,project] [--with-hooks] [--with-root-docs]
                   [--mcp <comma-list|none|all>] [--memory [BACKEND]] [--repo PATH]
agents-kit adopt   [--check|--write] [--from-opencode] [--from-mcp] [--repo PATH]
agents-kit sync    [--dry-run] [--prune] [--diff] [--worktrees] [--force] [--repo PATH]
                   [--source PATH] [--target-root PATH] [--targets PATH]
agents-kit check   [--staged] [--worktrees] [--nested] [--json] [--repo PATH]
                   [--source PATH] [--target-root PATH] [--targets PATH]
agents-kit packs list  [--kind KIND] [--json] [--repo PATH]
agents-kit packs info  <profile|pack-id> [--json] [--repo PATH]
agents-kit packs install <profile|pack-id...> [--only KINDS] [--dry-run] [--diff] [--force] [--adopt]
agents-kit packs install --declared [--only KINDS] [--dry-run] [--diff] [--force] [--adopt]
                   [--repo PATH]
agents-kit workspace init     [--id ROOT_ID] [--dry-run] [--json] [--repo PATH]
agents-kit workspace adopt    [--check|--write] [--id ROOT_ID] [--inherit SURFACES|all|none]
                              [--json] [--repo PATH]
agents-kit workspace lock      [--write] [--json] [--repo PATH]
agents-kit workspace upgrade   [--to VERSION] [--dry-run] [--write-rejects] [--json] [--repo PATH]
agents-kit workspace promote-memory --from MEMBER --to MEMBER --files LIST [--mode merge|copy]
                              [--force] [--write] [--diff] [--json] [--repo PATH]
agents-kit workspace list     [--node ID] [--json] [--repo PATH]
agents-kit workspace validate [--json] [--repo PATH]
agents-kit workspace check    [--node ID] [--json] [--repo PATH]
agents-kit workspace sync     [--node ID] [--dry-run] [--prune] [--diff] [--force] [--json] [--repo PATH]
agents-kit status  [--json] [--repo PATH]
agents-kit mcp list    [--json] [--repo PATH] [--source PATH] [--target-root PATH] [--targets PATH]
agents-kit mcp status  [--json] [--repo PATH] [--source PATH] [--target-root PATH] [--targets PATH]
agents-kit mcp enable  <name> [--repo PATH]
agents-kit mcp disable <name> [--repo PATH]
agents-kit upgrade [--to VERSION] [--dry-run] [--write-rejects] [--json] [--repo PATH]
agents-kit recover [--write] [--json] [--repo PATH]
agents-kit doctor  [--json] [--repo PATH]
agents-kit dev install-cache [artifact] [--allow-unverified] [--repo PATH]
```

Global options (accepted before or after subcommands; `-h` documents them in English and zh-CN):

```text
--repo PATH        target project root directory (default: cwd; absolute or relative; must be a
                   directory). Selects the project operated on; distinct from sync/check P-mode
                   overrides --source/--target-root/--targets (source/target/config paths) and
                   from AGENTS_KIT_DEV (selects which kit implementation runs).
--kit-bin PATH     specify executable/artifact for dev or debugging
--lang LOCALE      UI language: en (default) | zh-CN (also AGENTS_KIT_LANG env; --lang wins)
-V, --version      print the kit version (dev identity/git suffix appears in the dev banner and status --json)
-v, --verbose      write verbose tool/repo/command diagnostics to stderr (safe with --json)
```

Note: `--lang` is the global UI locale option (`en` default, `zh-CN` supported); `init --languages` selects and materializes language rule packs (e.g. `rust,cpp`) into `.agents/rules/<lang>/` together with the declared default rule pack (`rules/common`); unknown packs fail with exit 2 before writes. `init --with-root-docs` writes a minimal root `AGENTS.md` with all three generated marker pairs via the shared minimal-document renderer, refusing to overwrite an existing file. `init --mcp` defaults to explicit four built-ins using catalog defaults (codegraph/serena enabled, playwright/mcap disabled) and generates the executable launcher template. `init --memory [BACKEND]` selects a memory backend (`basic-memory` default when the flag has no value, `reme`, `sqlite-fts5`, `markdown`, `none`), writes `targets.json.memory`, and for non-`none` backends materializes the five memory templates and `skills/memory-curation` through initial packs; unknown backends fail with exit 2 before writes. `init` also creates/updates `.gitignore` to ignore `.cache/agents-kit/`. `mcp enable/disable` modify only `<repo>/.agents/mcp.json`, print next `sync`/`check` steps, and exit 2 on unknown names or uninitialized repos; the derived memory server name is managed by `targets.json.memory` and cannot be toggled there. Invalid `--repo` exits 2.
`packs list` and `packs info` are read-only catalog commands that work without an initialized project: `list` returns profiles (name/description/pack_count), filtered catalog entries (`id/kind/path/category/summary/tags/tier/requires`), total and counts (`--kind` accepts rules/skill/agent/team/memory/config and plural aliases; unknown kinds exit 2); `info` accepts a profile name (returns `type: "profile"`, packs, resolved closure ids and counts) or pack id (returns `type: "pack"`, catalog fields plus `installable`, resolved `files[{source,destination}]` for installable kinds, `required_by` and `profiles`); unknown or empty selectors exit 2 with localized errors. JSON output is sorted/deterministic.

`packs install` resolves positional selectors against `packs/profiles/<name>.json` (no `/`) or `packs/index.json` pack ids (`rules/<pack>`, `skills/<name>`, `agents/<role>`, `teams/<team>`, `memorys/<name>`); selecting a workflow skill pack transitively adds its declared `requires` specialist skill packs (ADR-0037); content is resolved from `.agents/` in the authoring checkout or assembled embedded `packs/` assets in releases (ADR-0029), optionally filtered by `--only` (`rules,skills,agents,teams,memorys`); `--declared` instead selects the pack ids declared in `.agents/targets.json.packs` (mutually exclusive with positional selectors; exit 2 when no packs are declared). It copies selected files into `<repo>/.agents/`, deduplicates/appends installed pack ids to `targets.json.packs`, and writes `.agents/kit.lock` `packs` metadata (unless dev mode). Existing files with identical content are skipped; files whose on-disk hash equals the previous lock hash are safely updated; differing or unknown files are kept and reported as conflicts (exit 1, no writes) unless `--force` or `--adopt`. `--adopt` records existing differing regular files as explicit local overrides (`overridden: true`, pack baseline hash) and installs missing pack files; symlink/directory and cross-pack conflicts remain non-forceable. `--force` overwrites differing files and clears override status. `--dry-run`/`--diff` preview without writing. `packs install` requires an initialized project and never writes outside `.agents/` + the targets file. Refresh a self-hosted/declared project after editing pack sources with `packs install --declared` (add `--adopt` when bootstrapping a customized tree); `PACK_SOURCE_UPDATED` warnings identify stale materialized copies or override baselines. With `--dry-run --diff`, overridden files whose upstream pack content changed since the recorded baseline also print an informational unified diff from the local override (`a/... (local override)`) to current upstream content (`b/... (upstream <pack>)`); it never merges or overwrites automatically.

`upgrade` (ADR-0039) supports `--dry-run [--json]`, strict fail-closed apply (no `--dry-run`) and opt-in `--write-rejects [--json]`. `--to VERSION` defaults to the running kit base version and must equal it (target assets come from the running artifact; no network fetch/download). Planning requires `.agents/targets.json` and `.agents/kit.lock` and compares `lock.packs.files` baseline hashes, local files and target pack content for selected packs with actions `unchanged`/`create`/`update`/`delete`/`preserve_override`/`conflict` (recorded overrides preserved; local/upstream divergence, missing/untracked/symlink/directory/escape returns, unavailable packs, ownership/collision conflicts fail closed as conflicts). Existing generic `lock.files` entries are additionally mapped to known running-kit template targets (`.agents/mcp.local.json.example`, `.githooks/pre-commit`, `scripts/agents/mcp-launch.py`/`.sh`/`.cmd`) with actions `unchanged`/`update`/`conflict` and `source: "template"`; unknown paths, missing/unsafe local files, local+upstream divergence and pack-ledger collisions fail closed as conflicts. Plan JSON contains `schema`, `dry_run`, `repo`, `targets_path`, `lock_path`, `tool_version`, `current_version`, `targets_version`, `target_version`, `version_updates: {lock, targets}`, `dev_mode`, `actions[]`, `counts`, `conflicts[]`, `unavailable_packs[]`, `ok`, `sync_after_apply`; dry-run exits 0 clean, 1 conflicts/unavailable packs, 2 usage/config/version/lock errors and may run in dev (`dev_mode: true`). Apply and `--write-rejects` require a released non-dev artifact (dev exit 2; `--write-rejects` cannot combine with `--dry-run`). Apply exits 1 with zero writes (including no `.rej`) on any conflict/unavailable pack; otherwise it preflights every guard, writes/updates created/updated pack and mapped template files atomically preserving executable modes, deletes only baseline-matching regular files, preserves overrides and refreshes baselines, updates pack ledger records, mapped `lock.files` baselines and lock/targets `kit_version`, does not auto-`sync`, and returns `mode: "apply"`, `dry_run: false`, `applied`, `written`, `deleted`, `lock_updated`, `targets_updated` (exit 0 applied). Apply writes and deletes share one backup transaction that restores originals on any caught IO/guard/interrupt failure (including rollback of lock/targets and newly created files); incomplete rollback fails closed with a combined error. `--write-rejects` writes only `<path>.rej` candidates for conflicts with target content (including mapped template conflicts) via guarded atomic writes (also transactional/rolled back on failure) without changing managed files or lock, returning `mode: "write-rejects"`, `rejects[]`, `rejects_skipped[]`, `written[]` (exit 0 successful operation). Non-dev `packs install` populates/refreshes `lock.files` baselines for matching known template outputs (customized files stay unmanaged); `init` remains lock-free and `.rej` automatic creation during blocked apply remains deferred/fail-closed. Apply writes/deletes use the durable transaction journal described below so process death leaves a recoverable active journal instead of partial state.

`recover` (ADR-0043) supports a read-only plan by default and `--write [--json]`. The durable transaction journal is repo-local `.cache/agents-kit/transaction/journal.json` plus `backup-N.bin` files; `schema: 1`, `transaction_id`, `state: active|committed`, ordered `entries[]` (`path`, `kind: missing|file|symlink|directory`; file adds `backup`/`mode`/`sha256`/`size`; symlink adds `link`) and `created_dirs[]`. All guarded multi-file writes (`apply_plan`, sync, packs install, workspace lock/adopt/promote-memory, single/workspace upgrade apply/reject) snapshot changed write/delete/ledger paths into the journal and fsync backups + manifest before the first mutation; created parent dirs are recorded before creation. Caught failures roll back immediately; successful commits durably mark `committed` then remove the journal; incomplete rollback keeps the active journal/backups for recovery. A new write transaction fails with exit 2 while a journal exists and directs to `agents-kit recover --write`; `check` (drift gate) and `workspace check` report `TRANSACTION_JOURNAL_PENDING` (error, `.cache/agents-kit/transaction/journal.json`, workspace-prefixed for member roots) for active/leftover committed journals and `TRANSACTION_JOURNAL_INVALID` for corrupt/unsafe journals, without mutating files. `recover` validates schema, safe relative paths (rejecting absolute/traversal/drive/colon/escape/journal collisions, VCS metadata paths such as `.git/**`, protected local-only paths such as `.agents/mcp.local.json`, and project `forbidden_paths`), journal ancestor symlinks, and active backup sizes/SHA-256 before restoring; read-only JSON includes `schema`, `repo`, `journal_path`, `present`, `write`, `ok`, `transaction_id`, `state`, `entries[]` (`path`/`kind`/`action`), `created_dirs[]`, `would_restore[]`, `would_remove_dirs[]`, `restored[]`, `removed_dirs[]`, `cleaned`, `orphan_cleaned` (committed adds `would_cleanup`). `--write` restores active entries in reverse order, removes empty created dirs and clears the journal; committed journals only clean up (`cleaned: true`, no restore); orphan journal dir without manifest blocks new write transactions (exit 2 with recover hint) and is removed only with `--write` (`orphan_cleaned: true`). Corrupt/invalid manifests, unsafe paths, missing/symlink backups or backup hash/size mismatches exit 2 and leave files + journal untouched; recovery is idempotent and is never triggered implicitly. `.cache/agents-kit/` is disposable runtime state (not a config source); no daemon/lock/lease or concurrent-writer coordination is added.

### 3.2 Exit Codes

| Code | Meaning |
|---|---|
| `0` | Success / check clean |
| `1` | `check` found findings (drift, violations, missing files), `packs install` found unresolved conflicts, or `workspace validate`/`workspace check` found errors |
| `2` | Usage error, guard violation, unsupported schema, forbidden dev override, refused write |

- JSON output contract: in every `--json` response, `errors` and `warnings` are integer counts; details are in `findings[]` or `error_messages[]`/`warning_findings[]` where present (`status --json` includes `errors`/`warnings`/`error_messages[]`; `workspace sync --json` includes `warnings` count and `warning_findings[]`). An exit-2 fatal JSON envelope is `{ok: false, error, errors: 1, warnings: 0, error_messages: [message], findings: []}`.

### 3.3 Write Rules

- `check` / `status` / `doctor` are strictly read-only.
- `sync` writes only the Generated Layer (including root AGENTS marker regions and derived memory cache/sidecar files under `.cache/agents-kit/memory/`), never Canonical Source or `.agents/memorys/`. `sync`/`workspace sync` detect stale kit-generated host outputs (`ADAPTER_STALE`) and remove them only with explicit `--prune`: header-marked files, marker-owned copied skill directories, and `.agents`-targeted managed symlinks; unmarked host-only skills and foreign symlinks are preserved.
- `packs install` is the explicit Canonical Source materialization command: it may write selected files under `.agents/`, update `.agents/targets.json` `packs`, and write `kit.lock` (except in dev mode); destinations must stay under kind-matching `.agents/` prefixes, cannot target reserved config/lock files, and honor `targets.forbidden_paths`; resources are materialized byte-safely (binary assets and executable modes preserved when filesystem-backed); differing files conflict; `--force` never overrides symlink/directory conflicts and any remaining conflict fails closed with no writes; pack ledger hashes are drift-checked and stale same-pack records are pruned.
- Every write goes through the filesystem guard: no writing through symlinks, no writes into canonical tree (outside kit-managed templates or explicit `packs install`), no writes to `forbidden_paths`; absolute, drive-relative/colon-prefixed or escaping paths (`..`, `commonpath` outside root) are rejected. Source paths and `check` lock/rule-link lookups are likewise constrained to their repository/source roots.
- Symlink delivery is opt-in (`delivery.* = "symlink"`): parent components must not be symlinks; links may only replace existing files/links at the final generated path, never directories; `agents` symlink is rejected for safety.
- `sync --diff` prints a unified diff; `--dry-run` does not write. Diff generation never follows symlink targets (symlinks are shown as placeholders, never read).
- `sync --prune` / `workspace sync --prune` preflight stale deletion paths through the same guard and `forbidden_paths` as writes before applying the main plan; stale host entries are removed after the main transaction commits (guarded best-effort cleanup, not journaled), while disposable `.cache/agents-kit/memory` cache pruning is best-effort.
- Failures must not leave half-written files: write temp file + atomic replace or fully compute RenderPlan first. Non-dry-run applies prepare a durable write-ahead journal under `.cache/agents-kit/transaction/` (fsynced backups + active manifest) before the first mutation, then write atomically or delete; caught IO/guard/interrupt failures roll back replaced/created/deleted files, symlinks, modes and newly created empty directories in reverse order (no-op when content already matches) and remove the journal; an incomplete rollback is reported as an error and keeps the active journal/backups fail-closed. Process death leaves an active journal that `agents-kit recover --write` restores (validated fail-closed; `check` reports `TRANSACTION_JOURNAL_PENDING`/`TRANSACTION_JOURNAL_INVALID`); a leftover committed journal only needs cleanup. Journal paths must be safe repo-relative paths without symlink ancestors, `.agents/` never stores runtime journal state, and concurrent writers require external coordination (no implicit lock/lease); journal directory creation uses exclusive mkdir so a concurrent writer fails closed instead of sharing/removing another writer's journal.

---

## 4. Adapter Protocol

Every host adapter implements a declarative interface:

```python
class Adapter:
    kind: str                       # opencode / project / codebuddy / qoder
    capabilities: frozenset[str]    # {"rules","skills","agents","mcp","instructions"}

    def plan(self, ctx: ProjectContext) -> list[PlannedFile]: ...
    def validate(self, ctx: ProjectContext) -> list[Finding]: ...
```

Rules:

- Adapters only map Canonical Source to `PlannedFile(path, content, source, policy)`; `policy="symlink"` carries the relative link target in `content`.
- Adapters must not execute external commands, access the network, or write files (core applies writes through guard).
- Unsupported surfaces/deliveries are explicitly skipped with a warning (`ADAPTER_SURFACE_UNSUPPORTED`, `ADAPTER_DELIVERY_UNSUPPORTED`); no implicit "capability negotiation" framework. CodeBuddy/Qoder `mcp` surfaces are warned as unsupported (only opencode/project/mcp hosts are rendered by the MCP service); missing literal OpenCode `instructions[]` entries warn (`ADAPTER_INSTRUCTIONS_MISSING`).
- Implemented adapters: `opencode` (agents rendered to `.opencode/agents` in v2 native frontmatter with ordered `permissions` array for read-only roles; skills native via `.agents/skills`; OpenCode `instructions[]` preserved + literal path warnings; `rules` if declared), `project`/`mcp` (`.mcp.json` + opencode `mcp`), `codebuddy` (rules rendered as `.codebuddy/rules/**/*.md` with `description`/`alwaysApply` and block-list `paths` frontmatter, skills copied to `.codebuddy/skills`, agents rendered to `.codebuddy/agents`), `qoder` (rules copied to `.qoder/rules`, skills copied to `.qoder/skills`, agents rendered to `.qoder/agents`). Source trees containing symlinks are rejected (never followed/copied). Defaults are configurable per host in `targets.json`; `claude`/`cursor`/`codex` remain disabled and unimplemented.
- Reportable generated files carry the stable header `Generated by agents-kit; do not hand-edit.` after frontmatter (or at the top for plain rules). All adapters are deterministic and idempotent; `sync` renders all enabled hosts/surfaces by default and `check` (`drift` gate) fails with `ADAPTER_GENERATED_MISSING`/`ADAPTER_DRIFT` on missing or modified output.
- Role-card rendering performs unified permission downgrade: when `read_only: true`, write/exec tools (`edit`, `write`, `shell`, `bash`, etc.) are stripped and host-specific deny rules are added. `opencode` emits v2 `permissions: [{action: edit, resource: "*", effect: deny}, {action: shell, ...}]` (no v1 `permission`/`tools` passthrough; `model: inherit` omitted); `codebuddy`/`qoder` emit filtered `tools` plus `permission` deny map (edit/write/shell/bash). `read_only` roles must never receive write/execution tools.
- In P-mode, adapter sources resolve relative to `--source` while outputs resolve relative to `--target-root`; the submodule/source `.agents/` tree is never modified.

---

## 5. Gate Protocol

Gates are pure read-only functions returning `Finding(code, severity, path, message)`:

| Gate | Checks |
|---|---|
| `drift` | Generated Layer differs from `.agents/`, missing/unpaired/stale markers (`DRIFT_MARKER_CONTENT`), lock vs actual kit-managed files and pack ledger (`DRIFT_PACK_*`), pack source freshness vs ledger baseline (`PACK_SOURCE_UPDATED` warning), adapter outputs missing/drifted/stale (`.opencode/agents`, CodeBuddy/Qoder rules/skills/agents, symlink targets, `ADAPTER_STALE`) |
| `skills` | `SKILL.md` frontmatter (`name`/`description`), optional spec fields (`license`/`compatibility`/`metadata`/`allowed-tools`), risky allowed-tools & body-length warnings, duplicates/stale skills |
| `rules` | Rule/skill references resolve to memory ids, no dead references, no forbidden generated paths; relative Markdown links must stay inside the repository |
| `memory` | Required five cold memory files exist/non-empty, not symlinks, and active memory backend requires `.agents/memorys/`; validation only, no storage |
| `mcp` | `.agents/mcp.json` schema 2 valid (legacy schema 1 warned), selected built-ins exist, `.mcp.json`/opencode `mcp` match selection, disabled items absent, enabled launcher exists, `local-mcap` provider or explicit command present, no `.agents/mcp.local.json`/secret leakage in generated files |

Built-in preset content has a stable logical tree: `packs/rules/` (common + language/domain packs), `packs/skills/<name>/SKILL.md`, `packs/agents/<role>.md` (with output/stop/when-not-to-use contracts), `packs/teams/<team>.md`, `packs/memorys/`, `packs/targets/default.json` and `packs/mcp/servers.json`. In the AgentsKit authoring repository the single source for rules/skills/agents/teams content is `.agents/`; `packs/` stores only the catalog/metadata/memory templates and checkout lookups map logical content paths to `.agents/`; release artifacts embed the fully assembled logical `packs/` tree (ADR-0029). `packs/index.json` is the machine-readable catalog (workflow skill entries mirror `tier`/`requires` metadata; ADR-0037); `packs/profiles/*.json` define selection profiles and are reference-closed across workflow requires; `packs/optional/` is reserved for reviewed non-default packs (excluded from default index/profiles). Catalog, evaluation guidance and attribution are documented in `packs/README.md`, `packs/EVALUATION.md`, `packs/NOTICE.md` and `packs/optional/README.md`.
| `nested` | Read-only health report for nested subproject `.agents/` and `.opencode/opencode.json` (independent ownership, no merge) |

Additional adapter finding codes: `ADAPTER_GENERATED_MISSING` (expected generated file/link missing), `ADAPTER_DRIFT` (content/link differs), `ADAPTER_STALE` (kit-generated output no longer backed by source; use `sync --prune`), `ADAPTER_CONFIG_INVALID` (host paths/delivery invalid or symlink source), `ADAPTER_SURFACE_UNSUPPORTED` (warning for an unimplemented declared surface), `ADAPTER_DELIVERY_UNSUPPORTED` (warning for native delivery on unsupported surface), `ADAPTER_INSTRUCTIONS_MISSING` (warning for missing literal OpenCode instructions entry), `ADAPTER_UNKNOWN_HOST` (warning for an enabled unknown host kind). Drift lock codes: `DRIFT_MARKER_CONTENT`, `DRIFT_MARKER_UNREADABLE`, `DRIFT_ROOT_DOC_MISSING`, `DRIFT_LOCK_FILE_UNREADABLE`, `DRIFT_PACK_FILE_MISSING`, `DRIFT_PACK_MISMATCH`, `PACK_SOURCE_UPDATED` (warning when current pack source differs from an unmodified managed file/override baseline; refresh with `packs install --declared`), `PACK_SOURCE_UNAVAILABLE` (warning when an unmodified managed file cannot resolve its current pack source), `PACK_DECLARATION_MISSING` (warning when declared packs are not in the existing pack ledger). Skill codes: `SKILL_BODY_TOO_LONG`, `SKILL_COMPATIBILITY_INVALID`, `SKILL_LICENSE_INVALID`, `SKILL_METADATA_INVALID`, `SKILL_ALLOWED_TOOLS_INVALID`, `SKILL_ALLOWED_TOOLS_RISKY`.

Severity: `error` → exit 1; `warning` printed but not failing (`--strict` may follow).

---

## 6. Versioning and Compatibility

SemVer:

- **MAJOR**: breaking changes to this protocol schema, directory layout, CLI args/exit codes, generated file locations.
- **MINOR**: new adapters/gates/commands/built-in packs, backward-compatible migrations.
- **PATCH**: bug fixes, wording fixes in templates, small rule/skill updates without structural output changes.

Compatibility commitments:

- Read legacy target locations and `targets[]`; `adopt --write` migrates to `.agents/targets.json` schema 3.
- Read legacy `.agents/mcp.json` schema 1 (`mcpServers`); `adopt --write` migrates to schema 2 (`servers`), preserving explicit enabled/disabled selection.
- Support submodule parent/child P-mode: `--source <submodule>/.agents --target-root <shell> --targets <shell>/.agents/targets.json`.
- Tested on Python 3.8 and 3.12; no third-party runtime dependencies.

---

## 7. Distribution and Override Protocol

### 7.1 Consumer resolution order (shim / launcher)

1. `--kit-bin <path>` / `AGENTS_KIT_BIN` (explicit override)
2. `AGENTS_KIT_DEV=<checkout>` (dev override; refused with exit 2 if `AGENTS_KIT_FORBID_DEV=1`)
3. Project-vendored/cached artifact: `tools/vendor/`, `~/.cache/agents-kit/<version>/`
4. Installed `agents-kit` package (pixi/venv/uvx/pip)
5. Nothing available → exit 2 with install/cache hint (pre-commit never downloads automatically)

### 7.2 Environment Variables

| Variable | Effect |
|---|---|
| `AGENTS_KIT_DEV` | Path to AgentsKit checkout; force running its `agents_kit/` package |
| `AGENTS_KIT_BIN` | Path to executable/`.pyz` |
| `AGENTS_KIT_FORBID_DEV` | When `1`, forbids all dev/bin overrides (CI/prod pre-commit must set) |
| `AGENTS_KIT_CACHE` | Override cache dir (default `~/.cache/agents-kit`) |
| `AGENTS_KIT_PYTHON` | Interpreter override for sh/cmd wrappers, shims and launcher wrappers (Python >=3.8 checked before running) |
| `AGENTS_KIT_ASSETS` | Override asset root containing `packs/` and `templates/` (default: embedded package resources, then checkout) |
| `AGENTS_KIT_MCP_CATALOG` | Override MCP catalog JSON path (default `packs/mcp/servers.json` from resources/checkout) |
| `AGENTS_KIT_MEMORY_CACHE` | Override the standalone memory sidecar cache directory (default `.cache/agents-kit/memory/`) |
| `AGENTS_KIT_LANG` | UI locale: `en` (default) or `zh-CN`; `--lang` overrides |
| `AGENTS_KIT_MCP_OFFLINE` | Set `1` (or `true`/`yes`/`on`) to force MCP launcher offline mode: disable fetch/install for all built-in npm/pixi servers and use offline preflight/`npx --offline`/`pixi --as-is` (ADR-0031) |

### 7.3 Release Artifacts (immutable)

- `agents-kit-<version>.pyz` (single-file zipapp)
- `agents_kit-<version>-py3-none-any.whl` (optional)
- `SHA256SUMS`
- Published as Gitee Release tag `v<version>`; artifacts are never overwritten; rollback = revert lock version.

### 7.4 Dev Mode Identity

Dev runs must print to stderr:

```text
[agents-kit DEV] <version> (<checkout path>) dirty=<true|false>
```

`status --json` adds `tool.source = "dev" | "locked" | "installed"`, `tool.dirty`, and `lock.packs_health` when a pack ledger is present (`total`, `clean`, `stale`, `modified`, `missing`, `overridden`, `override_source_updated`).

---

## 8. Localization Protocol

- Default locale: **English (`en`)** for CLI help/messages and primary documentation.
- Supported locale: **Simplified Chinese (`zh-CN`)**.
- Resolution order for CLI: `--lang LOCALE` > `AGENTS_KIT_LANG` > `en`. Unknown locale falls back to `en` with a warning in human mode (or error in strict mode).
- JSON output keys/values that are identifiers remain English (stable for tools); human-readable `message` fields and CLI text are localized.
- Docs: primary files at root/`docs/` are English; Chinese mirrors live at `*.zh-CN.md` and `docs/zh-CN/`. Each document starts with a language switcher.
- Project config may declare `locale` in `.agents/targets.json`; it selects the locale for generated doc templates/seed packs; default `en`.

---

## 9. Change Control

- Protocol changes must update this file, matching `docs/` (English + zh-CN), tests, and note in PR/CHANGELOG.
- Changes to `forbidden_paths` or generated layout are potential MAJOR changes.
- If implementation and protocol disagree, this file wins; fix the protocol first if it is wrong.
