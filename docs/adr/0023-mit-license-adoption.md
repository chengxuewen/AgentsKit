# ADR-0023: MIT License Adoption (Personal Copyright)

- Status: Accepted (2026-12-21, owner decision)
- Related: [ADR-0021](0021-post-review-hardening.md), [LICENSE](../../LICENSE), [packs/NOTICE.md](../../packs/NOTICE.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

The repository had no root `LICENSE`; `pyproject.toml`/`setup.py` declared `UNLICENSED`, and README/MANUAL/ADR-0021 recorded the license choice as owner-pending. The owner has now selected a personal MIT license for the project.

## Decision

1. Add root `LICENSE` with the standard MIT License text, copyright `(c) 2026 chengxuewen`.
2. Update package metadata (`pyproject.toml`, `setup.py`) to `MIT` and add the OSI MIT classifier; include `LICENSE` in package build files.
3. Update README/MANUAL license sections and ADR/memory records to state MIT; keep `packs/NOTICE.md` third-party provenance/attribution intact and add the AgentsKit MIT statement there.
4. Preserve upstream MIT/Apache/CC-BY-SA attribution obligations for third-party-inspired preset content; do not add CC-BY-SA content to the default core without explicit review.

## Consequences

- The project is open source under the MIT License; redistribution must retain the copyright and permission notice.
- Third-party preset sources remain under their respective licenses as recorded in `packs/NOTICE.md`.
- No runtime dependency, CLI/protocol schema or owner-pending license item remains.
