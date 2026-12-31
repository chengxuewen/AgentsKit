# 13 · Configuration Reference

English | [简体中文](zh-CN/13-configuration-reference.md)

> Reference for MCP catalog/config, generated outputs, targets and lock files. CLI behavior is in [12-cli-reference.md](12-cli-reference.md); normative contracts are in [PROTOCOL.md](../PROTOCOL.md).

## Built-in MCP Catalog

Catalog: [`packs/mcp/servers.json`](../packs/mcp/servers.json) schema 2 (no secrets, no machine paths). Four built-ins:

| Name | Kind / pin | Requires | Default (`default_enabled`) | Launch behavior |
|---|---|---|---|---|
| `local-codegraph` | npm `@colbymchenry/codegraph` `1.6.7`, args `serve --mcp` | `node` (and `npx`) | enabled | launcher runs project-local `.cache/agents-kit/mcp/npm/node_modules/.bin/codegraph` when installed, else offline preflight (`npm exec --offline` + `npx --offline --yes`); network fetch requires explicit `allow_fetch: true` |
| `local-playwright` | npm `@playwright/mcp` `0.0.82` | `node`, `chromium` (Playwright browser) | disabled | launcher runs project-local installed bin when present, else offline preflight (`npm exec --offline` + `npx --offline --yes`); network fetch requires explicit `allow_fetch: true` |
| `local-serena` | pixi env `serena`, task `mcp-serena` `2.1.0` | `pixi` + project pixi manifest (`serena` env and `mcp-serena` task) | enabled | launcher runs `pixi run --as-is -e serena [--manifest-path <repo>/.agents/pixi.toml] mcp-serena` offline by default (network requires explicit `allow_fetch: true`); the target repository must provide a pixi manifest such as `.agents/pixi.toml` or `pixi.toml` with the `serena` environment and task |
| `local-mcap` | kind `project`, provider `MediaServo` | `python3` + project provider (or explicit `command`) | disabled | launcher runs `python3 <provider>`; default candidates `scripts/agents/mcp-mcap.py` and `3rdparty/MediaServo/scripts/agents/mcp-mcap.py` |

Notes:

- The launcher is a thin dispatcher (not a gateway) and is **offline by default**: npm servers run the project-local install from `agents-kit mcp setup` (`.cache/agents-kit/mcp/npm/node_modules/.bin/<bin>`) when present, otherwise preflight the local npm cache offline (`npm exec --offline` + `npx --offline --yes`); pixi servers use `pixi run --as-is`; missing packages fail clearly with no network request. Network fetch/install requires explicit top-level or per-server `allow_fetch: true` in `.agents/mcp.json`/`.agents/mcp.local.json`, and `AGENTS_KIT_MCP_OFFLINE=1` forces offline regardless. `mcp list`/`mcp status` / doctor expose fetch mode (`fetch=allowed|disabled` / `mcp_fetch`) without downloading; explicit `command`/`args` overrides remain user-owned. The launcher prepends repo pixi-env `bin` dirs (node/npm/npx/pixi discovery), sets `POLYORCH_AGENT_ROOT`/`AGENTS_KIT_AGENT_ROOT`, and accepts `--probe-mode --probe-root <dir>` only for the derived memory server with a validated private temp root.
- The launcher has a cross-platform Python core (`mcp-launch.py`) plus thin POSIX `.sh` and Windows `.cmd` wrappers. POSIX uses `exec` (stdio inherited); Windows uses `subprocess` with inherited stdio and `cmd /c` for `.cmd`/`.bat` commands. `mcp list`/`doctor` accept the local Python executable on Windows. For already-initialized repos, `agents-kit sync --launchers` explicitly materializes these kit-managed launcher files without running `init`; it refuses to overwrite existing non-kit files (collision-safe fail-closed, exit 2).
- `local-mcap` provider code is project-owned; AgentsKit never vendors MediaServo code. If enabled without a provider file and without an explicit `command`, `check` reports `MCP_PROVIDER_MISSING` (exit 1) and the launcher exits 2 with a clear error.
- `mcp list`/`doctor` probe availability without installing or downloading: node executable, `pixi`, Chromium/Playwright browser locations, `python3`, provider file; output includes fetch mode (`allow_fetch`/`mcp_fetch`). The current probes check tool binaries and browser caches, not project pixi manifest/env/task readiness; a project without a pixi manifest still fails when launching `local-serena` until it provides one (see troubleshooting in [14-recipes-and-troubleshooting.md](14-recipes-and-troubleshooting.md)).

## `.agents/mcp.json` (schema 2)

