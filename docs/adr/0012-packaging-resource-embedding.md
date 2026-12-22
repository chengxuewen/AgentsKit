# ADR-0012: Top-Level Pack/Template Authoring Source with Build-Time Embedded Resources

- Status: Accepted (2026-12-21, user-adjudicated one by one; amended by ADR-0029/ADR-0030)
- Related: [docs/adr/0010-launcher-catalog-snapshot-separation.md](0010-launcher-catalog-snapshot-separation.md), [PROTOCOL.md](../../PROTOCOL.md), [.agents/memorys/decisions.md](../../.agents/memorys/decisions.md)

## Context

Runtime code currently resolves `packs/` and `templates/` via `kit_root()` (`agents_kit/mcp.py:42-50`), which assumes the repository checkout root. `scripts/build_release.py` packages only `agents_kit/`, and `pyproject.toml` has no package-data configuration, so standalone wheel/pyz/uvx installs cannot load the MCP catalog or launcher templates. Moving all assets inside the package would be clean for packaging but forces broad repository/documentation churn; staying checkout-only would negate the distribution roadmap.

## Decision

Adopt **keep top-level `packs/` and `templates/` as the single authoring source; embed copies as package resources at build time; use a unified runtime resource layer**:

1. Keep `packs/` and `templates/` at repository top level as canonical authoring/editing locations and retain existing documentation paths.
2. Add `agents_kit/resources.py` with deterministic resolution priority: explicit environment override (for tests/offline), installed package resources (e.g. `agents_kit/_assets/...` via stdlib resource APIs compatible with Python 3.8), then checkout-root fallback for editable/source runs.
3. `pyproject.toml`/`scripts/build_release.py` copy/embed `packs/` and `templates/` into the package namespace at build time so wheel, zipapp/pyz and `uvx` artifacts are self-contained.
4. Add tests that (a) packaged artifact runs `status`/`mcp list`/`init`/`sync`/`check` outside any checkout, and (b) embedded package assets stay byte-identical to the top-level authoring source (drift test in CI).

Implementation and tests are tracked in the accepted v0.2 hardening batch; current checkout-relative loading remains until landed.

## Consequences

- No repository layout churn; checkout/submodule workflows keep working; installed/resolvable distributions become viable.
- Build logic and an asset parity/drift test are mandatory to prevent package copies from diverging from top-level sources.
- Python 3.8 resource API limitations must be handled (e.g. `pkgutil.get_data`/`importlib.resources` compatibility wrapper) and tested on 3.8/3.12.

## Implementation update (2026-12-21)

Implemented: `agents_kit/resources.py` (env `AGENTS_KIT_ASSETS` → package `_assets` → checkout fallback); `mcp.py`/`init.py` use it for catalog/templates/default targets; `scripts/build_release.py` and `setup.py` embed `packs/` + `templates/` as `agents_kit/_assets`; `tests/test_packaging.py` verifies byte parity, self-contained `.pyz`/wheel behavior outside checkout, `.python-version`/wrapper checks and `dev install-cache`. `AGENTS_KIT_PYTHON`/`.python-version` anchor dev interpretation. Public release feed upload and `upgrade` remain future work.
