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
> This file extends [common/patterns.md](../common/patterns.md) with web-specific design-quality guidance.

# Web Design Quality Standards

## Anti-Template Policy

Do not ship generic template-looking UI. Frontend output should look intentional, opinionated, and specific to the product.

### Banned Patterns

- Default card grids with uniform spacing and no hierarchy
- Stock hero section with centered headline, gradient blob, and generic CTA
- Unmodified library defaults passed off as finished design
- Flat layouts with no layering, depth, or motion
- Uniform radius, spacing, and shadows across every component
- Safe gray-on-white styling with one decorative accent color
- Dashboard-by-numbers layouts with sidebar + cards + charts and no point of view
- Default font stacks used without a deliberate reason

### Common AI-Generated Tells

Models predict common token-safe choices; treat these as bias to challenge rather than a default style:

- Purple/blue gradient hero with glowing orbs/blobs and generic CTA
- Uniform rounded card grids with icon + title + paragraph repeated everywhere
- Excessive glassmorphism, glow, gradient text or emoji decoration with no product meaning
- Stock icons/illustrations, placeholder demo data or generic marketing copy
- Random motion with no hierarchy/flow purpose or absent focus/hover states
- Centered-safe layouts that ignore the product's domain, data density or editorial voice

### Required Qualities

Every meaningful frontend surface should demonstrate at least four of these:

1. Clear hierarchy through scale contrast
2. Intentional rhythm in spacing, not uniform padding everywhere
3. Depth or layering through overlap, shadows, surfaces, or motion
4. Typography with character and a real pairing strategy
5. Color used semantically, not just decoratively
6. Hover, focus, and active states that feel designed
7. Grid-breaking editorial or bento composition where appropriate
8. Texture, grain, or atmosphere when it fits the visual direction
9. Motion that clarifies flow instead of distracting from it
10. Data visualization treated as part of the design system, not an afterthought

## Three-Stage Design Loop (Double-Diamond-Inspired)

The human owns direction and taste; AI explores and implements. Do not skip divergent exploration and independent screenshot review.

1. **Explore (diverge)**: gather references/moodboard, state style constraints and anti-patterns, produce 3 genuinely distinct style territories and let the human choose one. Avoid committing to the first safe/default template.
2. **Define (converge)**: turn the chosen direction into tokens, typography, layout/composition, component states and accessibility constraints; implement in slices, capture desktop/mobile/key-state screenshots and run an independent screenshot-only review against a 1-5 rubric (hierarchy, composition, typography, color/material, product specificity/anti-template, imagery/motion). Iterate on top fixes with a score threshold (average >=4, no dimension <=2) and max three rounds.
3. **Deliver (polish)**: subtract redundant elements; add purposeful product-specific imagery/illustration/3D/texture or motion where it adds meaning; re-check AI tells; verify browser/a11y/performance and collect before/after evidence.

## Before Writing Frontend Code

1. Pick a specific style direction. Avoid vague defaults like "clean minimal".
2. Define a palette intentionally.
3. Choose typography deliberately.
4. Gather at least a small set of real references.
5. Use `frontend-design` with `browser-testing` and the `design-reviewer` rubric for visual iteration.

## Worthwhile Style Directions

- Editorial / magazine
- Neo-brutalism
- Glassmorphism with real depth
- Dark luxury or light luxury with disciplined contrast
- Bento layouts
- Scrollytelling
- 3D integration
- Swiss / International
- Retro-futurism

Do not default to dark mode automatically. Choose the visual direction the product actually wants.

## Component Checklist

- [ ] Does it avoid looking like a default Tailwind or shadcn template?
- [ ] Has the human chosen/approved a distinct style territory?
- [ ] Did an independent screenshot-only review score the result and get iteration fixes?
- [ ] Were redundant elements subtracted and purposeful imagery/motion added?
- [ ] Does it have intentional hover/focus/active states?
- [ ] Does it use hierarchy rather than uniform emphasis?
- [ ] Would this look believable in a real product screenshot?
- [ ] If it supports both themes, do both light and dark feel intentional?
