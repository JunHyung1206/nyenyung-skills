# Design Taste for Marketing and Portfolio Sites

## Scope and working mode

Use as the default design skill for requested landing pages, marketing sites, portfolios, and their redesigns. Product dashboards, admin panels, data tables, multi-step product UI, editors, native mobile, realtime collaboration, image-only mockups, and routine functional fixes are outside its automatic scope. Apply it only to the marketing/about/landing surfaces of a larger product.

Read the brief before choosing an aesthetic. Preserve the existing framework, content, theme support, and design-system commitments unless changing them is requested. A particular visual style can use its relevant guidance without loading several general design skills for the same surface. Nothing here authorizes extra sections, dependencies, records, or an overhaul.

- Infer page kind, audience, named vibe, references, brand assets, and constraints. Accessibility-critical, public-sector, regulated, and trust-first needs override aesthetic preferences.
- State material assumptions briefly when useful. Ask one central question only when the design direction genuinely diverges and context cannot resolve it; otherwise proceed.
- Identify greenfield, redesign-preserve, or redesign-overhaul. For an existing surface, read [references/landing/redesign.md](references/landing/redesign.md) before editing; audit the affected surface and use its existing design as the starting point. Keep findings in task context unless an audit document is requested.
- Preserve content, IA, routes, anchors, nav labels, analytics contracts, accessibility, logos, and legal/consent copy. Changes to protected structure or identity need explicit authorization for that change.

## Choose a coherent direction

The optional internal dials are `DESIGN_VARIANCE: 8`, `MOTION_INTENSITY: 6`, and `VISUAL_DENSITY: 4`. Infer actual values from the brief and existing surface; a numerical threshold never requires an effect or expands scope. For inference tables, use-case presets, technical dial examples, font choices, or palette examples, read the relevant heading in [references/landing/design-direction.md](references/landing/design-direction.md).

- Do not default to AI-purple glow, dark mesh heroes, three equal feature cards, glass on everything, endless loops, or Inter plus slate. Preserve intentional user-selected and existing styles rather than banning familiar patterns indiscriminately.
- For a requested real design system, use the relevant selection/source entry in [references/landing/design-systems.md](references/landing/design-systems.md). Prefer supported components within the current stack; one system per project. Visual resemblance alone is not a reason to add packages. Distinguish official systems from aesthetic inspiration, including Apple Liquid Glass web approximations.
- Typography: default to sans display, a clear display/body hierarchy, controlled tracking, and readable line length. Headline/body starting points are `text-4xl md:text-6xl tracking-tighter leading-none` and `text-base text-gray-600 leading-relaxed max-w-[65ch]`, adjusted for language, contrast, and content.
- Inter is not the automatic first choice; it is appropriate for an explicitly neutral/Linear-style brief or public-sector/accessibility-first work. Serif is reserved for a named font or a genuinely editorial, luxury, publication, manuscript, heritage, or vintage identity with a specific fit. Fraunces and Instrument_Serif are not defaults. Emphasize with italic or bold from the same family rather than inserting a random serif word.
- Italic display words containing `y g j p q` need at least `leading-[1.1]` and wrapping-element clearance such as `pb-1` or `mb-1`; inspect for clipping.
- Color: one palette and at most one accent, saturation below 80% by default. Keep the accent consistent page-wide, including CTAs and status details. Purple is welcome when it is the brand or explicit brief; do not add generic glows.
- Do not automatically give premium-consumer work a beige/cream, brass/clay/oxblood/ochre, and espresso palette. Use it only when explicitly requested or specifically justified by a vintage/artisan/warm-craft identity. Preserve an existing brand's colors. The reference retains concrete palette alternatives and hex examples.
- Avoid centered hero/H1 composition when variance exceeds 4; prefer split, asymmetric whitespace, or an appropriate pinned structure. Editorial, manifesto, and launch statements can intentionally center. Content and scope take precedence over adding a scroll effect.
- Use cards when elevation expresses hierarchy; otherwise use separators or whitespace. Tint shadows to the background, and avoid generic card boxes at density above 7. Use one consistent radius scale; mixed radii need a clear role-based rule applied everywhere, not a new document.
- Keep one page-level light/dark/auto theme; sections may tint within it. One deliberate whole-theme switch is allowed only for an explicit Color Block Story or Theme Switch on Scroll brief. Set a design system's theme at the page root.

## Content, assets, and layout

Make the visitor's main question and action easy to find. Scale type, copy width, spacing, and imagery together; no universal word/line/padding quota fits every language. Preserve supplied copy and CTA intent before changing wording to fit.

