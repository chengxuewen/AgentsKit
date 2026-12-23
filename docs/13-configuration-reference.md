# 13 · Configuration Reference

English | [简体中文](zh-CN/13-configuration-reference.md)

> Reference for MCP catalog/config, generated outputs, targets and lock files. CLI behavior is in [12-cli-reference.md](12-cli-reference.md); normative contracts are in [PROTOCOL.md](../PROTOCOL.md).

## Built-in MCP Catalog

Catalog: [`packs/mcp/servers.json`](../packs/mcp/servers.json) schema 2 (no secrets, no machine paths). Four built-ins:

| Name | Kind / pin | Requires | Default (`default_enabled`) | Launch behavior |
|---|---|---|---|---|
| `local-codegraph` | npm `@colbymchenry/codegraph` `1.6.7`, args `serve --mcp` | `node` (and `npx`) | enabled | launcher runs `npx --yes @colbymchenry/codegraph@1.6.7 serve --mcp` (fetch allowed by default; offline: `npm exec --offline` preflight + `npx --offline --yes`) |
| `local-playwright` | npm `@playwright/mcp` `0.0.82` | `node`, `chromium` (Playwright browser) | disabled | launcher runs `npx --yes @playwright/mcp@0.0.82` (plus overridden args if any; fetch allowed by default/offline `--offline`) |
| `local-serena` | pixi env `serena`, task `mcp-serena` `2.1.0` | `pixi` | enabled | launcher runs `pixi run -e serena mcp-serena` (fetch allowed by default; offline: `pixi run --as-is`) |
| `local-mcap` | kind `project`, provider `MediaServo` | `python3` + project provider (or explicit `command`) | disabled | launcher runs `python3 <provider>`; default candidates `scripts/agents/mcp-mcap.py` and `3rdparty/MediaServo/scripts/agents/mcp-mcap.py` |

Notes:

- The launcher is a thin dispatcher (not a gateway). Pinned npm/pixi built-ins may fetch/install on launch by default for out-of-box use; disable with top-level or per-server `allow_fetch: false` in `.agents/mcp.json`/`.agents/mcp.local.json` or `AGENTS_KIT_MCP_OFFLINE=1`, which preflights local npm cache offline and uses `npx --offline --yes`/`pixi run --as-is`, failing clearly without network when missing. `mcp list`/`mcp status` / doctor expose fetch mode (`fetch=allowed|disabled` / `mcp_fetch`) without downloading; explicit `command`/`args` overrides remain user-owned.
- The launcher has a cross-platform Python core (`mcp-launch.py`) plus thin POSIX `.sh` and Windows `.cmd` wrappers. POSIX uses `exec` (stdio inherited); Windows uses `subprocess` with inherited stdio and `cmd /c` for `.cmd`/`.bat` commands. `mcp list`/`doctor` accept the local Python executable on Windows.
- `local-mcap` provider code is project-owned; AgentsKit never vendors MediaServo code. If enabled without a provider file and without an explicit `command`, `check` reports `MCP_PROVIDER_MISSING` (exit 1) and the launcher exits 2 with a clear error.
- `mcp list`/`doctor` probe availability without installing or downloading: node executable, `pixi`, Chromium/Playwright browser locations, `python3`, provider file; output includes fetch mode (`allow_fetch`/`mcp_fetch`).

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

`.opencode/opencode.json` when creating a new base (`mcp` only, existing non-`mcp` keys are preserved on update; existing `stdio` style is preserved instead of `local`):

```json
{
  "$schema": "https://opencode.ai/config.json",
  "$comment": "Generated by agents-kit; do not hand-edit.",
  "mcp": {
    "local-codegraph": {
      "type": "local",
      "enabled": true,
      "command": ["scripts/agents/mcp-launch.sh", "local-codegraph"]
    },
    "local-serena": {
      "type": "local",
      "enabled": true,
      "command": ["scripts/agents/mcp-launch.sh", "local-serena"]
    }
  }
}
```

Generated custom/override examples:

```json
{
  "mcpServers": {
    "custom-stdio": {"type": "stdio", "command": "my-mcp", "args": ["--serve"], "env": {"LOG_LEVEL": "info"}},
    "qt-docs": {"type": "remote", "url": "https://qt-docs-mcp.qt.io/mcp"}
  }
}
```

Opencode equivalent entries use `command` as an argv array for stdio/local entries, `environment` instead of `env`, and `{"type": "remote", "enabled": true, "url": "..."}` for remote entries. On Windows the default generated entries use `cmd /c scripts\agents\mcp-launch.cmd <name>` in both `.mcp.json` and opencode `mcp` instead of the `.sh` wrapper; `sync`/`check` resolve the wrapper for the current OS (so run `sync` after switching platforms in a shared checkout).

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

Disposable repo-local runtime state used by `ApplyTransaction` for crash recovery (ADR-0043; normative contract in [PROTOCOL.md](../PROTOCOL.md)). It is never stored in `.agents/` and should be git-ignored (`.cache/agents-kit/` is already ignored in this repository; `init --memory` adds that ignore line).

- `journal.json` (`schema: 1`): `transaction_id`, `state` (`active` or `committed`), ordered `entries[]` (`path`, `kind: missing|file|symlink|directory`; file entries add `backup`, `mode`, `sha256`, `size`; symlink entries add `link`) and `created_dirs[]`.
- `backup-N.bin`: original file bytes for file entries, fsynced before the manifest is published and before the first mutation.
- Active journals must be inspected/restored with `agents-kit recover` then `agents-kit recover --write`; corrupt manifests/backups fail closed with exit 2. Committed leftovers only need cleanup; orphan directories without a manifest are removed only with `recover --write`. `check` and `workspace check` report `TRANSACTION_JOURNAL_PENDING`/`TRANSACTION_JOURNAL_INVALID` and never mutate files.

---
