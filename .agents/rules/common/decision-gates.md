# Decision Gates

Stop and ask before making choices that are expensive to reverse or not specified by the request.

## Ask Before

- Architecture or protocol changes, new modules/services, directory restructures
- Adding/removing dependencies, changing build/CI infrastructure, changing licenses
- Naming conventions for public APIs, identifiers, files or generated artifacts
- Visual/design defaults (colors, typography, layout values), user-facing copy or product behavior
- Default/fallback values, limits, timeouts, retry policies and security settings
- Creating or deleting files outside the requested scope; destructive commands or external side effects

## Safe to Proceed

- Following existing project conventions and confirmed patterns
- Adding tests/checks that match existing structure and requested behavior
- Fixing a verified bug inside the requested scope with a regression test
- Mechanical updates required by a change you are already implementing (imports, generated docs from source, etc.)

## How to Ask

Present 2-3 concrete options with trade-offs and a recommendation, or state the single decision needed; wait for explicit confirmation. When in doubt, ask early — a short question is cheaper than a large rollback.
