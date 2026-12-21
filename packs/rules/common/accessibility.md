# Accessibility (common)

Target WCAG 2.2 AA unless the project specifies a stricter standard. Automated checks are a smoke test; manual keyboard and assistive-technology checks are required for user-facing flows.

## Interface Checklist

- [ ] Semantic HTML: landmarks, heading hierarchy, lists/tables, buttons vs links, labels tied to inputs.
- [ ] Keyboard: all interactive controls reachable in logical order; visible focus; no traps; dialogs/modals manage/restore focus.
- [ ] Names/roles/states: controls have accessible names; async status/errors announced (live regions); images have meaningful alt text or are marked decorative.
- [ ] Visual: sufficient contrast, not color alone, zoom/reflow at 200-400%, readable text spacing, target sizes, reduced-motion support.
- [ ] Forms: errors identified in text, associated with fields, preserve input and suggest fixes.
- [ ] Motion/media: avoid autoplay/parallax hazards; respect `prefers-reduced-motion`; captions/transcripts where needed.

## Verification

Use lint rules/axe-core/pa11y/Playwright where available, then perform a keyboard-only pass and a screen-reader spot check; verify responsive/zoom/mobile states in a real browser. Record route, viewport, tool/command and remaining manual gaps.

## Non-UI Content

Accessible documents/diagrams need real headings, alt text/descriptions and readable contrast too. Treat accessibility findings as real defects and prioritize by user impact.
