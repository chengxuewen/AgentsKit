---
name: prototype
description: "Use when a design question needs a runnable throwaway answer: sanity-check a state/logic model, API/data shape, or explore what a UI should look like with several radically different variants. Produces a single shareable HTML logic demo or switchable UI variants, then captures the validated decision."
---

# Prototype

A prototype is **throwaway code that answers a question**. The question decides the shape; skip production polish, tests and abstraction.

## Pick a Branch

- **"Does this logic/state model feel right?"** -> **Logic prototype**: a single self-contained HTML file (shareable demo) that lets anyone drive the state model by clicking buttons.
- **"What should this look like?"** -> **UI prototype**: several radically different UI variants on a single route, switchable from a floating bottom bar.
- If genuinely ambiguous and the user is unreachable, default to whichever matches surrounding code (backend module -> logic; page/component -> UI) and state the assumption at the top.

## Rules for Both

1. **Throwaway from day one and clearly marked as such.** Locate near the real code/route it prototypes for, with an obvious prototype name; obey existing routing conventions and don't invent a new top-level structure.
2. **Trivial to run.** UI prototype starts from one project command; logic demo is one HTML file opened by double-click. No thinking required.
3. **No persistence by default.** State in memory; if persistence is the question, use a scratch DB or file clearly marked "PROTOTYPE, wipe me".
4. **Skip polish/tests/error-handling** beyond what makes it runnable; keep question-focused.
5. **Surface state**: after every action (logic) or variant switch (UI), render/print full relevant state so changes are visible.
6. **Capture answer and prototype**: fold validated decision into real code, then preserve the prototype as a primary source on a throwaway branch (or clearly marked debug location) out of main; record the question + verdict, and point implementation/issue notes at it. Main keeps only the validated decision.

## Logic Prototype Branch

- State the question/state model in a visible intro paragraph at the top (not just a code comment).
- Isolate logic in one pure `<script>` module (reducer `(state, action) => state`, state machine, pure functions, or small class with clear methods), no DOM/document/button handlers reaching inside; the page calls into it one way. Pick shape by the question.
- One plain HTML/CSS/JS file, no framework/bundler/server, everything inline; write labels in domain language for non-developers.
- Layout: title + one-line question; current state panel (labelled fields, not raw JSON, re-rendered after every click, call out what changed where useful); free-play buttons (one per action, always available); guided walkthrough scenario tabs (short plain-language description + ordered real buttons, reset to known initial state each start).
- Use scenarios that expose awkward cases: happy path, tricky edge case, attempt at illegal action. Clean typography, generous spacing, restrained accent; no animations/gimmicks competing with state.
- Anti-patterns: tests, real DB wiring, generalizing for "later", blurring pure logic with DOM, framework/dev server, shipping HTML shell to production.

## UI Prototype Branch

- Prefer **sub-shape A: adjustment to an existing page**: variants render on the same route gated by `?variant=A|B|C`, keeping existing data fetching/params/auth; only the rendering swaps. Mount inside the host page when prototyping a section/card/flow step.
- Use **sub-shape B: new throwaway route** only when no existing page can host it; follow project routing, include `prototype` in path/name, same `?variant=` pattern.
- Default to **3 variants** (cap 5); write one-line plan/location comment. Variants must be **structurally different** (layout, information hierarchy, primary affordance), not color/copy tweaks; share a header maybe but not layout; do not wire real mutations (use stubs/read-only).
- Each variant: clear exported component name (`VariantA/B/C`), respects page purpose/data and existing component/styling system.
- Switcher: one shared floating bottom-center bar with left/right arrows, current variant label (key + name), URL `?variant=` update so shareable/reload-stable, keyboard left/right arrows (ignore when input/textarea/contenteditable focused), visually distinct from page, hidden in production builds (`NODE_ENV !== 'production'` or equivalent).
- After a winner is chosen, fold it into real code, drop losing variants/switcher from main, preserve full variant set on throwaway branch.

## Guardrails

- Protect secrets/local data; prototypes can include realistic fixtures, not real credentials/PII.
- Before building, check whether `frontend-design` exploration/design-review criteria apply for UI; prototypes are exploration, not final anti-template delivery.
- If the question is answered without code, don't build a prototype. If multiple questions arise, separate prototypes rather than generalizing one.
