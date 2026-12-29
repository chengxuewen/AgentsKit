---
name: adjudication-walkthrough
description: "Use when multiple design, governance or process choices need explicit owner adjudication one decision at a time before implementation. One adjudication per message, plain text, seven-part template with paired pros/cons, sources, impact, recommendation, community/long-term lenses, landed rulings and closure protocol."
---

# Adjudication Walkthrough — One-at-a-Time Adjudication Protocol

One adjudication per message. Plain text only. Seven-part template. Plain language.

## Trigger Conditions (user phrases)

- Chinese: "裁决逐项过" / "一个个来" / "不要一起列出" / "每项列出细节，方案和对应优缺点、来源、影响、推荐，说人话"
- English: "walk the options one by one", "decide between options", "go through the decision points"
- A plan document contains multiple adjudication points and the user asks to walk them
- Any multi-option design walkthrough where the user asks for one-by-one presentation

## Hard Rules

- **ONE at a time**: one message presents exactly one adjudication. The next one starts only after the user replies ("A" / "pick X" / other opinion). NEVER list several adjudications in one message — not even two.
- **Plain text**: the interactive question tool is FORBIDDEN for this protocol — its JSON escaping mangles option formatting (the `\r`-injection / format-error incident, three times). Present each adjudication as plain text ending with `Reply: Adjudication N -- A / B / C`.
- **Seven-part template**: every adjudication carries all seven sections; missing any means rework:
  - Details: what exactly is being decided (2–3 sentences, state the boundary)
  - Options with pros/cons: each option gets its own subsection (A/B/C); pros and cons appear in pairs; never hide one side's weakness
  - Sources: official docs / repo anchors (file:line) / verified assets — every claim has provenance
  - Impact: what changes for code / docs / users if chosen
  - Recommendation: an explicit stand + one-line reason; if there is no room for debate, say "no-contest"
  - Plain language: no jargon pileup; every paragraph must survive being read aloud to a colleague outside the CMake/compiler domain. Analogies allowed, jargon stacking forbidden.
- **Follow-ups are part of the protocol, not scope creep**: when the user asks "说人话" / "in plain language", re-present THE SAME adjudication with analogies, no new options; the community-comparison and long-term lenses are no longer follow-ups but ALWAYS-ON content (see decision-lenses: every adjudication carries community practice with an evidence-caliber column — live web research is mandatory whenever web search is available per decision-lenses — the long-term account, and the explicit stand by default); when the user asks for the long-term account ("长远考虑", "最合理优雅方案?"), that phrase deepens the always-on lens rather than adding it. Each follow-up is one message, still one adjudication.
- **Recyclability follow-up closes the loop honestly**: when the user asks "还有其他可裁决吗" / "any other adjudicable items?", screen the remaining candidate set for real discretion — present any genuinely missed items as new adjudications, fix no-contest leftovers immediately, confirm deferred items with their unlock conditions, and say plainly when the queue is exhausted. Inventing items to keep the protocol alive is forbidden.
- **A ruling can be challenged and amended without restarting**: the user rejecting the recommendation or proposing amendments ("A, 但是...") is a sub-evaluation of the SAME adjudication — integrate the amendment, rename the option (A-prime, A-double-prime) rather than silently re-labeling, and re-present the amended option once. When a presented argument is factually wrong (a claimed consumer turns out not to exist), say so plainly and correct the record before re-ruling — sunk-cost arguments from the presenter are not evidence.

## Output Template

```text
# Adjudication N / total: <title>

## Details
<what is being decided, where the boundary is>

## Options with Pros/Cons

**A. <option name>**
- Pros: ...
- Cons: ...

**B. <option name>**
...

## Sources
- <official docs / repo anchor file:line / live-web URL+date+snippet-vs-page / verified asset>

## Impact
<concrete changes per party if chosen>

## Recommendation
**<option>**. <one-line reason>.

Reply: Adjudication N -- A / B / C (or state your own take)
```

## Queue Discipline

