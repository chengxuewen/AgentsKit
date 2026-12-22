---
name: doubt-driven-development
description: "Use for high-stakes, unfamiliar, security-sensitive or hard-to-reverse decisions where a confident answer is cheaper to verify now than debug later. Applies an adversarial fresh-context review loop (claim, extract, doubt, reconcile, stop) before committing to the approach."
---

# Doubt-Driven Development

Treat your own confident conclusions as hypotheses to attack before irreversible work.

## Loop

1. **CLAIM**: state the decision/claim precisely, including assumptions, scope and success criteria.
2. **EXTRACT**: isolate the evidence and constraints (code paths, docs, benchmarks, user requirements) that the claim depends on. Remove narrative bias.
3. **DOUBT**: adopt a skeptical fresh-context reviewer stance (or dispatch a read-only `code-reviewer`/`architect` with only the claim and evidence):
   - What would make this wrong? What failure modes, edge cases or hidden coupling exist?
   - What simpler alternative or safer rollback exists?
   - Which facts are assumed rather than verified?
   - What would a malicious/buggy input or concurrent change do?
4. **RECONCILE**: test the strongest objections with the cheapest checks (focused tests, reproduction, docs lookup, prototype, dry run). Update the claim or choose an alternative. Record unresolved uncertainty.
5. **STOP**: proceed only when evidence supports the decision or the owner explicitly accepts residual risk. Document the decision and follow-up checks.

## Step-Back Trigger

When patches/fixes keep stacking (repeated fixes, workarounds, compatibility shims, a new path built beside an old one), stop and reassess before continuing. Restate the goal and ask: with what we know now, would we build it this way starting fresh? If no, explain in a few lines where it is drifting, the cleaner alternative and your recommendation, and let the user decide. If yes, proceed with confidence; do not second-guess every step.

## When to Use

Production-impacting changes, security/auth/permissions, data migrations, public contracts, concurrency/performance claims, unfamiliar code, and whenever "it looks obviously correct" without direct evidence.

Do not turn trivial reversible edits into ceremony; use judgment and keep the loop lightweight.
