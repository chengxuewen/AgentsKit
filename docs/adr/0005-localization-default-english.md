# ADR-0005: Localization — English Default, Simplified Chinese Switchable

- Status: Accepted (2026-12)
- Related: [PROTOCOL.md](../../PROTOCOL.md), [README.md](../../README.md)

## Context

AgentsKit targets an internal Chinese-speaking owner/team, but CLI tools and open documentation conventionally default to English for portability and unambiguous identifiers. The owner requested multilingual support with English as default and Chinese switchable.

## Decision

- Default UI and primary documentation language: **English (`en`)**.
- Supported secondary locale: **Simplified Chinese (`zh-CN`)**.
- CLI locale resolution: `--lang LOCALE` > `AGENTS_KIT_LANG` > `en`; unknown locale falls back to `en` with warning.
- CLI strings live in `agents_kit/i18n.py` catalog keyed by stable message ids; human messages localized, JSON keys/identifiers remain English.
- Documentation: primary files at root and `docs/` are English; Chinese mirrors live in `*.zh-CN.md` and `docs/zh-CN/`; every document begins with a language switcher.
- Project `.agents/targets.json` may declare optional `locale` for generated doc templates/seed packs (default `en`).

## Consequences

- All future user-facing strings must be added to both catalogs; no hard-coded prose in CLI paths.
- Docs changes must update both language mirrors in the same change.
- Additional locales can be added by extending the catalog and mirror folders with no protocol change.
