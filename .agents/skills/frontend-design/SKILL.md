---
name: frontend-design
description: "Use before creating or restyling user interfaces, landing pages, dashboards or components. Establishes a deliberate visual direction, design tokens, typography, layout, states and accessibility instead of falling back to generic template defaults."
---

# Frontend Design

Create interfaces with an intentional, coherent visual direction that fits the product and users.

## Process

1. **Understand context**: audience, domain, brand constraints, existing design system/components and key user tasks. Inspect existing styles before inventing new ones.
2. **Choose a direction**: describe 3-5 adjectives/principles and explicitly name what to avoid. Avoid generic template defaults (default fonts, purple gradients, identical cards, excessive glassmorphism) unless the brand requires them.
3. **Define tokens**: color roles (surface levels, text, accent, semantic status) with contrast checks; spacing scale; radius; shadows; typography scale/line heights/font fallbacks. Prefer CSS custom properties/theme tokens.
4. **Layout and hierarchy**: establish information hierarchy, responsive breakpoints, max widths, grid/spacing and dense-vs-airy rhythm appropriate to the domain.
5. **Components and states**: specify default, hover, focus-visible, active, disabled, loading, empty, error and success states; ensure keyboard/focus order and ARIA/labels.
6. **Motion and media**: use transform/opacity animations, respect `prefers-reduced-motion`, optimize fonts/images; avoid layout thrash.
7. **Implement and verify**: build components with semantic HTML, reusable tokens and consistent naming; verify in a real browser (`browser-testing`), including responsive, keyboard, contrast and console cleanliness.

## Deliverable

A concise design brief (direction/anti-patterns, tokens, type scale, spacing/layout, component states, accessibility notes) plus implemented code and browser evidence. Ask for confirmation before making major visual/brand choices.
