# VAJRANEX AI Design Language

Product: VAJRANEX AI, a premium cybersecurity SaaS console for cyber-fraud investigators.
Direction: Apple-grade polish, security-console density.
Two modes:
- Console mode: every logged-in app screen. Dense, calm, precise, like a professional pro tool (Linear, Xcode, Datadog Security, Wiz).
- Showcase mode: the public landing page only. Cinematic, spacious, product-page storytelling in the spirit of Apple product pages.

## 1. Visual Theme and Atmosphere

- Dark first. Deep near-black canvas, surfaces separated by hairline borders and slight elevation, never by heavy shadows.
- Calm and confident: one accent color, generous but disciplined spacing, perfect alignment on a 4px grid.
- Precision over decoration. Every pixel serves the data. No emojis, no illustrations, no stock photos, no gradients on data, no neon, no particle backgrounds inside the app.
- Materials: translucent surfaces with background blur are allowed only for the sticky top bar, popovers, dialogs and the command palette. Content cards are solid.
- Security feel through restraint: monospace for evidence (hashes, IDs, phone numbers, URLs), clear status semantics, visible provenance.

## 2. Color Palette and Roles

Dark theme (default):
- Canvas / app background: #0B0D10
- Surface 1 (cards, sidebar): #111418
- Surface 2 (popovers, hovered rows): #14181D
- Surface 3 (inputs, selected rows): #1B2027
- Hairline border: #22272F
- Strong border / dividers on hover: #2C323C
- Text primary: #E6E8EB
- Text secondary: #8B929C
- Text tertiary / placeholders: #5F6670
- Accent (indigo): #6366F1, hover #7174F3, pressed #5558E6. Used only for primary buttons, active navigation item, focus rings, selected states and key links.
- Accent subtle fill: rgba(99, 102, 241, 0.12)

Light theme (supported, not default):
- Canvas #FBFBFC, Surface #FFFFFF, Border #E3E5E9, Text primary #0B0D10, Text secondary #5B6270, Accent #4F46E5.

Data semantics (used ONLY for data, never for chrome or decoration):
- Critical #EF4444
- High #F97316
- Medium #F59E0B
- Low #94A3B8
- Confirmed / success #22C55E
- Inferred claim: indigo outline chip
- Context claim: neutral grey chip

Entity type colors (graph nodes and entity chips, muted versions on dark):
- Person #A78BFA, Phone #38BDF8, Email #2DD4BF, URL #F472B6, Domain #FB7185, IP #FBBF24, UPI / Account #34D399, Organization #818CF8, Message #94A3B8, Document #CBD5E1

## 3. Typography Rules

- UI font: Inter (variable). Do not use SF Pro.
- Monospace: JetBrains Mono for hashes, case IDs, phone numbers, URLs, UPI IDs, confidence values and numeric table columns (tabular figures).
- Console scale: 12 (labels, meta), 13 (table body, secondary), 14 (body, controls), 16 (card titles), 20 (page titles), 28 (KPI numbers).
- Weights: 400 body, 500 labels and table headers, 600 titles. Never 800 or 900 in the console.
- Headings use slightly tight tracking (-0.01em). Uppercase only for tiny section labels (11px, +0.04em tracking, 500 weight, text secondary).
- Showcase scale (landing only): display 64 to 80px, weight 600, tracking -0.03em, line height 1.05; subheadline 20 to 22px, text secondary, max width 640px.
- Numbers right-aligned in tables; confidence always shown with two decimals (0.93).

## 4. Component Stylings

Buttons:
- Primary: accent fill, white text, 32px height (console) or 44px (showcase), radius 8px, subtle inner highlight on top edge.
- Secondary: surface 3 fill, hairline border, primary text.
- Ghost: transparent, text secondary, surface 2 on hover.
- Destructive: critical color text on ghost, filled only in confirmation dialogs.
- Every icon button has a tooltip.

Inputs:
- 32px height, radius 8px, surface 3 fill, hairline border, accent focus ring 2px with 2px offset. Placeholder in text tertiary.
- Search fields show a keyboard hint chip on the right (Ctrl K).

