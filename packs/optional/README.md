# Optional Preset Packs

Optional packs contain specialized, heavy or third-party-informed presets that are **not part of the default core** and are excluded from `packs/index.json` and `packs/profiles/*.json` until explicitly reviewed and promoted.

Examples of future optional packs:
- security deep-dive (differential review, supply-chain risk audit, property/mutation testing, threat modeling)
- UI/design/taste (design systems, visual QA, brand guidelines)
- Office/document formats (pdf/docx/pptx/xlsx)
- spec/tool-specific workflows (OpenSpec, architecture diagram tools)
- domain/vendor packs (Xmake, Qt, NocoBase, industrial reference packs, data/mobile/ML)

## Layout

```text
packs/optional/<pack-name>/
  README.md          # required: purpose, source/provenance, license, compatibility, risks
  pack.json          # recommended: machine-readable metadata (see below)
  skills/<name>/SKILL.md
  agents/<role>.md
  teams/<team>.md
  rules/<domain>/*.md
```

Use `packs/optional/_template/` as a starting skeleton. Do not edit files inside `_template` for real content.

## Policy

1. **Not default**: default `index.json`, profiles, tests and future `init`/`sync` materialization must not include optional packs unless the user explicitly selects them (or a later ADR promotes a pack into the built-in core).
2. **Provenance and license**: record upstream URL, commit/version, author and license in the pack `README.md`/`pack.json`. Do not import material with unclear or incompatible licensing; preserve attribution/notices (for example CC BY-SA or per-folder Apache notices). Prefer original summaries over verbatim copies.
3. **Security review**: inspect every skill/script/prompt before inclusion. No secrets, hidden instructions, auto-install/network behavior, destructive defaults or untrusted code execution. Scripts are allowed only when necessary, deterministic where possible, documented and covered by tests; default optional packs should remain Markdown/JSON unless reviewed.
4. **Quality**: skill frontmatter (`name`, `description`), trigger-rich descriptions, concise bodies, valid role/team references, read-only tool boundaries, token/description budget awareness. Add pack-specific tests when a pack is promoted or contains scripts.
5. **Isolation**: optional pack IDs use an `optional/<pack>/...` namespace when indexed later; they never collide with core IDs. Keep dependencies on core skills/roles explicit in the pack README.
6. **Promotion**: a pack moves to core only after explicit review, license/security sign-off, complete tests and a documented decision.

## Minimal metadata (`pack.json` template)

```json
{
  "schema": 1,
  "name": "<pack-name>",
  "description": "What it provides and when to use it.",
  "version": "0.1.0",
  "source": {"type": "original|adapted|copied", "url": "", "revision": "", "license": "MIT|Apache-2.0|CC-BY-SA-4.0|other", "notes": ""},
  "requires": ["rules/common"],
  "reviewed": {"status": "draft|reviewed", "security": false, "license": false, "date": ""}
}
```

## License

Optional packs must carry explicit per-pack license metadata and any required NOTICE/attribution files. AgentsKit's own license status does not override upstream licenses; do not copy third-party text/scripts without compatible terms.

No optional pack content is bundled in this phase; this namespace is preparatory and excluded from default counts/profiles.
