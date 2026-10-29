# Design Direction Examples

Read the relevant heading for a new direction. These are contextual examples, not requirements to add features, motion, assets, or sections. Preserve an existing surface when the request is a refinement.

## Example design reads

- B2B SaaS for technical buyers, Linear-style restraint: Tailwind utilities, Geist, and restrained motion.
- Designer portfolio for hiring managers, editorial / kinetic type: native CSS, deliberate typography, and requested scroll motion.
- Public-sector service redesign: trust-first existing brand, with the relevant GOV.UK Frontend or USWDS guidance where the stack and request allow it.

## THE THREE DIALS (Core Configuration)

When useful, summarize the chosen direction with three internal dials. Their examples do not mandate particular features or motion.

**Baseline:** infer composition, motion, and density from the brief and existing surface. The numbers are optional internal shorthand, not deliverables or mandatory defaults. Do not increase motion solely because work is a redesign.

### Dial Inference (design read → dial values)
| Signal | VARIANCE | MOTION | DENSITY |
|---|---|---|---|
| "minimalist / clean / calm / editorial / Linear-style" | 5-6 | 3-4 | 2-3 |
| "premium consumer / Apple-y / luxury / brand" | 7-8 | 5-7 | 3-4 |
| "playful / wild / Dribbble / Awwwards / experimental / agency" | 9-10 | 8-10 | 3-4 |
| "landing page / portfolio / marketing site (default)" | 7-9 | 6-8 | 3-5 |
| "trust-first / public-sector / regulated / accessibility-critical" | 3-4 | 2-3 | 4-5 |
| "redesign - preserve" | match existing | match existing | match existing |
| "redesign - overhaul" | from brief | from brief | from brief |

### Use-Case Presets
| Use case | VARIANCE | MOTION | DENSITY |
|---|---|---|---|
| Landing (SaaS, mainstream) | 7 | 6 | 4 |
| Landing (Agency / creative) | 9 | 8 | 3 |
| Landing (Premium consumer) | 7 | 6 | 3 |
| Portfolio (Designer / studio) | 8 | 7 | 3 |
| Portfolio (Developer) | 6 | 5 | 4 |
| Editorial / Blog | 6 | 4 | 3 |
| Public-sector service | 3 | 2 | 5 |
| Redesign - preserve | match | match | match |
| Redesign - overhaul | from brief | from brief | from brief |

### How the Dials Drive Output
Treat these as descriptive shorthand for a direction already supported by the brief. A numerical threshold is not a reason to add an effect or expand scope.

## DIAL DEFINITIONS (Technical Reference)

### DESIGN_VARIANCE (Level 1-10)
* **1-3 (Predictable):** Symmetrical CSS Grid (12-col, equal fr-units), equal paddings, centered alignment.
* **4-7 (Offset):** `margin-top: -2rem` overlaps, varied image aspect ratios (4:3 next to 16:9), left-aligned headers over center-aligned data.
* **8-10 (Asymmetric):** Masonry layouts, CSS Grid with fractional units (`grid-template-columns: 2fr 1fr 1fr`), massive empty zones (`padding-left: 20vw`).
* **MOBILE OVERRIDE:** For levels 4-10, asymmetric layouts above `md:` MUST collapse to strict single-column (`w-full`, `px-4`, `py-8`) on viewports `< 768px`.

### MOTION_INTENSITY (Level 1-10)
* **1-3 (Static):** No automatic animations. CSS `:hover` and `:active` states only. `prefers-reduced-motion` is the default mode anyway.
* **4-7 (Fluid CSS):** `transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1)`. `animation-delay` cascades for load-ins. Focus on `transform` and `opacity`.
* **8-10 (Advanced Choreography):** Complex scroll-triggered reveals, parallax, scroll-driven animation (CSS `animation-timeline` or GSAP ScrollTrigger). Use Motion hooks. **NEVER use `window.addEventListener('scroll')`** - it is a hard ban, not a "prefer-not." See [scroll-patterns.md](scroll-patterns.md) for alternatives when complex scroll interaction is required.

