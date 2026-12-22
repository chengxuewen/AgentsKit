---
name: frontend-design
description: "Use before creating or restyling user interfaces, landing pages, dashboards or components (frontend UI engineering, anti-AI-template design). Runs a double-diamond-inspired explore/define/deliver loop with divergent style directions, reusable component systems, tokens, independent screenshot-only scored review and subtractive polish with purposeful imagery/motion."
---

# Frontend UI Engineering: Anti-Template Visual Design

Models predict common, safe token choices, which produces homogenized "AI-looking" UI. Produce distinctive, product-fit interfaces by guiding exploration, independent screenshot review and subtractive delivery. **The human owns design direction and taste; AI explores options and implements quickly.**

## Why Default UI Fails

Treat model defaults as bias, not a design brief. Common AI-generated tells include purple/blue gradient heroes, glowing blobs/orbs, centered generic hero + CTA, uniform rounded card grids, uniform radii/spacing/shadows, stock icon+text rows, default system fonts, random glassmorphism, emoji decoration and dashboard-by-numbers layouts. Use them only when the product/brand explicitly calls for them.

## Stage 1 — Explore (Diverge)

1. **Understand context and inventory**: clarify audience, domain, brand constraints, key user tasks and existing design system/UI library. Inventory reusable primitives, layout patterns, tokens and styles before inventing new ones.
2. **Set explicit style constraints**: 3-5 adjectives/principles, what to avoid, references/moodboard (links or local assets), light/dark intent, density, motion limits, content tone and accessibility constraints. Treat references/examples as evidence of intent and taste, not templates to lightly reword; infer the principle, then create original composition.
3. **Diverge 3 distinct style territories** (not small variations of one template): for each describe palette/material, typography pairing, composition/grid, signature memorable element, imagery/motion approach and trade-offs. For throwaway UI exploration use `prototype` (radically different switchable variants); otherwise render quick hero/key-screen variations or a reference board.
4. **Human chooses direction**: present the territories with a recommendation and trade-offs; stop for human/owner approval on major brand or visual choices. Do not silently pick the safest default.

## Stage 2 — Define and Review (Converge)

1. **Define the system**: color roles (surface levels, text, accent, semantic status) with contrast checks; spacing scale; radius; shadows; typography scale/line heights/font fallbacks; map tokens to the existing component library where possible.
2. **Layout and composition**: establish information hierarchy, responsive breakpoints, max widths, grid/spacing and dense-vs-airy rhythm. Compose pages (navigation, forms, tables, cards, dialogs, empty/loading/error states), not isolated widgets.
3. **Build reusable components**: semantic, composable components with consistent naming; default, hover, focus-visible, active, disabled, loading, empty, error and success states; keyboard/focus order, labels/ARIA and accessible semantics. Avoid one-off wrappers and duplicated styling.
4. **Capture real screenshots**: use `browser-testing` to render and capture desktop/mobile full-page screenshots plus key interaction states; do not evaluate design from code/DOM alone.
5. **Run independent screenshot-only review**: use a fresh reviewer (`design-reviewer`) that receives only the product brief, screenshots and rubric — not implementation code or author rationale. Score 1-5 for hierarchy/focus, composition/responsive rhythm, typography/spacing, color/material/depth, product-specificity/anti-template and purposeful imagery/motion; return concrete top fixes. For a solo session, reset context and re-open only the brief + screenshots.
6. **Iterate with scores**: apply highest-impact fixes, re-screenshot and re-score. Pass when average score >= 4.0 with no dimension <= 2; stop and escalate if score stagnates across two rounds or after three review rounds. Record score history and evidence.

## Stage 3 — Deliver (Subtract and Polish)

1. **Subtract**: remove redundant borders, cards, icons, colors, effects and copy; every element must earn its place through hierarchy, interaction or emotion. Prefer stronger spacing/typography over extra containers.
2. **Add only purposeful richness**: product-specific imagery/illustration/3D, data visualization, editorial typography, texture/atmosphere and motion that clarify flow or create emotional resonance. Prefer transform/opacity animations, respect `prefers-reduced-motion`, optimize fonts/images and avoid layout thrash.
3. **Remove AI tells**: re-check the default-bias list; replace generic gradients/glass/glow, uniform geometry and stock patterns with deliberate choices from the chosen direction.
4. **Verify and deliver**: run `browser-testing` (responsive, keyboard/focus, contrast, console/network, screenshots), `accessibility-engineering` and performance checks. Deliver the brief (direction/anti-patterns, tokens/type scale, spacing/layout, component/state inventory), implemented code, before/after screenshots, review scores and residual gaps. Human gives final taste/direction approval.