Cards:
- Surface 1, hairline border, radius 12px, padding 16 to 20px. Card title 16px 600 with optional muted subtitle 13px. No heavy shadows.

Tables:
- Row height 40px, header 32px with 12px 500 secondary text, sticky header, hairline row dividers, row hover surface 2, selected row surface 3 with a 2px accent bar on the left.
- IDs and numbers in monospace, numbers right-aligned.

Chips and badges:
- Height 20 to 22px, radius 6px, 12px text.
- Risk: colored dot plus text label (never color alone).
- Claim status: CONFIRMED (green tint fill), INFERRED (indigo outline), CONTEXT (neutral).
- Stage pill: "S6 · Account takeover" with the stage number in monospace.

Fraud lifecycle track (signature component):
- Horizontal 8-step track S1 to S8 with short labels. Reached steps filled and connected by a solid line, skipped steps dashed, current step with an accent ring and soft glow, future steps hollow. Current stage caption with confidence below.

Confidence bar:
- 4px tall, radius full, track surface 3, fill accent (or severity color when showing risk), value in monospace to the right.

Corroboration chain:
- Vertical chain: tool source, artifact, claim. Each node shows tool name, run time, artifact ID (mono), evidence excerpt with the matched text highlighted in accent subtle fill, and SHA-256 truncated in mono.

Knowledge graph:
- Dark canvas, circular nodes colored by entity type, thin 1px edges at low opacity, selected node with accent glow ring and highlighted edges, labels on hover, floating toolbar top-left, inspector panel 360px on the right, mini-map bottom-right.

Sidebar:
- 240px wide (collapses to 56px icon rail). Logo mark: indigo rounded square with "V". Nav items 32px tall, 8px radius, active item surface 3 with accent icon. Footer: user avatar, name, role badge, and a small status dot with "API online".

Top bar:
- 48px, translucent material (canvas at 80 percent opacity with background blur), hairline bottom border, breadcrumb on the left, search with Ctrl K hint, notifications and theme toggle on the right.

Command palette:
- Spotlight-like: centered 640px panel, translucent material, large search input, grouped results with icons and keyboard hints.

Empty, loading and error states:
- Empty: small icon in a bordered square, one-line title, one-sentence explanation, one primary action.
- Loading: skeletons that match the final layout, never bare spinners on page load.
- Error: human message, a collapsible details section, and a retry action.

## 5. Layout Principles

- Console: sidebar plus content area with max width 1200px for reading pages, full width for graph and tables. 24px page padding, 16 to 24px gaps between cards, 12-column grid.
- Page header: title, one-line description, actions right-aligned, hairline divider below.
- Density target: an investigator sees the key facts of a case on one 1440x900 screen without scrolling.
- Showcase (landing): full-bleed sections, generous vertical rhythm (120 to 160px between sections), content max width 1200px, product screenshots framed with a soft indigo edge glow, at most two pinned scroll sections.

## 6. Motion

- Console: functional only. 150 to 250ms, easing cubic-bezier(0.22, 1, 0.36, 1). Used for state changes (panel open, row expand, toast, live investigation steps). Nothing moves on its own except live progress.
- Showcase: scroll-driven reveals and pinned storytelling; animate only transform and opacity.
- Always respect reduced motion: disable pinning, scrubbing and decorative motion.

## 7. Content and Tone

- Plain, precise, professional English. Short labels. No hype words.
- Sample data: realistic Indian cyber-fraud cases (fake job offers, KYC SMS, courier customs calls, task scams, investment groups) with masked identifiers, e.g. +91 98••• ••210, hr.technova@okaxis, technova-careers[.]in (defanged).
- Numbers carry meaning: every confidence or probability has a source on hover.

## 8. Do and Do Not

Do: align everything, use hairlines, keep one accent, show provenance, use monospace for evidence, make status readable without color.
Do not: use emojis, stock imagery, glassmorphism on content cards, gradients on data, more than one accent, decorative animation in the console, Apple fonts, logos or product imagery.
