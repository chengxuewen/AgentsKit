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
| Dev Override | Explicit development override of an installed version (`AGENTS_KIT_DEV` / `AGENTS_KIT_BIN` / `--kit-bin`) |

---

## 2. Project Directory Protocol

```text
<project>/
  .agents/
    targets.json          # host declarations + language packs + kit version requirement (schema 3)
    kit.lock              # install/upgrade record (written by kit, never hand-edited)
    rules/                # common/ and language packs, Markdown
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

Optional `.agents/teams/<team>.md` declarations compose role cards into orchestrated workflows. Team frontmatter uses `name`, `description`, `mode: primary`, `lead`, `members` (role names) and `skills` (existing skill names). Teams are declarative orchestration metadata: hosts may render them once adapters support it, and the kit never launches them as services or agents.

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
- Adapters must never write into `forbidden_paths`.
- Rendering must not modify non-managed fields in `targets.json`; `upgrade` updates `kit_version` only during explicit upgrade.
- `locale` is optional (`en` default; `zh-CN` supported). CLI locale resolution is documented in §9.

### 2.2 Generated Markers

Managed regions in root docs use stable ASCII markers (matching existing repositories):

```markdown
<!-- BEGIN:agents-skills -->
...
<!-- END:agents-skills -->
<!-- BEGIN:agents-memory -->
...
<!-- END:agents-memory -->
```

Rules:

- Content outside markers is hand-written narrative; kit never rewrites it.
- Fully generated files (`.mcp.json`, `SKILL.md`, `CONSTRAINTS.md`, `.opencode/agents/*`) carry only a stable header:
  `Generated by agents-kit; do not hand-edit.`
- **Generated files must not embed the kit version**, avoiding noisy diffs on patch upgrades; versions live only in `kit.lock` and `status`.
- Rendering must be idempotent: two consecutive `sync` runs produce byte-identical output.

### 2.3 `kit.lock`

```json
{
  "schema": 1,
  "kit_version": "0.1.0",
  "artifact": "agents-kit-0.1.0.pyz",
  "sha256": "<64 hex>",
  "files": {
    ".agents/rules/common/security.md": "<sha256>",
    ".agents/skills/repo-audit/SKILL.md": "<sha256>"
  }
}
```

Rules:

- Only a released `init/adopt/upgrade` may write `kit.lock`.
- Dev mode never modifies `kit.lock`.
- `files` records installed hashes for 3-way upgrades: if current hash == old lock hash, replace safely; if different, keep the project's modification and report a conflict.
- `sha256` verifies cached/vendored artifacts; `upgrade` requires a valid artifact or explicit `--from-source` (dev-only).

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

- Built-ins may be omitted (catalog `default_enabled` applies) or explicit; custom `stdio`/`remote` entries require `command`/`url` and `enabled`.
- Override merge priority for fields such as `command`/`args`/`version`/`env`: catalog defaults < project `.agents/mcp.json` < parent P-mode override (`--source`/`--target-root`/`--targets`, when applicable). `env` maps merge per key; other fields are replaced.
- Legacy schema 1 (`mcpServers` full command form) is readable, reported by `status` and `adopt --check`, and migrated by `adopt --write`; schema 2 is canonical.
- `.agents/mcp.local.json` is read at launcher runtime for local overrides/secrets and may be read **read-only** by `check` solely to detect leaked values in generated files (values are never echoed); `sync`/renderers/`mcp list`/`status`/`doctor` never read it, and it must never be rendered into tracked/generated files.
- Disabled entries never appear in `.mcp.json` or `.opencode/opencode.json`; `sync` replaces the opencode `mcp` block while preserving all non-`mcp` keys and existing local type style (`local`/`stdio`).
- Enabled built-ins dispatch through the thin generated launcher. `init` writes a cross-platform Python core (`scripts/agents/mcp-launch.py`) plus POSIX (`scripts/agents/mcp-launch.sh`) and Windows (`scripts/agents/mcp-launch.cmd`) wrappers; POSIX renders `.sh <server-name>`, Windows renders `cmd /c ...\mcp-launch.cmd <server-name>` (explicit command overrides may render directly). The launcher resolves catalog/project config, never installs packages, never acts as a gateway, and reports a clear error when `local-mcap` has no provider and no explicit command. The kit never vendors MediaServo provider code.
- Supported platforms are Linux, macOS and Windows on Python 3.8+; all CLI contracts/JSON/exit codes are platform-independent. The project shim template ships in POSIX (`templates/agents-kit.shim.tmpl`) and Windows (`templates/agents-kit.shim.cmd.tmpl`) variants.
- `check`'s `mcp` gate validates config validity, selected built-ins/launcher existence, generated `.mcp.json`/opencode consistency, disabled residue, `local-mcap` provider availability and absence of local secrets in generated files. `mcp enable/disable` edits only `<repo>/.agents/mcp.json`.

### 2.5 Repository Self-Governance and Commit Contract

AgentsKit itself dogfoods the `.agents/` layout described in §2: `targets.json` schema 3 (`opencode` + `project` enabled, others disabled), `mcp.json` schema 2 (codegraph/serena enabled; playwright/mcap disabled), `rules/common/*`, `skills/*/SKILL.md`, `agents/*.md`, `memorys/*.md` and generated MCP layer from `sync`. `AGENTS.md` is the agent hub and contains stable marker regions `<!-- BEGIN:agents-skills -->` / `<!-- BEGIN:agents-memory -->`; in v0.1.0 non-MCP marker surfaces are maintained manually and explicitly labeled as placeholders until non-MCP rendering is implemented.

Accepted-but-not-yet-implemented decisions from the 2026-12-21 one-by-one adjudication are recorded in ADR-0007 through ADR-0016 (indexed in `docs/adr/README.md`) and tracked in `.agents/memorys/backlog.md`; this protocol describes current implemented behavior until those batches land.

Commit messages are governed by `docs/commit-conventions.md` (zh-CN mirror `docs/zh-CN/commit-conventions.md`), which summarizes Conventional Commits 1.0.0, Angular commit guidelines, commitlint, gitlint, Kubernetes guidelines and Pro Git: format `<type>(<scope>): <subject>` (optional scope; types `feat/fix/docs/refactor/test/chore/build/ci/perf/revert/style`), English lowercase imperative subject <= 72 chars with no trailing period, a body explaining what/why and actual validation (required by default, configurable via `.commitlint.json`), recognized footers (`BREAKING CHANGE:`/`BREAKING-CHANGE:`, `Refs:`, `Closes:`, `Fixes:`, optional trailers), atomic commits, and no mandatory AI/tool trailers. `scripts/commit-lint.py` (stdlib Python 3.8+, `--message-file`, `--stdin`, `--json`, exit 0/1/2) enforces it; `.githooks/commit-msg` invokes the linter, `.githooks/pre-commit` runs `agents-kit check`, doc-link checks and commit-lint tests, and `scripts/install-hooks.sh` sets `core.hooksPath=.githooks`. Hooks are never bypassed with `--no-verify`; unpublished commit messages may be rewritten only if their trees remain unchanged, and published history is never rewritten.

---

## 3. CLI Contract

### 3.1 Commands

```text
agents-kit init    [--languages LANG,...] [--hosts opencode,project] [--with-hooks]
                   [--mcp <comma-list|none|all>] [--repo PATH]
agents-kit adopt   [--check|--write] [--repo PATH]
agents-kit sync    [--dry-run] [--diff] [--worktrees] [--repo PATH]
                   [--source PATH] [--target-root PATH] [--targets PATH]
agents-kit check   [--staged] [--worktrees] [--nested] [--json] [--repo PATH]
                   [--source PATH] [--target-root PATH] [--targets PATH]
agents-kit status  [--json] [--repo PATH]
agents-kit mcp list    [--json] [--repo PATH]
agents-kit mcp status  [--json] [--repo PATH]
agents-kit mcp enable  <name> [--repo PATH]
agents-kit mcp disable <name> [--repo PATH]
agents-kit upgrade [--to VERSION] [--dry-run] [--repo PATH]
agents-kit doctor  [--json] [--repo PATH]
```

Global options (accepted before or after subcommands; `-h` documents them in English and zh-CN):

```text
--repo PATH        target project root directory (default: cwd; absolute or relative; must be a
                   directory). Selects the project operated on; distinct from sync/check P-mode
                   overrides --source/--target-root/--targets (source/target/config paths) and
                   from AGENTS_KIT_DEV (selects which kit implementation runs).
--kit-bin PATH     specify executable/artifact for dev or debugging
--lang LOCALE      UI language: en (default) | zh-CN (also AGENTS_KIT_LANG env; --lang wins)
--version          print version and git describe when available
-v/--verbose
```

Note: `--lang` is the global UI locale option (`en` default, `zh-CN` supported); `init --languages` selects language packs (e.g. `rust,cpp`). `init --mcp` defaults to explicit four built-ins using catalog defaults (codegraph/serena enabled, playwright/mcap disabled) and generates the executable launcher template. `mcp enable/disable` modify only `<repo>/.agents/mcp.json`, print next `sync`/`check` steps, and exit 2 on unknown names or uninitialized repos. Invalid `--repo` exits 2.

### 3.2 Exit Codes

| Code | Meaning |
|---|---|
| `0` | Success / check clean |
| `1` | `check` found findings (drift, violations, missing files) |
| `2` | Usage error, guard violation, unsupported schema, forbidden dev override, refused write |

### 3.3 Write Rules

- `check` / `status` / `doctor` are strictly read-only.
- `sync` writes only the Generated Layer, never Canonical Source.
- Every write goes through the filesystem guard: no writing through symlinks, no writes into canonical tree (outside kit-managed templates), no writes to `forbidden_paths`.
- `sync --diff` prints a unified diff; `--dry-run` does not write.
- Failures must not leave half-written files: write temp file + atomic replace or fully compute RenderPlan first.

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

- Adapters only map Canonical Source to `PlannedFile(path, content, kind, source)`.
- Adapters must not execute external commands, access the network, or write files (core applies writes through guard).
- Unsupported surfaces are explicitly skipped with a reason; no implicit "capability negotiation" framework.
- MVP interfaces: `opencode`, `project`, `codebuddy`, `qoder`; `claude`/`cursor`/`codex` disabled and unimplemented.

---

## 5. Gate Protocol

Gates are pure read-only functions returning `Finding(code, severity, path, message)`:

| Gate | Checks |
|---|---|
| `drift` | Generated Layer differs from `.agents/`, missing markers, lock vs actual kit-managed files |
| `skills` | `SKILL.md` frontmatter, description, trigger registry, duplicates/stale skills |
| `rules` | Rule/skill references resolve to memory ids, no dead references, no forbidden generated paths |
| `memory` | Numbering high-water mark/duplicates, archive/quota, ownership; validation only, no storage |
| `mcp` | `.agents/mcp.json` schema 2 valid (legacy schema 1 warned), selected built-ins exist, `.mcp.json`/opencode `mcp` match selection, disabled items absent, enabled launcher exists, `local-mcap` provider or explicit command present, no `.agents/mcp.local.json`/secret leakage in generated files |

Built-in preset sources live under `packs/`: `rules/` (common + language/domain packs), `skills/<name>/SKILL.md`, `agents/<role>.md`, `teams/<team>.md`, `memorys/`, `targets/default.json` and `mcp/servers.json`. Their catalog, selection guidance and attribution are documented in `packs/README.md` and `packs/NOTICE.md`.
| `nested` | Read-only health report for nested subproject `.agents/` and `.opencode/opencode.json` (independent ownership, no merge) |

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
| `AGENTS_KIT_LANG` | UI locale: `en` (default) or `zh-CN`; `--lang` overrides |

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

`status --json` adds `tool.source = "dev" | "locked" | "installed"`, `tool.dirty`.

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
