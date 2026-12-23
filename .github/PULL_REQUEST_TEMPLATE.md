## Summary

What problem does this change solve, and what is the scope?

## Checklist

- [ ] One logical change; tests added/updated for behavior and edge cases
- [ ] Python 3.8+ stdlib-only and cross-platform assumptions checked
- [ ] Public contract/docs updated in English and `zh-CN` mirrors (PROTOCOL/ADR/CLI/config/recipes as applicable)
- [ ] Generated/self-hosted files refreshed through kit commands (never hand-edited)
- [ ] No secrets, `.agents/mcp.local.json`, build artifacts, or caches committed

## Verification

Commands run and actual results:

```text
./scripts/verify.sh
python3 scripts/check-doc-links.py
```

## Risks / Follow-ups

Deferred work, compatibility notes, or rollout/rollback considerations.