### VISUAL_DENSITY (Level 1-10)
* **1-3 (Art Gallery):** Lots of white space. Huge section gaps (`py-32` to `py-48`). Expensive, clean.
* **4-7 (Daily App):** Standard web app spacing (`py-16` to `py-24`).
* **8-10 (Cockpit):** Tight paddings. No card boxes; 1px lines separate data. Mandatory: `font-mono` for all numbers.

## Font examples

Use only available/licensed fonts appropriate to the brief. The entrypoint defines when sans, Inter, or serif is appropriate.

- Sans starting points: Geist, Outfit, Cabinet Grotesk, Satoshi.
- Sans display alternatives: Geist Display, ABC Diatype, Söhne Breit, Cabinet Grotesk Display, Migra Sans, GT Walsheim, Inter Display, PP Neue Montreal.
* **Pairings to know:** `Geist` + `Geist Mono`, `Satoshi` + `JetBrains Mono`, `Cabinet Grotesk` + `Inter Tight`, `GT America` + `IBM Plex Mono`.
* **If a serif fits the brief**, this pool offers examples rather than a rotation requirement: PP Editorial New, GT Sectra Display, Cardinal Grotesque, Reckless Neue, Tiempos Headline, Recoleta, Cormorant Garamond, Playfair Display, EB Garamond, IvyPresto, Migra, Editorial Old, Saol Display, Söhne Breit Kursiv, Domaine Display, Canela, Schnyder, Tobias, NB Architekt, ITC Galliard.

## Premium-consumer palette examples

These examples explain the entrypoint's default-palette restriction; supplied brand colors and specifically justified vintage/artisan/warm-craft identities keep their exception.

* For premium-consumer briefs (cookware, wellness, artisan, luxury, heritage craft, DTC home goods, etc.) the LLM default is **warm beige/cream + brass/clay/oxblood/ochre + espresso/ink dark text**. Concrete examples of the default combination to avoid:
    - Backgrounds: `#f5f1ea`, `#f7f5f1`, `#fbf8f1`, `#efeae0`, `#ece6db`, `#faf7f1`, `#e8dfcb` (all "warm paper / cream / chalk / bone")
    - Accents: `#b08947`, `#b6553a`, `#9a2436`, `#9c6e2a`, `#bc7c3a`, `#7d5621` (all "brass / clay / oxblood / ochre")
    - Text: `#1a1714`, `#1a1814`, `#1b1814` (all "espresso / warm near-black")
  * **Alternative directions (choose for the current brief):**
    - **Cold Luxury:** silver-grey + chrome + smoke (think Tesla, Apple Watch Hermes-without-the-leather)
    - **Forest:** deep green + bone + amber accent (think Filson, Patagonia premium)
    - **Black and Tan:** true off-black + warm tan, sharp contrast, no beige
    - **Cobalt + Cream:** saturated blue against a single neutral, no brass
    - **Terracotta + Slate:** warm rust against cool grey, no brass
    - **Olive + Brick + Paper:** muted olive plus brick-red accent
    - **Pure monochrome + single saturated pop:** off-white + off-black + one bright accent (electric blue, emerald, hot pink, etc.)

## Small execution examples

- Tactile active feedback: `-translate-y-[1px]` or `scale-[0.98]` when an interaction needs it.
- Spring-like motion starting point: `type: "spring", stiffness: 100, damping: 20`; use only for brief-supported motion, with reduced-motion fallback.
- Glass edge: a subtle `border-white/10` inner border and `shadow-[inset_0_1px_0_rgba(255,255,255,0.1)]`, with a solid-fill `prefers-reduced-transparency` fallback.
- Typography, palette, and motion examples remain subordinate to the brand, supported interaction, and accessible contrast.