- **Census first**: before the first adjudication, census the topic surface first (file tree, line counts, skeletons, dead-reference scans) and show the queue map BEFORE adjudication 1: what will be walked, in what order, and each item's unlock/deferral condition.
- **Screen for real discretion**: each queued item gets an honest verdict — no-discretion (mechanical fix; present as no-contest and fix immediately), deferred (has an unlock condition; register in the backlog, do not adjudicate now), or real (adjudicate). Never pad the queue with fake choices; when the queue runs out, say so.
- **Number-map ripple**: after any renumbering/re-zoning decision, sweep every consumer of the old literals (tables, worked-example bytes, grep patterns, gate regexes) in the same change — present the ripple as no-contest follow-ups, not new adjudications.

## Per-Ruling Landing Discipline

- **Mint or note**: after each A/B/C verdict, decide explicitly whether it mints a D-entry (new architecture principle, spec patch, or override of a prior ruling) or lands as a document annotation only (mechanical application of already-minted rulings). Say which. Spec-level semantic patches to a frozen contract surface always mint.
- **Sync chain**: every minted ruling lands in the same exchange: decisions.md entry -> digest/status sync -> all affected docs -> gate green. A ruling that stays unlanded is a hole, not a decision.
- **Evidence caliber is declared**: every community comparison carries provenance — in-repo first-hand (docs/reference/...), live-web first-hand (URL + date + snippet-vs-full-page), or model knowledge. Live web research is mandatory for the community lens whenever web search is available; model knowledge is only the fallback when search is actually unavailable, disclosed once per session and labelled per row.
- **Commit batch**: uncommitted rulings accumulate in one tree; commit per coherent batch (C3 one-fact-per-commit) at natural boundaries, not after every verdict.

## Closure Protocol

After all adjudications are walked:

- **Summary table**: one table with all N adjudications (# / decision / one-line key note).
- **Write-back**: record the results in the plan document's adjudication section (or a D-entry), dated, marked "user-adjudicated one by one".
- **Open items**: any adjudication the user skipped or deferred is listed EXPLICITLY — never silently swallowed.
- **Session closure**: when the queue is exhausted, state it plainly (real-discretion items done; what remains is deferred with unlock conditions or registered in the backlog), land the final commit, and do not invent further adjudications to keep the protocol alive.

## Relations to Other Skills

- `think-before-act` governs WHETHER to ask before acting (the decision gate) — this skill governs the PRESENTATION protocol once asking is warranted. They stack: gate triggers, this protocol presents.
- `lesson-review`: if the user corrects format or method during a walkthrough, file the PIT/rule afterward per `lesson-review`.
- `skill-router`: routes explicit how-do-I-decide questions here (the Adjudication row).

## Anti-Patterns (forbidden)

| Anti-pattern | Correct behavior |
|---|---|
| Listing 3+ adjudications in one message | One at a time; wait for the reply |
| Presenting adjudications via the question tool | Plain text plus `Reply: Adjudication N -- A / B / C` |
| Pros/cons only for the recommended option | Every option gets paired pros AND cons; cons are not hidden |
| Jargon pileup ("semantically isomorphic to") | Plain language: "the name says RUST but serves node -- that is technical debt" |
| Adjudication results not written back | Closure protocol: summary table + plan/D-entry write-back |
| Follow-up questions treated as new adjudications or scope creep | Rule 5: same adjudication re-presented with the requested depth |
| User amendments silently relabeled as a fresh A | Rule 6: rename A-prime, integrate the amendment, re-present once |
| Inflating the queue with fake choices to keep the session alive | Queue discipline 2: honest screen — no-discretion items get fixed, deferred items get registered, real items get adjudicated; say when the queue is empty |
| Community tables skipping available web search or citing from memory without a caliber column | Landing discipline 3: run live web research when available; row cites URL/date/snippet-vs-page; model knowledge only if search unavailable |
| Renumbering rulings that leave old literals half-swept | Queue discipline 3: ripple sweep of every consumer in the same change |
| Rulings left unlanded ("we will write it down later") | Mint-or-note decided aloud; sync chain green in the same exchange |