- Choose grids and rhythm from the content. Avoid overflow, accidental empty cells, repeated filler, and labels that merely announce a section. Repeated patterns can improve comprehension; layout variation and image counts are not quotas.
- Keep one label per CTA intent throughout nav, hero, and footer. For example, select one contact label instead of alternating “Get in touch,” “Contact us,” and “Let's talk.” Repetition of the chosen action is allowed.
- Use supplied assets and real product screenshots first. Generate or source imagery only when it helps explain the product, mood, or work and no suitable asset exists; a text-led page can be complete. Picsum seeds are repeatable placeholders, not semantic search. Never present generic/generated imagery as a real product capture.
- Use plain factual copy and only supplied or verified names, logos, claims, metrics, and endorsements. A public logo does not prove a customer relationship. Mark visible examples as samples; code comments alone are insufficient. Keep attribution and accessible text.
- Preserve authentic quotes and their meaning. Mark omissions honestly and do not invent attribution, roles, or companies.
- Choose the simplest grouping that retains information. Lists, tabs, tables, and accordions are options; length alone does not justify a carousel, hidden content, or another page.
- For new layout alternatives, read the relevant vocabulary in [references/landing/layout-patterns.md](references/landing/layout-patterns.md). Existing refinements do not need that catalog. Only a request to add reusable blocks calls for [references/landing/block-library.md](references/landing/block-library.md).

## Implementation conventions

Check the manifest and installed versions before imports; add only dependencies needed for the requested behavior using the existing package manager. Verify current official docs before using the design-system reference's commands or configuration.

- Preserve the stack. When selecting a new one is authorized, use React/Next.js with Server Components for static layouts and isolated `'use client'` leaves for state providers, Motion, or pointer/scroll interaction. Tailwind v4 is the styling default; keep v3 in existing projects. V4 uses `@tailwindcss/postcss` or the Vite plugin, not the old `tailwindcss` PostCSS plugin.
- Prefer existing CSS/platform capabilities for simple effects. Add Motion only when the interaction needs it and no suitable solution exists. Use `next/font` in Next.js or self-hosted `@font-face` with `font-display: swap`; do not link Google Fonts in production.
- Use local state for isolated UI and global state only to avoid deep prop drilling. Continuous pointer/scroll values use Motion values/transforms/scroll hooks, never React `useState`. Do not install native `window.addEventListener('scroll')` handlers for animation.
- Reuse one icon family and consistent stroke width. For a new choice prefer Phosphor, Hugeicons, Radix, then Tabler; Lucide is acceptable when requested or already installed. A missing glyph can use local SVG instead of another library. Avoid emoji unless the brief explicitly calls for a playful/chat/social-native voice.
- Use CSS Grid rather than percentage-based flex math. Standard breakpoints are 640/768/1024/1280/1536px; use a `max-w-[1400px]` or `max-w-7xl` container where appropriate. Full-height heroes use `min-h-[100dvh]`, not `h-screen`. Asymmetric desktop layouts collapse to a full-width single column below 768px.
- Implement reachable loading, empty, error, active, and focus states for changed interactions; static content needs no artificial states. Prefer shape-matched skeletons, useful empty states, inline form errors, and restrained tactile active feedback.
- Forms use labels above inputs, optional helpers, errors below, and consistent spacing (`gap-2` baseline). Never use placeholders as labels. Inspect CTA, form text, placeholders, focus, and errors against their backgrounds for WCAG AA contrast; protect ghost buttons over imagery with scrim, backdrop, or stroke.

## Motion, themes, and performance

Motion must communicate hierarchy, story, feedback, or state change. Static work is complete when it meets the brief; dials do not require entrances, reveals, hover physics, or additional motion in redesigns.

- Infinite effects belong only to a real state or requested story; use spring-like motion rather than linear loops. At most one text/logo marquee per page. Do not add GSAP simply because it is available.
- For requested sticky stacks, horizontal pans, or staged reveals, read only the relevant heading in [references/landing/scroll-patterns.md](references/landing/scroll-patterns.md). A sticky stack must stack rather than merely reveal; pinned patterns start at `top top` and clean up their triggers.
- Animate transform and opacity, not layout properties. Use `will-change` sparingly. Honor `prefers-reduced-motion`: loops, parallax, scroll hijacks, and magnetic physics degrade to static/instant. Use Motion's reduced-motion hook or CSS media queries.
- Glass needs a physical edge (subtle inner border/highlight) and a solid-fill reduced-transparency fallback. It fits premium consumer or media overlays when requested, not every surface.
- Preserve existing theme support; add a second theme only when requested or required. When both are in scope, use one token strategy (`dark:` variants or semantic CSS variables), preserve contrast/hierarchy/brand in each, and inspect both. Favor off-black/off-white for depth. Respect system preference unless the brand requires a mode; add a toggle only if needed to preserve brand expression across supported modes.
- Reserve media/font/embed space. When loading or interaction cost is affected, measure against LCP <2.5s, INP <200ms, CLS <0.1; preload or prioritize a hero image where applicable. A copy/spacing edit does not need a full audit.
- Keep grain/noise filters on fixed, noninteractive pseudo-elements rather than scrolling containers. Lazy-load heavy below-fold work. Reuse the existing z-index scale for actual layer contexts; do not add a constants file for this checklist.

## Verify and finish

Inspect the changed surface at relevant desktop/mobile widths: requested content, readable typography and contrast, overflow, keyboard/focus behavior, links, controls, and requested interactions. Check affected themes and reduced-motion behavior when applicable. Build/lint alone does not verify the visible result.

Fix material defects and run the project's relevant checks. Stop when behavior and visual scope are complete. Report actual verification and material limitations; do not add sections, images, themes, animations, dependencies, records, tests, or a design-plan document merely to satisfy generic examples or a checklist.