Default output of `init --mcp` (explicit four entries, catalog defaults):

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "local-codegraph": {"enabled": true},
    "local-playwright": {"enabled": false},
    "local-serena": {"enabled": true},
    "local-mcap": {"enabled": false}
  }
}
```

Built-ins may be omitted; omitted entries use catalog `default_enabled`. For example, this enables `local-playwright` while leaving codegraph/serena enabled and mcap disabled:

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "local-playwright": {"enabled": true}
  }
}
```

Project overrides (merge priority: catalog defaults < project `.agents/mcp.json` < parent P-mode override when applicable; `env` maps merge per key, other fields replace):

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "local-codegraph": {
      "enabled": true,
      "version": "1.6.7",
      "args": ["serve", "--mcp"],
      "env": {"LOG_LEVEL": "info"}
    },
    "local-playwright": {"enabled": false},
    "local-serena": {"enabled": true},
    "local-mcap": {
      "enabled": false,
      "provider_path": "scripts/agents/mcp-mcap.py"
    },
    "custom-stdio": {
      "enabled": true,
      "type": "stdio",
      "command": "my-mcp",
      "args": ["--serve"]
    },
    "qt-docs": {
      "enabled": true,
      "type": "remote",
      "url": "https://qt-docs-mcp.qt.io/mcp"
    }
  }
}
```

Supported fields:

- Built-ins: `enabled`, `command`, `args`, `version` (npm package version), `env`, and for `local-mcap`: `provider_path`/`provider_script`/`script`/`provider` (path) or `provider_paths`; `type: "remote"` + `url` can convert an entry to remote.
- Custom entries (names not in catalog): `enabled` (default `true`), `type` (`stdio`/`local`/`remote`/`http`), `command` (string or list), `args`, `env`, `url` for remote. Enabled custom stdio requires `command`; enabled remote requires `url`; unknown catalog-less entries with neither are errors.
- Explicit `command` override renders the resolved command directly instead of dispatching through the launcher (and satisfies `local-mcap` provider requirement).
- Disabled entries are never rendered.
- Legacy schema 1 is still readable: `{"schema": 1, "mcpServers": {"name": {"command": "...", "args": [...], "env": {...}}}}`. It is reported as `MCP_LEGACY_SCHEMA` (warning) by `check`, shown as `legacy_schema: true`/`migration_needed: true` by `status`, and migrated by `adopt --write`. Schema 1 behaves as the explicit server set (no implicit catalog defaults are injected).

## Generated `.mcp.json` and `.opencode/opencode.json`

`sync` writes two files under the target root (default `--repo`):

`.mcp.json` (explicit four default selection with playwright/mcap disabled):

```json
{
  "$comment": "Generated by agents-kit; do not hand-edit.",
  "mcpServers": {
    "local-codegraph": {
      "type": "stdio",
      "command": "scripts/agents/mcp-launch.sh",
      "args": ["local-codegraph"]
    },
    "local-serena": {
      "type": "stdio",
      "command": "scripts/agents/mcp-launch.sh",
      "args": ["local-serena"]
    }
  }
}
```

`.opencode/opencode.json` defaults to OpenCode V2 when creating a new base (existing non-`mcp` keys are preserved on update; existing V1/V2 structure and `stdio` style are preserved unless host policy overrides it; `mcp.servers` is used for V2 and `mcp.<name>` for V1):

```json
{
  "$schema": "https://opencode.ai/config.json",
  "$comment": "Generated by agents-kit; do not hand-edit.",
  "mcp": {
    "servers": {
      "local-codegraph": {
        "type": "local",
        "command": ["scripts/agents/mcp-launch.sh", "local-codegraph"]
      },
      "local-serena": {
        "type": "local",
        "command": ["scripts/agents/mcp-launch.sh", "local-serena"]
      }
    }
  }
}
```

Host policy in `targets.json` supports `mcp_format: "auto" | "v1" | "v2"` (default `auto`): existing V1 configs stay V1, no-config/new projects default to V2, explicit `v1`/`v2` forces conversion. OpenCode `file` may point to `.opencode/opencode.jsonc` (or a `.jsonc` sibling is detected when `.json` is absent); JSONC comments/trailing commas are readable, but rewriting a `.jsonc` target that still contains comments/trailing commas fails closed (`sync` exit 2) and leaves the file untouched. Unmanaged server names already present in `.mcp.json` or OpenCode `mcp`/`mcp.servers` make `sync` fail closed with exit 2 (use `adopt --from-mcp`/`--from-opencode --write` to import or `sync --force` to overwrite).

Generated custom/override examples:

```json
{
  "mcpServers": {
    "custom-stdio": {"type": "stdio", "command": "my-mcp", "args": ["--serve"], "env": {"LOG_LEVEL": "info"}},
    "qt-docs": {"type": "remote", "url": "https://qt-docs-mcp.qt.io/mcp"}
  }
}
```

OpenCode equivalent entries use `command` as an argv array for stdio/local entries, `environment` instead of `env`, and `{"type": "remote", "url": "..."}` for remote entries (V2 omits `enabled`; V1 includes `"enabled": true`). On Windows the default generated entries use `cmd /c scripts\agents\mcp-launch.cmd <name>` in both `.mcp.json` and opencode `mcp` instead of the `.sh` wrapper; `sync`/`check` resolve the wrapper for the current OS (so run `sync` after switching platforms in a shared checkout).

## `.agents/mcp.local.json` (runtime-only)

- Intended for local env/secret overrides; copy `.agents/mcp.local.json.example` → `.agents/mcp.local.json` (keep untracked).
- Read at runtime by the launcher core (`scripts/agents/mcp-launch.py`, invoked via the `.sh`/`.cmd` wrappers), merging `servers.<name>` overrides on top of project config (per-key `env` merge). `check` may also read it **read-only** solely to detect leaked values in generated files (it never echoes values); `sync`/renderers/`mcp list`/`status`/`doctor` never read it, and it never appears in `.mcp.json` or `.opencode/opencode.json`.
- `check` scans generated files for references to `mcp.local.json`, values from the local file, and secret-like env keys (e.g. names containing `token`, `secret`, `password`, `api_key`) and reports `MCP_LOCAL_SECRET_LEAK`.
- Example (matches the init example):

```json
{
  "schema": 2,
  "servers": {
    "local-codegraph": {
      "env": {"EXAMPLE_TOKEN": "replace-locally"}
    }
  }
}
```

## `.agents/targets.json` (schema 3)

Canonical project declarations. `init` creates a file based on [`packs/targets/default.json`](../packs/targets/default.json):

```json
{
  "schema": 3,
  "kit_version": "0.1.0",
  "source": ".agents",
  "locale": "en",
  "packs": ["rules/common", "rules/rust"],
  "hosts": [
    {"label": "opencode", "kind": "opencode", "enabled": true, "file": ".opencode/opencode.json"},
    {"label": "project", "kind": "mcp", "enabled": true, "file": ".mcp.json"},
    {"label": "codebuddy", "kind": "codebuddy", "enabled": false}
  ],
  "forbidden_paths": ["CODEBUDDY.md", ".codebuddy/mcp.json", ".cursor/skills", ".claude/skills"]
}
```

- Legacy paths readable for migration: `.agents/agents/targets.json`, `scripts/agent-targets.json`, `scripts/agents/agent-targets.json`; legacy `targets[]` shape is accepted and `adopt --write` migrates to canonical `.agents/targets.json` schema 3.
- `locale` (`en` default, `zh-CN` supported) is project metadata; `forbidden_paths` is enforced by the write guard.
- `hosts` declarations drive MCP + adapter rendering: `surfaces`, source/target paths, and `delivery` (`native|copy|symlink`) are honored for OpenCode, CodeBuddy and Qoder; unknown kinds produce warnings. `claude`/`cursor`/`codex` remain disabled. `packs install` appends selected preset ids to `packs`.
- Optional `governance_lint` object enables role/team structure and generated-tracked checks (ADR-0055; default `profile: "off"`):
  - `profile`: `off` or `strict`.
  - `require_acceptance`: require a non-empty `My acceptance:` line in every role body (default `false`).
  - `generated_tracked`: enable local read-only git tracking/ignore checks (default `false`); unavailable git/worktree reports `GENERATED_TRACKED_UNAVAILABLE`.
  - `generated_paths`: safe relative generated paths to verify (default `["AGENTS.md", ".mcp.json", ".opencode/opencode.json"]`).
- Optional `rule_lint` object enables rule reference/path and MCP/mount checks (ADR-0054; default `profile: "off"`):
  - `profile`: `off` or `strict`.
  - `allow_ids`: external C/D/PIT IDs accepted by citation resolution.
  - `allow_paths`: backticked repository path tokens accepted missing.
  - `mcp_router_rule`: optional safe relative path under the source directory for the MCP routing rule; when set, enabled MCP servers must be named there and it must be mounted in OpenCode `instructions[]`.
- Optional `skill_lint` object enables stronger skill checks (ADR-0053; default `profile: "off"`):
  - `profile`: `off` or `strict` (strict enables frontmatter/reference/path lint).
  - `triggers_file`: optional safe relative matrix path under `.agents/skills/` (e.g. `TRIGGERS.md`); `null`/empty disables matrix checks.
  - `triggers_severity`: `warning` (default) or `error` for trigger ownership findings.
  - `allow_commands`: external `/skill` command names accepted without local skill directories.
  - `allow_paths`: relative path tokens accepted without existing local files.
- Optional `memory_lint` object enables structured memory lint (ADR-0052; default `profile: "off"`):
  - `profile`: `off` (default) or `structured`.
  - `allow_ids`: optional list of external IDs accepted by local citation resolution (default `[]`).
  - `evidence_lint`: optional boolean (default `false`) requiring claim sentences to name command/test evidence.
  - `max_status_bytes` (default 8000), `max_file_bytes` (default 262144), `max_chunk_entries` (default 64): positive integer size/chunk limits.
- Optional `role_fields` object controls source role-field loss policy (ADR-0051; omitted defaults to `warn`):
  - `policy`: `warn` (report `ROLE_FIELD_DROPPED` warning without changing output), `preserve` (append deterministically preserved dropped fields to generated role body), `strict` (report as error so `check` fails), or `off` (no diagnostic/preservation).
- Optional `repo_templates` object maps safe relative destination paths to template-driven documents
  (default `{}`; needs `template` or `markers`):
  - `template`: optional safe relative template source path (copied/rendered to the destination;
    omitted means an existing destination file is marker-updated in place).
  - `markers`: object of marker names to renderers inserted between `<!-- BEGIN:<name> -->` and
    `<!-- END:<name> -->`:
    - `kind: "lines"`: `file` safe relative line source, optional `join` (default `", "`) and
      positive `width` for word wrapping.
    - `kind: "skills"`: rows rendered from `.agents/skills/*/SKILL.md` with optional `template`
      (`{{rows}}`, `{{count}}` placeholders), `limit`, `links`, `first_sentence`, `strip_cjk`.
    - `kind: "decisions"`: active ledger `active` + chunk archive `archive` paths and required
      `template` (`{{latest}}`, `{{count}}`, `{{first}}`, `{{last}}`, `{{chunks_label}}`,
      `{{active_label}}`, `{{active_link}}`, `{{index_link}}` placeholders).
  - `check` reports `TEMPLATE_DOC_DRIFT`/`TEMPLATE_DOC_MISSING`/`TEMPLATE_DOC_INVALID` read-only;
    `sync` plans/writes the rendered documents through the normal guard/transaction.
- Optional `inventory_lint` object enables strict hand-maintained doc inventory checks (default `profile: "off"`):
  - `structure`: `{file, section}` — tracked top-level paths from `git ls-files` must be named in the fenced tree under the section heading (`INVENTORY_STRUCTURE_MISSING`/`INVENTORY_STRUCTURE_OMITS`).
  - `directories`: list of `{readme, root, flat_sections, placeholders}` — README must list every rule file in `flat_sections` and every other child directory, and list no absent files in its fenced tree (`INVENTORY_README_MISSING`/`INVENTORY_OMITS_FILE`/`INVENTORY_OMITS_DIR`/`INVENTORY_ABSENT_FILE`).
  - Non-git/unreadable worktree reports `INVENTORY_UNAVAILABLE`.
- Optional `quota_lint` object enables strict quota caps parsed from a Markdown table (default `profile: "off"`):
  - `caps_file`/`caps_section` identify the Markdown table; row labels containing `role`, `mcp`, or `team` set caps.
  - `roles_dir`, `mcp_file` (schema 2), `teams_dir` + `teams_ignore` identify counted sources.
  - Findings: `QUOTA_CONFIG_MISSING`/`QUOTA_CONFIG_INVALID`/`QUOTA_ROLES_EXCEEDED`/`QUOTA_MCP_EXCEEDED`/`QUOTA_TEAM_MEMBERS_EXCEEDED`.
- Optional `budget_lint` object enables strict resident-context/document budgets and generated inventory (default `profile: "off"`):
  - `instructions`: `{file, max_total_bytes}` — validates JSON `instructions[]` entries exist and total bytes fit the cap (`BUDGET_INSTRUCTIONS_INVALID`/`MISSING`/`EXCEEDED`).
  - `files`: list of `{path, max_bytes}` file caps (`BUDGET_FILE_MISSING`/`EXCEEDED`).
  - `docs`: `{root, default_max_bytes, file_caps, prefix_caps}` Markdown caps (`BUDGET_DOC_EXCEEDED`).
  - `decisions`: `{active_max_bytes, chunk_max_bytes, chunk_max_entries}` canonical decision ledger/chunk archive caps, contiguity, index freshness and active-tail order (`BUDGET_ACTIVE_DECISIONS_EXCEEDED`/`BUDGET_CHUNK_*`/`BUDGET_DECISIONS_INDEX_*`/`BUDGET_ACTIVE_TAIL_ORDER`).
  - `inventory`: `{path, template, rules_dir, skills_dir}` renders the generated inventory from the template placeholders (`{{instructions_total}}`, `{{instruction_rows}}`, `{{rule_rows}}`, `{{skill_rows}}`, size/cap fields) during `sync` and reports `BUDGET_INVENTORY_MISSING`/`STALE`/`INVALID` on `check`.
- Optional `root_docs` object controls root-document ownership and size (ADR-0050; omitted keeps current behavior):
  - `markers`: logical roles `skills`/`memory`/`mcp` mapped to marker names (defaults `agents-skills`/`agents-memory`/`agents-mcp`); names match `[A-Za-z0-9][A-Za-z0-9_.-]*` and must be unique across roles.
  - `managed`: ordered unique subset of `["skills","memory","mcp"]` (default all); unmanaged markers are not rendered, appended, replaced, paired-checked, or drift-checked; `[]` disables root-document management.
  - `skills_summary`: `full` (default) or `compact` (skill table descriptions truncated to 80 characters plus `...`).
  - `max_bytes`: optional positive integer byte budget for each kit-managed root document; `check` reports `ROOT_DOC_BUDGET_EXCEEDED` when exceeded.

## `.agents/kit.lock` (schema 1)

Protocol record for pinned kit version and installed file hashes (full contract in [PROTOCOL.md](../PROTOCOL.md)):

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
    "selected": ["rules/common", "skills/repo-audit"],
    "files": {
      ".agents/rules/common/coding-style.md": {
        "sha256": "<pack baseline sha256>",
        "pack": "rules/common",
        "overridden": true
      },
      ".agents/skills/repo-audit/SKILL.md": {
        "sha256": "<64 hex>",
        "pack": "skills/repo-audit"
      }
    }
  }
}
```

Current behavior: `status`/`doctor` read it if present (`lock` summary/file count, `kit_lock_present`); `packs install` (non-dev mode) writes/updates the `packs` ledger (`selected`, per-file `{sha256, pack}` and `"overridden": true` for recorded local overrides) and records/refreshes `files` baselines for matching known kit template outputs (customized/unsafe/forbidden files stay unmanaged; existing/unknown entries preserved); `init`, `adopt` and `sync` do not write it; `upgrade --dry-run` reads it and reports `version_updates`/pack-baseline actions without writing; non-dev `upgrade` apply updates pack ledger baselines, mapped `lock.files` template baselines and `kit_version` via the durable transaction journal with rollback on caught IO/guard/interrupt failures and `recover --write` after process death (and `--write-rejects` writes only `.rej` sidecars, never lock); generic `lock.files` entries map to known running-kit template targets while unknown paths fail closed; dev mode must never modify it; multi-file applies are journaled under `.cache/agents-kit/transaction/` (see next section).

## `.cache/agents-kit/transaction/` (durable transaction journal)

Disposable repo-local runtime state used by `ApplyTransaction` for crash recovery (ADR-0043; normative contract in [PROTOCOL.md](../PROTOCOL.md)). It is never stored in `.agents/` and should be git-ignored (`.cache/agents-kit/` is already ignored in this repository; `init` ensures that ignore line is present in project `.gitignore`).

- `journal.json` (`schema: 1`): `transaction_id`, `state` (`active` or `committed`), ordered `entries[]` (`path`, `kind: missing|file|symlink|directory`; file entries add `backup`, `mode`, `sha256`, `size`; symlink entries add `link`) and `created_dirs[]`.
- `backup-N.bin`: original file bytes for file entries, fsynced before the manifest is published and before the first mutation.
- Active journals must be inspected/restored with `agents-kit recover` then `agents-kit recover --write`; corrupt manifests/backups fail closed with exit 2. Committed leftovers only need cleanup; orphan directories without a manifest block new write transactions until removed with `recover --write`. Recovery rejects VCS metadata paths (`.git/**`), protected local-only paths and valid project `forbidden_paths`. `check` and `workspace check` report `TRANSACTION_JOURNAL_PENDING`/`TRANSACTION_JOURNAL_INVALID` and never mutate files.

---
