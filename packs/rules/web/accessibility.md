---
paths:
  - "**/*.html"
  - "**/*.css"
  - "**/*.scss"
  - "**/*.ts"
  - "**/*.tsx"
  - "**/*.js"
  - "**/*.jsx"
  - "**/*.vue"
  - "**/*.svelte"
---
# Web Accessibility Rules

> This file extends [common/accessibility.md](../common/accessibility.md) with web/frontend-specific content.

## Semantics First

- Use native elements: `<button>` for actions, `<a href>` for navigation, `<label>` for inputs, `<dialog>` or accessible modal patterns, real headings in order.
- Do not attach click handlers to non-interactive elements unless you add keyboard handling and roles (prefer native).
- Use landmarks (`header`, `nav`, `main`, `aside`, `footer`) and a sensible tab order; add a skip link for long pages.

## Focus and State

- Provide strong `:focus-visible` styles; never remove outlines without a replacement.
- Manage focus when opening/closing dialogs/menus/routes; return focus to the trigger; avoid focus traps outside modals.
- Announce async updates, validation errors and toasts via appropriate live regions; avoid over-announcing.

## Visual and Responsive

- Check text/UI contrast in both themes; do not rely on color alone; ensure zoom/reflow at 200-400% and mobile viewports.
- Respect `prefers-reduced-motion`; avoid autoplay video/parallax; use CSS transforms/opacity for animation.
- Ensure touch targets are large enough and layouts remain usable at 320px width and large text sizes.

## Forms and Media

- Associate every input with a label/hint/error; mark required fields and errors in text; keep user input on validation failure.
- Provide alt text for meaningful images, empty alt for decorative images, captions/transcripts for media, and accessible names for icon-only buttons.

## Verification

Run project lint/a11y tools (eslint-plugin-jsx-a11y, axe-core, pa11y, Playwright checks) and manually verify keyboard-only navigation, screen-reader labels/landmarks, zoom/mobile and reduced motion in a real browser.
